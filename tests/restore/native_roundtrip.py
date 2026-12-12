"""Actual public producer and private execution core on bounded own CI PG.

The unmerged source has no production approval. The source authorization RPC is
therefore an explicit autospec boundary ONLY in this artifact rehearsal, as in
049's private artifact tests. All storage/SQL/tools/restore/oracle code is real.
"""

from __future__ import annotations

import asyncio
import os
import re
import select
import struct
import threading
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from unittest.mock import patch

from sqlalchemy import select as sql_select
from sqlalchemy import text, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from scripts.release_lib import drill_execution
from scripts.release_lib.contracts import canonical, digest, require
from scripts.release_lib.drill_state import DrillStore
from scripts.release_lib.drill_transfer import FdReader
from src.config.limits import Limits
from src.config.settings import Settings
from src.db.models import User, UserDomain
from src.db.repositories.restore_inspection import RestoreInspectionRepository
from src.services.backup_producer import BackupProducer, SnapshotEnrichment
from src.services.restore_contracts import ProducerIdentity
from src.services.restore_io import owned_task, owned_thread
from src.services.restore_oracle import OracleBudget
from src.services.restore_schema import catalog_digest
from src.utils.restore_sql import CATALOG_OBJECT_QUERY, CATALOG_QUERY, RELATIONS, SEQUENCE_TABLES
from tests.restore.native_backup import source_tools
from tests.restore.native_data import seed


@contextmanager
def inspection_diagnostics():
    """Observe the actual repository, without extra SQL or changing failures.

    Only fixed, reviewed error codes are emitted. Never print an arbitrary
    exception, SQL, database values, stderr or a provider response.
    """
    from contextlib import ExitStack

    from scripts.release_lib.contracts import ReleaseError

    factory = drill_execution.inspection
    codes = {
        "source_schema_profile",
        "independent_cluster",
        "schema_profile",
        "data_invariants",
        "sequence_high_water",
        "data_oracle_mismatch",
        "inspection_metadata_limit",
        "oracle_byte_limit",
    }
    with ExitStack() as stack:

        def observed(owner, expected):
            repo = factory(owner, expected)
            verify = repo.verify
            read_json = repo._json

            async def json_observed(query):
                result = await read_json(query)
                if query == CATALOG_QUERY:
                    catalog_diagnostics("TARGET", result)
                return result

            async def verify_observed(*args, **kwargs):
                try:
                    return await verify(*args, **kwargs)
                except Exception as error:
                    code = (
                        error.args[0]
                        if isinstance(error, ReleaseError)
                        and len(error.args) == 1
                        and isinstance(error.args[0], str)
                        and error.args[0] in codes
                        else "unclassified_inspection_error"
                    )
                    if code == "schema_profile":
                        try:
                            catalog_object_diagnostics(
                                "TARGET", await read_json(CATALOG_OBJECT_QUERY)
                            )
                        except Exception:
                            print("Restore: catalog object diagnostics unavailable", flush=True)
                    print("Restore: actual target inspection rejected: " + code, flush=True)
                    raise

            stack.enter_context(
                patch.object(repo, "verify", autospec=True, side_effect=verify_observed)
            )
            stack.enter_context(
                patch.object(repo, "_json", autospec=True, side_effect=json_observed)
            )
            return repo

        stack.enter_context(
            patch.object(drill_execution, "inspection", autospec=True, side_effect=observed)
        )
        yield


def catalog_diagnostics(role, value):
    """Fixed section hashes only; never raw schema expressions or row values."""
    from scripts.release_lib.contracts import require

    require(role in ("SOURCE", "TARGET"), "fixture_catalog_role")
    allowed = {
        "relations",
        "columns",
        "constraints",
        "indexes",
        "sequences",
        "functions",
        "triggers",
        "extensions",
        "schemas",
        "sequence_ownership",
        "nonrow_types",
        "casts",
        "event_triggers",
        "large_objects",
        "security_labels",
        "policies",
        "inheritance",
        "extended_statistics",
        "languages",
        "public_operators",
        "public_collations",
        "public_rules",
        "foreign_servers",
        "foreign_wrappers",
        "publications",
        "subscriptions",
        "public_textsearch",
    }
    sections = {}
    if isinstance(value, dict):
        for name in sorted(allowed & value.keys()):
            item = value[name]
            if isinstance(item, dict):
                sha = item.get("sha256")
                if isinstance(sha, str) and re.fullmatch("[0-9a-f]{64}", sha):
                    sections[name] = sha
    if sections:
        print("RESTORE_" + role + "_CATALOG_DIGEST=" + catalog_digest(value), flush=True)
        print("RESTORE_" + role + "_CATALOG_SECTIONS=" + canonical(sections).decode(), flush=True)


