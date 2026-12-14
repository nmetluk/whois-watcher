"""Immutable domain history, owned delivery evidence and observation ordering (ADR051)."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261214_domain_history"
down_revision = "20261211_freshness"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("whois_cache", sa.Column("observation_generation", sa.Uuid(), nullable=True))
    op.add_column(
        "whois_cache",
        sa.Column("observation_issued", sa.BigInteger(), server_default="0", nullable=False),
    )
    op.add_column(
        "whois_cache",
        sa.Column("observation_accepted", sa.BigInteger(), server_default="0", nullable=False),
    )
    op.add_column("dns_cache", sa.Column("observation_generation", sa.Uuid(), nullable=True))
    op.add_column(
        "dns_cache",
        sa.Column("observation_issued", sa.BigInteger(), server_default="0", nullable=False),
    )
    op.add_column(
        "dns_cache",
        sa.Column("observation_accepted", sa.BigInteger(), server_default="0", nullable=False),
    )
    op.add_column("ssl_cache", sa.Column("observation_generation", sa.Uuid(), nullable=True))
    op.add_column(
        "ssl_cache",
        sa.Column("observation_issued", sa.BigInteger(), server_default="0", nullable=False),
    )
    op.add_column(
        "ssl_cache",
        sa.Column("observation_accepted", sa.BigInteger(), server_default="0", nullable=False),
    )
    op.add_column(
        "email_intel_cache", sa.Column("observation_generation", sa.Uuid(), nullable=True)
    )
    op.add_column(
        "email_intel_cache",
        sa.Column("observation_issued", sa.BigInteger(), server_default="0", nullable=False),
    )
    op.add_column(
        "email_intel_cache",
        sa.Column("observation_accepted", sa.BigInteger(), server_default="0", nullable=False),
    )
    op.create_unique_constraint("uq_user_domains_id_owner", "user_domains", ["id", "user_id"])
    op.create_table(
        "domain_change_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("observation_id", sa.Uuid(), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("subsystem", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("target_domain", sa.Text(), nullable=False),
        sa.Column("scope", sa.Text(), nullable=False),
        sa.Column("cache_generation", sa.Uuid(), nullable=False),
        sa.Column("observation_order", sa.BigInteger(), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("previous_observed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("producer", sa.Text(), nullable=False),
        sa.Column("source_code", sa.Text(), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.CheckConstraint(
            "(subsystem='whois' AND kind IN ('expires_at','registrar','ns','status','registrant_changed','privacy_changed')) OR (subsystem='dns' AND kind IN ('a_changed','aaaa_changed','ns_changed','ns_mismatch_detected','ns_mismatch_resolved','became_unreachable','became_reachable')) OR (subsystem='ssl' AND kind IN ('certificate_changed','became_unreachable','became_reachable')) OR (subsystem='email' AND kind IN ('mx_changed','spf_changed','dmarc_changed','dkim_changed','became_unreachable','became_reachable'))",
            name="ck_history_kind",
        ),
        sa.CheckConstraint(
            "(subsystem='whois' AND scope='registrable') OR (subsystem IN ('dns','ssl','email') AND scope='original')",
            name="ck_history_scope",
        ),
        sa.CheckConstraint("jsonb_typeof(payload)='object'", name="ck_history_payload"),
        sa.CheckConstraint(
            "producer IN ('check_domain','check_dns','check_ssl','check_email_intel')",
            name="ck_history_producer",
        ),
        sa.CheckConstraint(
            "source_code IN ('unknown','dns','tls','rdap','whois','proxy_rdap','proxy_whois','proxy_whois_ru','proxy_none')",
            name="ck_history_source",
        ),
        sa.CheckConstraint("observation_order>0", name="ck_history_order"),
        sa.CheckConstraint("schema_version=1", name="ck_history_version"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "recorded_at", "subsystem", name="uq_history_event_metadata"),
        sa.UniqueConstraint("observation_id", "kind", name="uq_history_observation_kind"),
        sa.UniqueConstraint(
            "subsystem",
            "target_domain",
            "cache_generation",
            "observation_order",
            "kind",
            name="uq_history_order_kind",
        ),
    )
    op.create_index(
        "ix_history_events_retention", "domain_change_events", ["recorded_at", "id"], unique=False
    )
    op.create_table(
        "domain_change_recipients",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("user_domain_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("subsystem", sa.Text(), nullable=False),
        sa.Column("queue_state", sa.Text(), nullable=False),
        sa.Column("delivery_state", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("attempt_token", sa.Uuid(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("telegram_message_id", sa.BigInteger(), nullable=True),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "delivery_state <> 'rejected' OR (reason IS NOT NULL AND finished_at IS NOT NULL)",
            name="ck_history_rejection",
        ),
        sa.CheckConstraint(
            "delivery_state <> 'telegram_accepted' OR (accepted_at IS NOT NULL AND telegram_message_id IS NOT NULL AND telegram_message_id>0 AND finished_at IS NOT NULL)",
            name="ck_history_acceptance",
        ),
        sa.CheckConstraint(
            "delivery_state IN ('not_requested','awaiting','unknown','telegram_accepted','rejected','suppressed')",
            name="ck_history_delivery_state",
        ),
        sa.CheckConstraint(
            "delivery_state NOT IN ('not_requested','awaiting','suppressed') OR attempt_token IS NULL",
            name="ck_history_no_attempt",
        ),
        sa.CheckConstraint(
            "delivery_state NOT IN ('unknown','telegram_accepted','rejected') OR attempt_token IS NOT NULL",
            name="ck_history_attempt_required",
        ),
        sa.CheckConstraint(
            "delivery_state='telegram_accepted' OR (accepted_at IS NULL AND telegram_message_id IS NULL)",
            name="ck_history_acceptance_only",
        ),
        sa.CheckConstraint(
            "error_code IN ('mute','toggle','blocked','same_ns','parent_route_not_supported','missing_subscription','provider_forbidden','provider_bad_request','network_unknown','cancelled','commit_unknown','local_render_error','queue_unavailable','queue_unknown','privacy_summary')",
            name="ck_history_error_code",
        ),
        sa.CheckConstraint(
            "queue_state IN ('not_requested','pending','job_returned','dedup_unconfirmed','enqueue_failed','enqueue_unknown')",
            name="ck_history_queue_state",
        ),
        sa.CheckConstraint(
            "reason IN ('mute','toggle','blocked','same_ns','parent_route_not_supported','missing_subscription','provider_forbidden','provider_bad_request','network_unknown','cancelled','commit_unknown','local_render_error','queue_unavailable','queue_unknown','privacy_summary')",
            name="ck_history_reason",
        ),
        sa.CheckConstraint(
            "(attempt_token IS NULL) = (started_at IS NULL)", name="ck_history_attempt_pair"
        ),
        sa.CheckConstraint(
            "attempt_token IS NOT NULL OR finished_at IS NULL", name="ck_history_finish_attempt"
        ),
        sa.ForeignKeyConstraint(
            ["event_id", "recorded_at", "subsystem"],
            [
                "domain_change_events.id",
                "domain_change_events.recorded_at",
                "domain_change_events.subsystem",
            ],
            name="fk_history_recipient_event",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_domain_id", "user_id"],
            ["user_domains.id", "user_domains.user_id"],
            name="fk_history_recipient_owner",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_domain_id", "event_id", name="uq_history_recipient_event"),
    )
    op.create_index(
        "ix_history_recipient_event", "domain_change_recipients", ["event_id", "id"], unique=False
    )
    op.create_index(
        "ix_history_recipient_feed",
        "domain_change_recipients",
        ["user_id", "user_domain_id", "recorded_at", "id"],
        unique=False,
    )
    op.create_index(
        "ix_history_recipient_filter",
        "domain_change_recipients",
        ["user_id", "user_domain_id", "subsystem", "recorded_at", "id"],
        unique=False,
    )
    op.create_index(
        "ix_history_recipient_retention",
        "domain_change_recipients",
        ["recorded_at", "id"],
        unique=False,
    )
    op.create_check_constraint(
        "ck_whois_observation_order",
        "whois_cache",
        "(observation_generation IS NULL AND observation_issued=0 AND observation_accepted=0)\n OR (observation_generation IS NOT NULL AND observation_issued>=1\n AND observation_accepted>=0 AND observation_accepted<=observation_issued)",
    )
    op.create_check_constraint(
        "ck_dns_observation_order",
        "dns_cache",
        "(observation_generation IS NULL AND observation_issued=0 AND observation_accepted=0)\n OR (observation_generation IS NOT NULL AND observation_issued>=1\n AND observation_accepted>=0 AND observation_accepted<=observation_issued)",
    )
    op.create_check_constraint(
        "ck_ssl_observation_order",
        "ssl_cache",
        "(observation_generation IS NULL AND observation_issued=0 AND observation_accepted=0)\n OR (observation_generation IS NOT NULL AND observation_issued>=1\n AND observation_accepted>=0 AND observation_accepted<=observation_issued)",
    )
    op.create_check_constraint(
        "ck_email_intel_observation_order",
        "email_intel_cache",
        "(observation_generation IS NULL AND observation_issued=0 AND observation_accepted=0)\n OR (observation_generation IS NOT NULL AND observation_issued>=1\n AND observation_accepted>=0 AND observation_accepted<=observation_issued)",
    )


def downgrade() -> None:
    op.drop_table("domain_change_recipients")
    op.drop_table("domain_change_events")
    op.drop_constraint("uq_user_domains_id_owner", "user_domains", type_="unique")
    for table, kind in (
        ("email_intel_cache", "email_intel"),
        ("ssl_cache", "ssl"),
        ("dns_cache", "dns"),
        ("whois_cache", "whois"),
    ):
        op.drop_constraint("ck_" + kind + "_observation_order", table, type_="check")
        for column in ("observation_accepted", "observation_issued", "observation_generation"):
            op.drop_column(table, column)
