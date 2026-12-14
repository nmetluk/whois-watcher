"""Small synthetic ORM corpus, deliberately covering every data relation.

No production fixtures or personal data. Called only with the dedicated newly
created SOURCE session; this module never creates tables or opens a connection.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import null
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import (
    AuditLog,
    DNSCache,
    DomainChange,
    DomainChangeEvent,
    DomainChangeRecipient,
    DomainGroup,
    EmailDeepCache,
    EmailIntelCache,
    SentNotification,
    SSLCache,
    SubdomainEnumCache,
    SystemEvent,
    User,
    UserDomain,
    UserDomainGroup,
    WhoisCache,
    WhoisCheckDownloadBatch,
    WhoisCheckIntent,
    Wishlist,
)


async def seed(session: AsyncSession) -> None:
    now = datetime(2026, 12, 12, 1, 2, 3, 456789, tzinfo=UTC)
    parent = "xn--e1afmkfd.xn--p1ai"
    original = "sub." + parent
    users = [
        User(
            telegram_id=127001,
            username="synthetic",
            language="ru",
            timezone="Europe/Moscow",
            notify_days=[1, 7, 30],
        ),
        User(telegram_id=127002, username=None, language="en", timezone="UTC", notify_days=[]),
    ]
    session.add_all(users)
    await session.flush()
    tracks = [
        UserDomain(
            user_id=users[0].id,
            domain=original,
            registrable_domain=parent,
            is_subdomain=True,
            note='synthetic\nкавычки ‘"’\u2028text',
            notify_days=None,
        ),
        UserDomain(
            user_id=users[1].id,
            domain="example.de",
            registrable_domain="example.de",
            note=None,
            is_muted=True,
            notify_days=[],
        ),
    ]
    group = DomainGroup(
        user_id=users[0].id, name="синтетическая группа", kind="personal", color=None
    )
    wish = Wishlist(
        user_id=users[0].id, domain=original, registrable_domain=parent, is_subdomain=True
    )
    session.add_all([*tracks, group, wish])
    await session.flush()
    session.add(UserDomainGroup(user_domain_id=tracks[0].id, group_id=group.id))
    session.add_all(
        [
            WhoisCache(
                domain=parent,
                registrar="Synthetic",
                status=["ok", "clientTransferProhibited"],
                name_servers=["ns1.example.com", "ns2.example.com"],
                raw_data={
                    "unicode": "пример",
                    "array": [None, False, 1, 1.25, 9007199254740993],
                    "nested": {"x": "\\\n"},
                },
                fetched_at=now,
                last_successful_fetch_at=now,
                last_result_code="ok",
            ),
            # Successful DENIC observation with no expiry; NULL result metadata is
            # legal legacy state and must survive rather than receive a backfill.
            WhoisCache(
                domain="example.de",
                status=["connect"],
                fetched_at=now,
                last_successful_fetch_at=now,
            ),
            DNSCache(
                domain=original,
                a_records=[],
                aaaa_records=None,
                ns_records=["ns.example.com"],
                last_checked_at=now,
                last_successful_check_at=now - timedelta(days=1),
                last_result_code="partial",
                fail_count=1,
                last_error="synthetic partial",
                observation_generation=UUID(int=135),
                observation_issued=4,
                observation_accepted=3,
            ),
            SSLCache(
                domain=original,
                has_certificate=False,
                is_reachable=True,
                last_checked_at=now,
                last_successful_check_at=now,
                last_result_code="no_https",
            ),
            EmailIntelCache(
                domain=original,
                mx_records=[{"priority": 10, "host": "mail.example.com"}],
                dmarc_pct=50,
                fetched_at=now,
                last_successful_check_at=now,
                last_attempt_at=now,
                last_result_code="ok",
            ),
            EmailDeepCache(domain=original, spf={"synthetic": ["a", None]}, mta_sts=None),
            SubdomainEnumCache(registrable_domain=parent, subdomains=[original], fetched_at=now),
            SentNotification(
                user_id=users[0].id,
                domain=original,
                notification_type="expiry",
                days_before=7,
                expires_at=now + timedelta(days=7),
                sent_at=now,
            ),
            DomainChange(
                domain=parent,
                change_type="registrar",
                old_value=None,
                new_value={"registrar": "Synthetic"},
                detected_at=now,
            ),
            # Above metadata64KiB, safely below existing row1MiB/data128MiB
            # limits. This synthetic content is never printed or logged.
            SystemEvent(
                event_type="synthetic_restore",
                severity="info",
                details={"test": True, "payload": "x" * 70000},
            ),
            AuditLog(
                level="info",
                category="other",
                actor="system",
                message="synthetic only",
                context={"null": None},
            ),
        ]
    )
    batch = WhoisCheckDownloadBatch(id=UUID(int=127), initial_count=1)
    session.add_all(
        [
            batch,
            # A completed cursor can outlive every original intent after retention.
            # Current child count is not the immutable original initial_count.
            WhoisCheckDownloadBatch(
                id=UUID(int=131),
                initial_count=3,
                next_ordinal=3,
                # ORM None omits an INSERT column with a server default. This
                # retained terminal header requires an actual SQL NULL.
                next_attempt_at=null(),
                initial_done_at=now,
            ),
        ]
    )
    await session.flush()
    session.add_all(
        [
            WhoisCheckIntent(
                id=UUID(int=128),
                tracked_id=tracks[0].id,
                target_domain=parent,
                source="bot_download",
                download_batch_id=batch.id,
                download_batch_size=1,
                download_ordinal=0,
            ),
            # Expired durable worker lease is valid recovery input, not corruption.
            WhoisCheckIntent(
                id=UUID(int=129),
                wishlist_id=wish.id,
                target_domain=parent,
                source="webapp_wishlist",
                state="running",
                lease_token=UUID(int=130),
                lease_until=now - timedelta(seconds=120),
                dispatch_epoch=2,
                attempts=3,
            ),
            WhoisCheckIntent(
                id=UUID(int=132),
                tracked_id=tracks[1].id,
                target_domain="example.de",
                source="webapp_import",
                state="completed",
                dispatch_epoch=3,
                attempts=4,
                finished_at=now - timedelta(days=60),
                outcome="lookup_error",
            ),
        ]
    )
    await session.flush()
    # New history data is part of the actual populated dump/oracle, not merely
    # empty new relations. Order2 changed A→empty; order3 retained it after a
    # partial error; issued4 is an unfinished reservation, not an observation.
    from src.config.limits import Limits
    from src.domain_history.snapshots import Context, Values, project

    payload = project(
        "dns",
        "a_changed",
        Values(a_records=["192.0.2.1"]),
        Values(a_records=[]),
        Context(
            ns_unchanged=True, old_ns=["ns.example.com"], new_ns=["ns.example.com"], whois_ns=None
        ),
        Limits(_env_file=None),
    )
    recorded = now - timedelta(days=1)
    event = DomainChangeEvent(
        id=UUID(int=133),
        observation_id=UUID(int=134),
        schema_version=1,
        subsystem="dns",
        kind="a_changed",
        target_domain=original,
        scope="original",
        cache_generation=UUID(int=135),
        observation_order=2,
        detected_at=recorded,
        previous_observed_at=now - timedelta(days=2),
        recorded_at=recorded,
        producer="check_dns",
        source_code="dns",
        payload=payload.model_dump(mode="json", by_alias=True, exclude_unset=True),
    )
    session.add(event)
    await session.flush()
    session.add(
        DomainChangeRecipient(
            id=UUID(int=136),
            event_id=event.id,
            user_domain_id=tracks[0].id,
            user_id=users[0].id,
            recorded_at=recorded,
            subsystem="dns",
            queue_state="job_returned",
            delivery_state="unknown",
            reason="network_unknown",
            error_code="network_unknown",
            attempt_token=UUID(int=137),
            started_at=recorded,
        )
    )
    await session.flush()
    # Real deletion leaves an ordinary sequence gap. No nextval/setval repair.
    gap = AuditLog(level="info", category="other", message="temporary synthetic gap")
    session.add(gap)
    await session.flush()
    await session.delete(gap)
    await session.flush()