def catalog_object_diagnostics(role, value):
    from scripts.release_lib.contracts import require

    require(role in ("SOURCE", "TARGET"), "fixture_catalog_role")
    require(len(canonical(value)) <= 65536, "fixture_object_metadata_limit")
    tables = {name for name, _, _ in RELATIONS}
    result = {}
    if isinstance(value, dict):
        for section in ("constraints", "indexes"):
            rows = value.get(section)
            if not isinstance(rows, list):
                continue
            safe = []
            for row in rows:
                if (
                    isinstance(row, list)
                    and len(row) == 5
                    and isinstance(row[0], str)
                    and row[0] in tables
                    and isinstance(row[1], str)
                    and re.fullmatch("[a-z][a-z0-9_]{0,62}", row[1])
                    and all(
                        isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v) for v in row[2:4]
                    )
                    and isinstance(row[4], int)
                    and not isinstance(row[4], bool)
                    and 0 <= row[4] <= 65536
                ):
                    safe.append(row)
            result[section] = safe
    if result:
        print("RESTORE_" + role + "_CATALOG_OBJECTS=" + canonical(result).decode(), flush=True)


async def roundtrip(root, source, engine, settings, expected, source_sha, run, *, populated=True):
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session, session.begin():
        if populated:
            await seed(session)

    async def sequence_values():
        async with engine.connect() as connection, connection.begin():
            return {
                name: (
                    await connection.execute(
                        text('SELECT last_value,is_called FROM public."' + name + '_id_seq"')
                    )
                ).one()
                for name in SEQUENCE_TABLES
            }

    before_sequences = await sequence_values()

    mutated = []

    async def concurrent_commit():
        # A separate actual SOURCE connection commits after export and before
        # pg_dump. It is disposed before dump, within the same connection cap.
        writer = create_async_engine(settings.postgres_dsn, pool_size=1, max_overflow=0)
        try:
            async with writer.begin() as connection:
                user = (
                    await connection.execute(sql_select(User.id).where(User.telegram_id == 127001))
                ).scalar_one()
                changed = (
                    (
                        await connection.execute(
                            update(UserDomain)
                            .where(UserDomain.user_id == user)
                            .values(note="synthetic commit AFTER exported snapshot")
                            .returning(UserDomain.id)
                        )
                    )
                    .scalars()
                    .all()
                )
                assert len(changed) == 1
                mutated.extend(changed)
        finally:
            await writer.dispose()

    settings = Settings.model_validate(
        {
            **settings.model_dump(),
            "backup_dir": str(root / "backups"),
            "restore_drill_enabled": True,
            # Valid configuration shape; no SSH profile/key is provisioned or
            # consumed by this explicit producer/core artifact boundary.
            "restore_drill_control_profile": root / "unavailable-ssh-profile.json",
        }
    )
    assert not settings.restore_drill_control_profile.exists()
    # Identity of the artifact-rehearsal descriptor, not a fabricated managed
    # production release or proof of a release that was never built.
    fixture_id = digest(canonical({"source": source_sha, "image": source.resource.image}))
    producer = BackupProducer(
        settings,
        Limits(),
        SnapshotEnrichment(
            engine,
            ProducerIdentity(
                "synthetic-artifact-rehearsal",
                source_sha,
                fixture_id,
                "docker-containerd-platform-manifest-v1",
                source.resource.image,
            ),
            expected,
        ),
    )
    print("Restore: same-snapshot actual custom dump + full source COPY oracle", flush=True)
    with source_tools(source, before_dump=concurrent_commit if populated else None) as dumps:
        result = await producer.run()
    assert (
        len(dumps) == 1 and len(mutated) == int(populated) and result.ok and result.drill_eligible
    )
    assert producer.store is not None and producer.manifest is not None
    if populated:
        assert all(table.rows > 0 for table in producer.manifest.tables)
    else:
        assert all(
            table.rows == (1 if table.table == "public.alembic_version" else 0)
            for table in producer.manifest.tables
        )
        assert all(
            table.copy_bytes == 21
            for table in producer.manifest.tables
            if table.table != "public.alembic_version"
        )
    pin = None

    def capture_pin():
        nonlocal pin
        pin = producer.store.pin(datetime.now(UTC))

    try:
        # Transfer FD ownership before the acquisition thread can complete;
        # cancellation of its await must not lose a late acquired pin.
        await owned_thread(capture_pin)
        assert pin is not None
        await pinned_roundtrip(root, engine, expected, fixture_id, run, pin, populated=populated)
        assert await sequence_values() == before_sequences
    finally:
        if pin is not None:
            await owned_thread(pin.close)


