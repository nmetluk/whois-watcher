"""Nullable per-subsystem freshness metadata, no historical reconstruction."""

import sqlalchemy as sa
from alembic import op

revision = "20261211_freshness"
down_revision = "20261210_whois_intents"
branch_labels = None
depends_on = None

CHECKS = [
    (
        "whois_cache",
        [
            (
                "ck_whois_result_code",
                "last_result_code IN ('ok','timeout','not_found','rate_limited','parse_error','network_error','unavailable','unsupported_tld')",
            ),
            ("ck_whois_result_attempt", "last_result_code IS NULL OR fetched_at IS NOT NULL"),
            (
                "ck_whois_result_success",
                "last_result_code <> 'ok' OR last_successful_fetch_at IS NOT NULL",
            ),
        ],
    ),
    (
        "dns_cache",
        [
            (
                "ck_dns_result_code",
                "last_result_code IN ('ok','partial','invalid_domain','nxdomain','no_records','timeout','servfail','resolver_unreachable','disabled','internal_error')",
            ),
            ("ck_dns_result_attempt", "last_result_code IS NULL OR last_checked_at IS NOT NULL"),
            (
                "ck_dns_result_success",
                "last_result_code <> 'ok' OR last_successful_check_at IS NOT NULL",
            ),
        ],
    ),
    (
        "ssl_cache",
        [
            (
                "ck_ssl_result_code",
                "last_result_code IN ('ok','connection_refused','connection_timeout','tls_handshake_failed','no_https','invalid_certificate','internal_error')",
            ),
            ("ck_ssl_result_attempt", "last_result_code IS NULL OR last_checked_at IS NOT NULL"),
            (
                "ck_ssl_result_success",
                "last_result_code <> 'ok' OR last_successful_check_at IS NOT NULL",
            ),
        ],
    ),
    (
        "email_intel_cache",
        [
            (
                "ck_email_intel_result_code",
                "last_result_code IN ('ok','partial','nxdomain','dns_unreachable','timeout','dns_error','parser_error','internal_error')",
            ),
            (
                "ck_email_intel_result_attempt",
                "last_result_code IS NULL OR last_attempt_at IS NOT NULL",
            ),
            (
                "ck_email_intel_result_success",
                "last_result_code <> 'ok' OR last_successful_check_at IS NOT NULL",
            ),
            (
                "ck_email_intel_result_pair",
                "(last_result_code IS NULL) = (last_attempt_at IS NULL)",
            ),
        ],
    ),
]


def upgrade() -> None:
    for table, checks in CHECKS:
        op.add_column(table, sa.Column("last_result_code", sa.Text(), nullable=True))
        if table == "email_intel_cache":
            op.add_column(
                table, sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True)
            )
        for name, condition in checks:
            op.create_check_constraint(name, table, condition)


def downgrade() -> None:
    for table, checks in reversed(CHECKS):
        for name, _ in reversed(checks):
            op.drop_constraint(name, table, type_="check")
        if table == "email_intel_cache":
            op.drop_column(table, "last_attempt_at")
        op.drop_column(table, "last_result_code")
