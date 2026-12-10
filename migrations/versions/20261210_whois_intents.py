"""Durable WHOIS intents and download eligibility (ADR047)."""

import sqlalchemy as sa
from alembic import op

revision = "20261210_whois_intents"
down_revision = "20261206_mute_ip_same_ns"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE whois_check_download_batches (
            id uuid PRIMARY KEY,
            initial_count integer NOT NULL CHECK (initial_count > 0),
            created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
            next_ordinal integer NOT NULL DEFAULT 0,
            accepted_count integer NOT NULL DEFAULT 0,
            anchor_at timestamptz,
            anchor_ordinal integer,
            last_eligible_at timestamptz,
            last_ordinal integer,
            next_attempt_at timestamptz DEFAULT CURRENT_TIMESTAMP,
            lease_token uuid,
            lease_until timestamptz,
            initial_done_at timestamptz,
            UNIQUE (id,initial_count),
            CHECK (0 <= accepted_count AND accepted_count <= next_ordinal AND next_ordinal <= initial_count),
            CHECK (
                (accepted_count=0 AND num_nonnulls(anchor_at,anchor_ordinal,last_eligible_at,last_ordinal)=0)
                OR (accepted_count>0 AND num_nonnulls(anchor_at,anchor_ordinal,last_eligible_at,last_ordinal)=4
                    AND 0 <= anchor_ordinal AND anchor_ordinal <= last_ordinal
                    AND last_ordinal < next_ordinal
                    AND last_eligible_at >= anchor_at + (last_ordinal-anchor_ordinal)*interval '1 second'
                    AND accepted_count <= last_ordinal-anchor_ordinal+1)),
            CHECK ((lease_token IS NULL AND lease_until IS NULL)
                OR (lease_token IS NOT NULL AND lease_until IS NOT NULL AND next_ordinal < initial_count)),
            CHECK ((next_ordinal < initial_count AND next_attempt_at IS NOT NULL AND initial_done_at IS NULL)
                OR (next_ordinal=initial_count AND next_attempt_at IS NULL AND initial_done_at IS NOT NULL))
        )
        """
    )
    op.execute(
        """
        CREATE INDEX ix_whois_download_batches_due
            ON whois_check_download_batches(next_attempt_at,id)
            WHERE next_ordinal < initial_count
        """
    )
    op.execute(
        """
        CREATE INDEX ix_whois_download_batches_retention
            ON whois_check_download_batches(initial_done_at,id)
            WHERE initial_done_at IS NOT NULL
        """
    )
    op.execute(
        """
        CREATE TABLE whois_check_intents (
            id uuid PRIMARY KEY,
            tracked_id bigint UNIQUE REFERENCES user_domains(id) ON DELETE CASCADE,
            wishlist_id bigint UNIQUE REFERENCES wishlist(id) ON DELETE CASCADE,
            target_domain text NOT NULL REFERENCES whois_cache(domain) ON DELETE RESTRICT,
            download_batch_id uuid,
            download_batch_size integer,
            download_ordinal integer,
            dispatch_eligible_at timestamptz,
            initial_eligible_at timestamptz,
            FOREIGN KEY (download_batch_id,download_batch_size)
                REFERENCES whois_check_download_batches(id,initial_count) ON DELETE RESTRICT,
            UNIQUE (download_batch_id,download_ordinal),
            source text NOT NULL CHECK (source IN (
                'webapp_add','webapp_import','webapp_wishlist','bot_add','bot_whois_add',
                'bot_subdomain','bot_subdomain_all','bot_download','bot_wishlist_add',
                'bot_wishlist_move')),
            state text NOT NULL DEFAULT 'ready' CHECK (state IN (
                'ready','publishing','awaiting_ack','running','completed','canceled')),
            dispatch_epoch bigint NOT NULL DEFAULT 0 CHECK (dispatch_epoch >= 0),
            attempts bigint NOT NULL DEFAULT 0 CHECK (attempts >= 0),
            created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
            next_attempt_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
            lease_token uuid,
            lease_until timestamptz,
            finished_at timestamptz,
            outcome text CHECK (outcome IN ('lookup_success','lookup_error')),
            last_error_code text CHECK (last_error_code IN (
                'redis_unavailable','publication_unknown','job_missing',
                'job_terminal_without_receipt','invalid_job','parent_busy',
                'worker_lease_expired','invalid_identity')),
            CONSTRAINT ck_download_pacing CHECK (
                (source='bot_download' AND download_batch_id IS NOT NULL
                    AND download_batch_size IS NOT NULL AND download_batch_size > 0
                    AND download_ordinal IS NOT NULL AND 0 <= download_ordinal
                    AND download_ordinal < download_batch_size
                    AND (initial_eligible_at IS NULL OR (dispatch_eligible_at IS NOT NULL AND dispatch_eligible_at=initial_eligible_at))
                    AND (state NOT IN ('awaiting_ack','running','completed') OR initial_eligible_at IS NOT NULL))
                OR (source<>'bot_download' AND num_nonnulls(download_batch_id,download_batch_size,
                    download_ordinal,dispatch_eligible_at,initial_eligible_at)=0)),
            CONSTRAINT ck_intent_owner CHECK (num_nonnulls(tracked_id,wishlist_id)=1),
            CONSTRAINT ck_intent_source CHECK (
                (wishlist_id IS NOT NULL AND source IN ('webapp_wishlist','bot_wishlist_add'))
                OR (tracked_id IS NOT NULL AND source IN (
                    'webapp_add','webapp_import','bot_add','bot_whois_add','bot_subdomain',
                    'bot_subdomain_all','bot_download','bot_wishlist_move'))),
            CONSTRAINT ck_intent_target CHECK (
                octet_length(target_domain) BETWEEN 1 AND 253
                AND target_domain ~ '^[a-z0-9.-]+$'),
            CONSTRAINT ck_intent_lease CHECK (
                (state IN ('publishing','running') AND lease_token IS NOT NULL AND lease_until IS NOT NULL)
                OR (state NOT IN ('publishing','running') AND lease_token IS NULL AND lease_until IS NULL)),
            CONSTRAINT ck_intent_finish CHECK (
                (state='completed' AND finished_at IS NOT NULL AND outcome IS NOT NULL)
                OR (state='canceled' AND finished_at IS NOT NULL AND outcome IS NULL)
                OR (state IN ('ready','publishing','awaiting_ack','running') AND finished_at IS NULL AND outcome IS NULL))
        )
        """
    )
    op.execute(
        """
        CREATE INDEX ix_whois_intents_due ON whois_check_intents(next_attempt_at,id)
            WHERE state IN ('ready','publishing','awaiting_ack','running')
              AND (source<>'bot_download' OR initial_eligible_at IS NOT NULL)
        """
    )
    op.execute(
        """
        CREATE INDEX ix_whois_intents_retention ON whois_check_intents(finished_at,id)
            WHERE state IN ('completed','canceled')
        """
    )
    op.execute(
        """
        CREATE INDEX ix_whois_intents_target ON whois_check_intents(target_domain)
        """
    )


def downgrade() -> None:
    bind = op.get_bind()
    active = bind.execute(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM whois_check_intents WHERE state NOT IN ('completed','canceled')) OR EXISTS (SELECT 1 FROM whois_check_download_batches WHERE next_ordinal < initial_count)"
        )
    ).scalar_one()
    if active:
        raise RuntimeError("Cannot downgrade with pending WHOIS intents or initial download work")
    op.drop_table("whois_check_intents")
    op.drop_table("whois_check_download_batches")