async def pinned_roundtrip(root, engine, expected, fixture_id, run, pin, *, populated):
    async with engine.connect() as connection, connection.begin():
        repo = RestoreInspectionRepository(connection, expected)
        await repo.configure()
        live_before = await repo.oracle(pin.key(), OracleBudget())
    # The completed backup/oracle names the old SAME snapshot. A concurrent
    # commit is legitimate, and must not be mistaken for RPO0 live equality.
    assert (live_before != pin.manifest.tables) is populated
    assert [v for v in live_before if v.table != "public.user_domains"] == [
        v for v in pin.manifest.tables if v.table != "public.user_domains"
    ]
    store = DrillStore(root / "agent", create=True)
    read_fd, write_fd = os.pipe()
    cancelled = threading.Event()
    transfer_deadline = time.monotonic() + 120

    def send():
        os.set_blocking(write_fd, False)
        try:

            def write(data):
                offset = 0
                while offset < len(data):
                    require(not cancelled.is_set(), "fixture_transfer_cancelled")
                    remaining = transfer_deadline - time.monotonic()
                    require(remaining > 0, "fixture_transfer_deadline")
                    _, ready, _ = select.select([], [write_fd], [], min(0.1, remaining))
                    if ready:
                        try:
                            count = os.write(write_fd, data[offset : offset + 65536])
                        except BlockingIOError:
                            continue
                        require(count > 0, "fixture_transfer_write")
                        offset += count

            pin.verify()
            write(struct.pack("!I", 32) + pin.key() + struct.pack("!Q", pin.manifest.size))
            while chunk := pin.archive.read(65536):
                write(chunk)
        finally:
            os.close(write_fd)

    sender = asyncio.create_task(asyncio.to_thread(send))
    try:
        with store.exclusive():
            value, created = store.admit(run, fixture_id, pin.manifest)
            assert created
            now = time.monotonic()
            execution = drill_execution.DrillExecution(store, expected, now + 840, now + 900)
            # Only the unmerged source's external shipping authorization is
            # substituted. Actual PG, Docker, reader and repository stay real.
            with (
                patch.object(drill_execution, "check_source", autospec=True),
                inspection_diagnostics(),
            ):
                value = await execution.drive(
                    value, FdReader(read_fd, transfer_deadline, cancelled)
                )
            assert value.state == "VERIFIED" and value.cleanup_confirmed
            receipt = store.receipt(run)
            assert receipt.verified_at is not None and store.latest().run == run
            # Repeated identity is status-only: no new allocation or restore.
            repeated, created = store.admit(run, fixture_id, pin.manifest)
            assert not created and repeated == value
            assert store.status(run)["state"] == "VERIFIED"
        await owned_task(sender)
        # A NEW connection/snapshot after target cleanup verifies the entire
        # quiescent SOURCE remains identical, not merely a row-count sample.
        async with engine.connect() as connection, connection.begin():
            repo = RestoreInspectionRepository(connection, expected)
            await repo.configure()
            await repo.verify_catalog()
            await repo.invariants()
            assert await repo.oracle(pin.key(), OracleBudget()) == live_before
        await owned_thread(pin.verify)
        print(
            "Restore: actual restore/new-connection full HMAC + exact cleanup VERIFIED", flush=True
        )
    finally:
        cancelled.set()
        os.close(read_fd)
        await owned_task(sender)
