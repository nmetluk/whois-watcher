"""Read-only JSON API for Telegram WebApp (/api/webapp/*).

Mounted as sub-application under the main aiohttp app.
Auth via initData middleware (see auth.py).
All responses JSON; errors have {"error": "..."}.

Thin handlers: business logic via repositories + services (DomainService etc).
No raw SQL in handlers.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from typing import Any

from aiohttp import web
from redis.asyncio import Redis
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.webapp.auth import WebAppAuthResult, create_webapp_auth_middleware
from src.bot.webapp.dependencies import (
    WEBAPP_ARQ_REDIS,
    WEBAPP_AUTH,
    WEBAPP_LIMITS,
    WEBAPP_RATE_LIMITER,
    WEBAPP_REDIS,
    WEBAPP_SETTINGS,
    WEBAPP_USER,
)
from src.bot.webapp.rate_limits import rate_limit_middleware
from src.bot.webapp.uploads import ImportRequestError, import_transport_limit, read_import_content
from src.config.limits import Limits, get_limits
from src.config.settings import Settings, get_settings
from src.db.models import User
from src.db.mutation_session import CommitOutcomeUnknownError, get_whois_mutation_session
from src.db.repositories import (
    DomainRepository,
    GroupRepository,
    SubdomainEnumCacheRepository,
    UserRepository,
    WhoisCacheRepository,
    WishlistRepository,
)
from src.db.repositories.webapp_portfolio import WebAppPortfolioRepository
from src.db.repositories.whois_intents import WhoisIntentRepository
from src.db.session import get_session
from src.domain_history.reads import HistoryQuery
from src.services import webapp_history, webapp_reads
from src.services.audit import audit
from src.services.csv_io import generate_user_csv, parse_domain_file
from src.services.domains import DomainService, WhoisIntentConfigurationError
from src.services.webapp_bulk import (
    BulkNotFoundError,
    BulkRequest,
    BulkValidationError,
    WebAppBulkService,
)
from src.services.webapp_groups import GroupNotFoundError, WebAppGroupsService
from src.services.webapp_portfolio import _shape_domain, portfolio_page
from src.services.webapp_rate_limits import ApiRateLimiter, RedisApiRateLimiter
from src.services.webapp_settings import (
    ProfileIdentity,
    SettingsNotFoundError,
    SettingsValidationError,
    WebAppSettingsService,
)
from src.services.webapp_transfer import import_portfolio
from src.services.webapp_wishlist import (
    WebAppWishlistService,
    WishlistLimitError,
    WishlistQueueError,
    WishlistValidationError,
)
from src.services.whois_facade import WhoisFacade
from src.utils.database_ids import parse_id, valid_id
from src.utils.domains import registrable_domain as get_registrable
from src.utils.idn import from_punycode
from src.utils.portfolio_query import PortfolioQuery, PortfolioQueryError
from src.utils.webapp_read_contracts import AlertsQuery, CalendarQuery

logger = logging.getLogger(__name__)


def _dns_enabled(request: web.Request) -> bool:
    settings = request.config_dict.get(WEBAPP_SETTINGS)
    return settings.dns_enabled if settings is not None else get_settings().dns_enabled


_ADD_SUCCESS_STATUSES = frozenset({"added", "added_pending", "already_tracked"})


async def _batch_caches(
    session: AsyncSession, domains: list[str]
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    return await WebAppPortfolioRepository(session).caches(domains)


async def _batch_groups(session: AsyncSession, ud_ids: list[int]) -> dict[int, list[int]]:
    """Batch fetch group ids for user_domain ids. Returns ud_id -> [group_id, ...]."""
    if not ud_ids:
        return {}
    grepo = GroupRepository(session)
    return await grepo.groups_by_user_domain_ids(ud_ids)


# --- Routes ---

routes = web.RouteTableDef()


@routes.get("/portfolio")
async def portfolio(request: web.Request) -> web.Response:
    user: User = request[WEBAPP_USER]
    try:
        query = PortfolioQuery.parse(
            request.query,
            request.config_dict.get(WEBAPP_LIMITS, get_limits()).webapp_search_max_chars,
        )
        if query.filter == "wish" and query.group is None:
            return await _wishlist_operation(request, "list", query=query)
        async with get_session() as session:
            result = await portfolio_page(
                session,
                user.id,
                query,
                datetime.now(UTC),
                timezone=user.timezone,
                dns_enabled=_dns_enabled(request),
            )
        result.update(filter=query.filter, sort=query.sort, q=query.q)
        return web.json_response(result)
    except PortfolioQueryError as exc:
        return web.json_response(
            {"error": str(exc)}, status=404 if str(exc) == "not found" else 400
        )
    except GroupNotFoundError:
        return web.json_response({"error": "not found"}, status=404)


@routes.get("/domain/{domain_id}")
async def domain_detail(request: web.Request) -> web.Response:
    """GET /api/webapp/domain/{id} — full domain object (all tabs data in one)."""
    user: User = request[WEBAPP_USER]
    did = parse_id(request.match_info["domain_id"])
    if did is None:
        return web.json_response({"error": "not found"}, status=404)

    now = datetime.now(UTC)
    async with get_session() as session:
        dom_repo = DomainRepository(session)
        ud = await dom_repo.get_by_id(user.id, did)
        if not ud:
            return web.json_response({"error": "not found"}, status=404)

        wrepo = WhoisCacheRepository(session)
        whois = await wrepo.get(ud.registrable_domain)

        doms = [ud.domain]
        ssl_m, dns_m, email_m, sub_m = await _batch_caches(session, doms)
        reg = ud.registrable_domain or get_registrable(ud.domain)
        sub_c = sub_m.get(reg, 0)

        g_map = await _batch_groups(session, [ud.id])
        pending = await WebAppPortfolioRepository(session).pending_tracked(user.id, [ud.id])
        obj = _shape_domain(
            ud,
            whois,
            ssl_m.get(ud.domain),
            dns_m.get(ud.domain),
            email_m.get(ud.domain),
            sub_c,
            now=now,
            groups=g_map.get(ud.id),
            timezone=user.timezone,
            pending=ud.id in pending,
            dns_enabled=_dns_enabled(request),
        )
        # extra for detail: raw whois snippet if wanted
        if whois and whois.raw_data:
            obj["rawWhoisSample"] = str(whois.raw_data)[:2000]

        # TASK-0087: реальные имена поддоменов для вкладки «Поддомены»
        # (из subdomain_enum_cache) + признак «уже отслеживается».
        sub_cache = await SubdomainEnumCacheRepository(session).get(reg)
        sub_names: list[str] = list(sub_cache.subdomains or [])[:100] if sub_cache else []
        tracked = await dom_repo.bulk_existing_for_user(user.id, sub_names)
        obj["subdomains"] = [
            {"name": n, "unicode": from_punycode(n), "tracked": n in tracked} for n in sub_names
        ]
        return web.json_response(obj)


@routes.get("/statistics")
@routes.get("/dashboard")
async def dashboard(request: web.Request) -> web.Response:
    user: User = request[WEBAPP_USER]
    async with get_session() as session:
        result = await webapp_reads.statistics(
            session,
            user.id,
            datetime.now(UTC),
            timezone=user.timezone,
            dns_enabled=_dns_enabled(request),
        )
    return web.json_response(result.model_dump(mode="json", by_alias=True))


@routes.get("/calendar")
async def calendar(request: web.Request) -> web.Response:
    user: User = request[WEBAPP_USER]
    now = datetime.now(UTC)
    try:
        query = CalendarQuery.parse(request.query, now)
    except PortfolioQueryError as exc:
        return web.json_response({"error": str(exc)}, status=400)
    async with get_session() as session:
        result = await webapp_reads.calendar(session, user.id, query, now)
    return web.json_response(result.model_dump(mode="json", by_alias=True))


@routes.get("/alerts")
async def alerts(request: web.Request) -> web.Response:
    user: User = request[WEBAPP_USER]
    try:
        query = AlertsQuery.parse(request.query)
    except PortfolioQueryError as exc:
        return web.json_response({"error": str(exc)}, status=400)
    async with get_session() as session:
        result = await webapp_reads.alerts(session, user.id, query, user.language)
    return web.json_response(result.model_dump(mode="json", by_alias=True))


async def _settings_operation(request: web.Request, operation: str) -> web.Response:
    user: User = request[WEBAPP_USER]
    auth = request.get(WEBAPP_AUTH)
    identity = (
        ProfileIdentity(auth.first_name, auth.last_name, auth.username)
        if isinstance(auth, WebAppAuthResult)
        else ProfileIdentity()
    )
    did = None
    if "domain_id" in request.match_info:
        did = parse_id(request.match_info["domain_id"])
        if did is None:
            return web.json_response({"error": "not_found"}, status=404)
    try:
        data = (
            await request.json() if operation in {"patch_user", "patch_domain", "toggle"} else None
        )
        limits = request.config_dict.get(WEBAPP_LIMITS)
        if limits is None:
            limits = get_limits()
        async with get_session() as session:
            service = WebAppSettingsService(
                UserRepository(session),
                DomainRepository(session),
                WishlistRepository(session),
                limits,
            )
            if operation == "get_user":
                result = await service.get_user(user.id, identity)
            elif operation == "patch_user":
                result = await service.patch_user(user.id, data, identity)
            else:
                assert did is not None
                if operation == "get_domain":
                    result = await service.get_domain(user.id, did)
                elif operation == "patch_domain":
                    result = await service.patch_domain(user.id, did, data)
                else:
                    result = await service.legacy_toggle(user.id, did, data)
            if operation in {"patch_user", "patch_domain", "toggle"}:
                await audit(
                    level="info",
                    category="webapp",
                    message="settings updated via webapp",
                    actor=str(user.id),
                )
        return web.json_response(result)
    except (ValueError, SettingsValidationError):
        return web.json_response({"error": "invalid_settings"}, status=400)
    except SettingsNotFoundError:
        return web.json_response({"error": "not_found"}, status=404)


@routes.get("/settings")
async def settings(request: web.Request) -> web.Response:
    return await _settings_operation(request, "get_user")


@routes.get("/domain/{domain_id}/settings")
async def domain_settings(request: web.Request) -> web.Response:
    return await _settings_operation(request, "get_domain")


@routes.patch("/domain/{domain_id}/settings")
async def patch_domain_settings(request: web.Request) -> web.Response:
    return await _settings_operation(request, "patch_domain")


async def _group_operation(request: web.Request, operation: str) -> web.Response:
    user: User = request[WEBAPP_USER]
    try:
        gid = parse_id(request.match_info["group_id"]) if "group_id" in request.match_info else None
        did = (
            parse_id(request.match_info["domain_id"]) if "domain_id" in request.match_info else None
        )
        if ("group_id" in request.match_info and gid is None) or (
            "domain_id" in request.match_info and did is None
        ):
            raise GroupNotFoundError("not found")
        payload = None
        if operation in ("create", "patch", "attach"):
            try:
                payload = await request.json()
            except (ValueError, UnicodeError):
                raise ValueError("invalid JSON") from None
        if operation == "attach":
            if (
                not isinstance(payload, dict)
                or set(payload) != {"group_id"}
                or not valid_id(payload["group_id"])
            ):
                raise ValueError("group_id must be a positive bigint integer")
            gid = payload["group_id"]
        async with get_session() as session:
            service = WebAppGroupsService(GroupRepository(session), DomainRepository(session))
            if operation == "list":
                return web.json_response({"groups": await service.list(user.id)})
            if operation in ("create", "patch"):
                result = {"ok": True, "group": await service.write(user.id, payload, gid)}
            elif operation == "delete":
                assert gid is not None
                await service.delete(user.id, gid)
                result = {"ok": True, "deleted": gid}
            else:
                assert gid is not None and did is not None
                changed = await service.membership(user.id, gid, did, attach=operation == "attach")
                key = "attached" if operation == "attach" else "detached"
                result = {"ok": True, "domain_id": did, "group_id": gid, key: changed}
            await audit(
                level="info",
                category="webapp",
                message="group " + operation,
                actor=str(user.id),
                context={"group_id": gid, "domain_id": did},
            )
            return web.json_response(result)
    except GroupNotFoundError:
        return web.json_response({"error": "not found"}, status=404)
    except ValueError as exc:
        return web.json_response({"error": str(exc)}, status=400)


@routes.get("/groups")
async def groups(request: web.Request) -> web.Response:
    return await _group_operation(request, "list")


@routes.post("/groups")
async def create_group(request: web.Request) -> web.Response:
    return await _group_operation(request, "create")


@routes.patch("/groups/{group_id}")
async def patch_group(request: web.Request) -> web.Response:
    return await _group_operation(request, "patch")


@routes.delete("/groups/{group_id}")
async def delete_group(request: web.Request) -> web.Response:
    return await _group_operation(request, "delete")


@routes.post("/domain/{domain_id}/groups")
async def attach_domain_group(request: web.Request) -> web.Response:
    return await _group_operation(request, "attach")


@routes.delete("/domain/{domain_id}/groups/{group_id}")
async def detach_domain_group(request: web.Request) -> web.Response:
    return await _group_operation(request, "detach")


async def _wishlist_operation(
    request: web.Request, operation: str, *, query: PortfolioQuery | None = None
) -> web.Response:
    user: User = request[WEBAPP_USER]
    try:
        payload = None
        if operation == "add":
            try:
                payload = await request.json()
            except (ValueError, UnicodeError):
                raise WishlistValidationError("invalid_payload") from None
        query = query or (
            PortfolioQuery.parse(
                request.query,
                request.config_dict.get(WEBAPP_LIMITS, get_limits()).webapp_search_max_chars,
                wishlist=True,
            )
            if operation == "list"
            else PortfolioQuery()
        )
        context = get_whois_mutation_session if operation == "add" else get_session
        async with context() as session:
            service = WebAppWishlistService(
                WishlistRepository(session),
                WhoisCacheRepository(session),
                request.config_dict.get(WEBAPP_LIMITS, get_limits()),
                request.config_dict.get(WEBAPP_ARQ_REDIS),
                intents=WhoisIntentRepository(session),
            )
            if operation == "list" and query.group is not None:
                result = await portfolio_page(
                    session,
                    user.id,
                    query,
                    datetime.now(UTC),
                    timezone=user.timezone,
                    dns_enabled=_dns_enabled(request),
                )
            elif operation == "list":
                result = await service.list(
                    user.id, limit=query.limit, offset=query.offset, q=query.q, sort=query.sort
                )
            elif operation == "add":
                result = await service.add(user.id, payload)
            else:
                result = await service.remove(user.id, request.match_info["domain"])
        # Subscription and intent committed before reporting stored success.
        return web.json_response(result, status=201 if result.get("status") == "added" else 200)
    except GroupNotFoundError:
        return web.json_response({"error": "not found"}, status=404)
    except (WishlistValidationError, PortfolioQueryError) as exc:
        return web.json_response(
            {"error": str(exc)}, status=404 if str(exc) == "not found" else 400
        )
    except WishlistLimitError:
        return web.json_response({"error": "limit_reached"}, status=409)
    except CommitOutcomeUnknownError:
        return web.json_response({"error": "commit_unknown"}, status=503)
    except SQLAlchemyError:
        return web.json_response({"error": "write_failed"}, status=503)
    except WishlistQueueError:
        return web.json_response({"error": "queue_unavailable"}, status=503)


@routes.get("/wishlist")
async def wishlist(request: web.Request) -> web.Response:
    return await _wishlist_operation(request, "list")


# --- Write actions (from TASK-0070, consolidated) ---


@routes.post("/domain/{domain_id}/toggle")
async def toggle_notifications(request: web.Request) -> web.Response:
    return await _settings_operation(request, "toggle")


@routes.post("/add", name="webapp-add")
async def add_domain(request: web.Request) -> web.Response:
    """POST /api/webapp/add — add domain (uses DomainService for limits/ownership)."""
    user: User = request[WEBAPP_USER]
    try:
        data = await request.json()
    except ValueError:
        return web.json_response({"error": "invalid_domain"}, status=400)
    if not isinstance(data, dict) or not isinstance(data.get("domain"), str):
        return web.json_response({"error": "invalid_domain"}, status=400)
    domain_input = data["domain"].strip()
    arq_redis = request.config_dict.get(WEBAPP_ARQ_REDIS)
    if arq_redis is None:
        return web.json_response({"error": "queue_unavailable"}, status=503)

    limits = request.config_dict.get(WEBAPP_LIMITS, get_limits())
    try:
        async with get_whois_mutation_session() as session:
            dom_repo = DomainRepository(session)
            cache_repo = WhoisCacheRepository(session)
            facade = WhoisFacade(cache_repo, arq_redis, limits)
            service = DomainService(
                domain_repo=dom_repo,
                cache_repo=cache_repo,
                facade=facade,
                limits=limits,
                intents=WhoisIntentRepository(session),
                source="webapp_add",
            )
            result = await service.add_for_user(
                user_id=user.id,
                notify_days=user.notify_days or [30, 7, 1],
                domain_input=domain_input,
            )
    except CommitOutcomeUnknownError:
        return web.json_response({"error": "commit_unknown"}, status=503)
    except WhoisIntentConfigurationError:
        return web.json_response({"error": "queue_unavailable"}, status=503)
    except SQLAlchemyError:
        return web.json_response({"error": "write_failed"}, status=503)
    if result.status in _ADD_SUCCESS_STATUSES:
        await audit(
            level="info",
            category="webapp",
            message="domain added via webapp",
            actor=str(user.id),
            context={"domain": result.normalized_domain, "status": result.status},
        )
        return web.json_response(
            {"ok": True, "domain": result.normalized_domain, "status": result.status},
            status=200 if result.status == "already_tracked" else 201,
        )
    return web.json_response(
        {"error": result.status}, status=409 if result.status == "limit_reached" else 400
    )


@routes.delete("/domain/{domain_id}")
async def remove_domain(request: web.Request) -> web.Response:
    """DELETE /api/webapp/domain/{id} — remove from portfolio."""
    user: User = request[WEBAPP_USER]
    did = parse_id(request.match_info["domain_id"])
    if did is None:
        return web.json_response({"error": "not found or no permission"}, status=404)
    async with get_session() as session:
        dom_repo = DomainRepository(session)
        ud = await dom_repo.get_by_id(user.id, did)
        if not ud:
            return web.json_response({"error": "not found or no permission"}, status=404)
        domain = ud.domain
        removed = await dom_repo.remove_by_id(user.id, did)
        if not removed:
            return web.json_response({"error": "not found or no permission"}, status=404)
        await audit(
            level="info",
            category="webapp",
            message="domain removed via webapp",
            actor=str(user.id),
            context={"domain": domain, "removed": removed},
        )
    return web.json_response({"ok": True, "removed": did, "domain": domain})


@routes.post("/bulk")
async def bulk_actions(request: web.Request) -> web.Response:
    """POST /api/webapp/bulk — массовые действия (delete/add_to_group и др). Реализовано (TASK-0081)."""
    user: User = request[WEBAPP_USER]
    try:
        data = await request.json()
    except ValueError:
        return web.json_response({"error": "invalid_payload"}, status=400)
    try:
        limits = request.config_dict.get(WEBAPP_LIMITS)
        if limits is None:
            limits = get_limits()
        batch = BulkRequest.parse(data, limits)
    except BulkValidationError as exc:
        return web.json_response({"error": exc.code}, status=exc.status)
    try:
        async with get_session() as session:
            service = WebAppBulkService(DomainRepository(session), GroupRepository(session))
            processed = await service.execute(user.id, batch)
    except BulkNotFoundError:
        return web.json_response({"error": "not_found"}, status=404)
    except Exception:
        logger.error("bulk action failed")
        return web.json_response({"error": "bulk_failed"}, status=503)

    # The business commit has completed. Audit failure cannot undo that fact.
    try:
        await audit(
            level="info",
            category="webapp",
            message="bulk action",
            actor=str(user.id),
            context={"action": batch.action, "processed": processed, "requested": batch.requested},
        )
    except Exception:
        logger.warning("bulk audit failed")
    return web.json_response(
        {"ok": True, "action": batch.action, "processed": processed, "errors": []}
    )


@routes.post("/settings")
@routes.patch("/settings")
async def update_settings(request: web.Request) -> web.Response:
    return await _settings_operation(request, "patch_user")


@routes.post("/alerts/read")
async def mark_alerts_read(request: web.Request) -> web.Response:
    return web.json_response({"error": "read_state_unavailable"}, status=501)


@routes.post("/wishlist", name="webapp-wishlist-add")
async def add_wishlist(request: web.Request) -> web.Response:
    return await _wishlist_operation(request, "add")


@routes.delete("/wishlist/{domain}")
async def remove_wishlist(request: web.Request) -> web.Response:
    return await _wishlist_operation(request, "remove")


@routes.post("/import", name="webapp-upload")
async def import_domains(request: web.Request) -> web.Response:
    user: User = request[WEBAPP_USER]
    limits = request.config_dict.get(WEBAPP_LIMITS) or get_limits()
    try:
        content = await read_import_content(request, limits)
        parsed = await asyncio.to_thread(
            parse_domain_file, content, limits.max_domains_per_download
        )
        if parsed.error:
            raise ImportRequestError(parsed.error)
        if parsed.truncated:
            raise ImportRequestError("too_many_records", 413)
        if not parsed.total_records:
            raise ImportRequestError("empty_file")
        queue = request.config_dict.get(WEBAPP_ARQ_REDIS)
        if queue is None:
            raise ImportRequestError("queue_unavailable", 503)
        async with get_whois_mutation_session() as session:
            domains = DomainRepository(session)
            cache = WhoisCacheRepository(session)
            service = DomainService(
                domain_repo=domains,
                cache_repo=cache,
                facade=WhoisFacade(cache, queue, limits),
                limits=limits,
                intents=WhoisIntentRepository(session),
                source="webapp_import",
            )
            summary = await import_portfolio(service, user, parsed)
        return web.json_response(summary)
    except ImportRequestError as exc:
        return web.json_response({"error": exc.code}, status=exc.status)
    except CommitOutcomeUnknownError:
        return web.json_response({"error": "commit_unknown"}, status=503)
    except Exception:
        logger.error("webapp import failed")
        return web.json_response({"error": "import_failed"}, status=503)


def _history_enabled(request: web.Request) -> bool:
    settings = request.config_dict.get(WEBAPP_SETTINGS)
    return (settings if settings is not None else get_settings()).domain_history_enabled


def _history_limits(request: web.Request) -> Limits:
    active = request.config_dict.get(WEBAPP_LIMITS)
    return active if active is not None else get_limits()


@routes.get("/domain/{domain_id}/history")
async def domain_history(request: web.Request) -> web.Response:
    user: User = request[WEBAPP_USER]
    domain_id = parse_id(request.match_info["domain_id"])
    if domain_id is None:
        return web.json_response({"error": "not found"}, status=404)
    if not _history_enabled(request):
        return web.json_response({"error": "history_unavailable"}, status=501)
    limits = _history_limits(request)
    try:
        query = HistoryQuery(request.query, limits)
    except ValueError:
        return web.json_response({"error": "invalid_history_query"}, status=400)
    try:
        async with get_session() as session:
            page = await webapp_history.page(session, user.id, domain_id, query, limits)
        return web.json_response(
            page.model_dump(mode="json", by_alias=True), headers={"Cache-Control": "no-store"}
        )
    except webapp_history.HistoryNotFoundError:
        return web.json_response({"error": "not found"}, status=404)
    except (ValueError, SQLAlchemyError):
        logger.error("webapp history read unavailable")
        return web.json_response({"error": "history_unavailable"}, status=503)


async def _export_history(request: web.Request) -> web.Response:
    if not _history_enabled(request):
        return web.json_response({"error": "history_unavailable"}, status=501)
    user: User = request[WEBAPP_USER]
    try:
        async with get_session() as session:
            exported = await webapp_history.export(
                session, user.id, request.query, _history_limits(request)
            )
    except webapp_history.HistoryNotFoundError:
        return web.json_response({"error": "not found"}, status=404)
    except webapp_history.HistoryExportTooLargeError:
        return web.json_response({"error": "history_export_too_large"}, status=413)
    except ValueError:
        return web.json_response({"error": "invalid_history_query"}, status=400)
    except (SQLAlchemyError, webapp_history.HistoryStoredDataError):
        logger.error("webapp history export unavailable")
        return web.json_response({"error": "history_unavailable"}, status=503)
    headers = {
        "Content-Disposition": f'attachment; filename="{exported.filename}"',
        "Cache-Control": "no-store",
        "X-History-Has-More": "true" if exported.has_more else "false",
    }
    if exported.next_cursor is not None:
        headers["X-History-Next-Cursor"] = exported.next_cursor
    return web.Response(
        body=exported.content, content_type="text/csv", charset="utf-8", headers=headers
    )


@routes.get("/export", name="webapp-export")
async def export_domains(request: web.Request) -> web.Response:
    if "kind" in request.query:
        return await _export_history(request)
    user: User = request[WEBAPP_USER]
    try:
        content, _ = await generate_user_csv(user.id)
    except Exception:
        logger.error("webapp export failed")
        return web.json_response({"error": "export_failed"}, status=503)
    filename = "domains_" + datetime.now(UTC).strftime("%Y-%m-%d") + ".csv"
    return web.Response(
        body=content,
        content_type="text/csv",
        charset="utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


# --- Setup ---


def create_webapp_app(
    *,
    settings: Settings,
    limits: Limits | None = None,
    redis: Redis[str] | None = None,
    rate_limiter: ApiRateLimiter | None = None,
) -> web.Application:
    """Create the sub-application for /api/webapp with its own middleware stack."""
    active_limits = limits or get_limits()
    sub = web.Application(
        client_max_size=import_transport_limit(active_limits),
        middlewares=[
            create_webapp_auth_middleware(settings),
            rate_limit_middleware,
        ],
    )

    # CORS (strict to configured origin)
    allowed = settings.webapp_origin.strip()
    if allowed:

        @web.middleware
        async def cors_mw(req: web.Request, handler: Any) -> Any:
            if req.method == "OPTIONS":
                resp = web.Response(status=204)
            else:
                resp = await handler(req)
            origin = req.headers.get("Origin", "")
            if origin == allowed or not origin:
                resp.headers["Access-Control-Allow-Origin"] = allowed if allowed else origin
                resp.headers["Access-Control-Allow-Headers"] = (
                    "X-Telegram-Init-Data, Authorization, Content-Type"
                )
                resp.headers["Access-Control-Allow-Methods"] = "GET,POST,PATCH,PUT,DELETE,OPTIONS"
                resp.headers["Access-Control-Allow-Credentials"] = "true"
                resp.headers["Access-Control-Expose-Headers"] = (
                    "Content-Disposition, Retry-After, X-History-Has-More, X-History-Next-Cursor"
                )
            return resp

        sub.middlewares.insert(0, cors_mw)  # type: ignore[arg-type]

    sub.add_routes(routes)
    sub[WEBAPP_SETTINGS] = settings
    sub[WEBAPP_LIMITS] = active_limits
    sub[WEBAPP_RATE_LIMITER] = (
        rate_limiter if rate_limiter is not None else RedisApiRateLimiter(redis)
    )
    if redis is not None:
        sub[WEBAPP_REDIS] = redis
    return sub


def setup_webapp_on_main(
    app: web.Application,
    *,
    settings: Settings,
    rate_limiter: ApiRateLimiter | None = None,
    limits: Limits | None = None,
) -> None:
    """Mount the webapp subapp at /api/webapp on the main aiohttp application."""
    sub = create_webapp_app(
        settings=settings, redis=app.get(WEBAPP_REDIS), rate_limiter=rate_limiter, limits=limits
    )
    app.add_subapp("/api/webapp", sub)
    logger.info(
        "Mounted /api/webapp (origin=%r, ttl=%s)",
        settings.webapp_origin,
        settings.webapp_initdata_ttl,
    )


__all__ = ["create_webapp_app", "routes", "setup_webapp_on_main"]
