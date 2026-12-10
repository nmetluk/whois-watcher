"""Batch summary over the typed DomainService batch entrypoint; transaction owned by caller."""

from typing import Any

from src.db.models import User
from src.services.csv_io import ParsedFileResult
from src.services.domains import DomainService


async def import_portfolio(
    service: DomainService, user: User, parsed: ParsedFileResult
) -> dict[str, Any]:
    counts = {
        "added": 0,
        "added_pending": 0,
        "already_tracked": 0,
        "limit_reached": 0,
        "invalid": len(parsed.invalid_lines),
        "duplicates_in_file": parsed.duplicates_in_file,
    }
    errors = [
        {
            "position": pos,
            "domain": value[:80],
            "code": "invalid_domain",
            "status": "invalid_domain",
        }
        for pos, value in zip(parsed.invalid_positions[:5], parsed.invalid_lines[:5], strict=True)
    ]
    results = await service.add_many_for_user(user_id=user.id, domain_inputs=parsed.valid_domains)
    for domain, result in zip(parsed.valid_domains, results, strict=True):
        match result.status:
            case "added" | "added_pending" | "already_tracked" | "limit_reached":
                counts[result.status] += 1
            case "invalid_domain":
                counts["invalid"] += 1
            case _:
                raise ValueError("unexpected_add_status")
        if result.status in ("invalid_domain", "limit_reached") and len(errors) < 5:
            errors.append(
                {
                    "position": parsed.valid_positions[domain],
                    "domain": domain[:80],
                    "code": result.status,
                    "status": result.status,
                }
            )
    return {
        "ok": True,
        **counts,
        "imported": counts["added"] + counts["added_pending"] + counts["already_tracked"],
        "total": parsed.total_records,
        "truncated": False,
        "errors": errors,
    }
