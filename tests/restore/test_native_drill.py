"""Own bounded Linux resources only. No existing profile/store/SSH endpoint."""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.ext.asyncio import create_async_engine

from scripts.release_lib.contracts import canonical, require
from scripts.release_lib.drill_fixture import SourceFixture, case_job, role_run
from scripts.release_lib.drill_image import PG_REFERENCE
from scripts.release_lib.drill_postgres import SOCKET, OwnedPostgres
from scripts.release_lib.drill_redis_fixture import RedisFixture
from scripts.release_lib.state import secure_dir
from src.config.limits import Limits
from src.config.settings import Settings
from src.db.repositories.restore_inspection import RestoreInspectionRepository
from src.db.repositories.restore_target_inspection import TargetInspectionRepository
from src.services.restore_io import owned_thread
from src.services.restore_process import ChildFailedError
from src.services.restore_schema import SchemaReference, catalog_digest, migration_fingerprint
from src.tasks.backup_postgres import backup_postgres
from src.utils.restore_sql import CATALOG_OBJECT_QUERY, CATALOG_QUERY, HEAD
from tests.integration.test_restore_arq import (
    test_real_ordinary_marker_has_970s_even_default_off_and_normal_finish_removes_it as marker_control,
)
from tests.restore.native_backup import source_tools as source_tool_processes
from tests.restore.native_roundtrip import (
    catalog_diagnostics,
    catalog_object_diagnostics,
    roundtrip,
)

pytestmark = pytest.mark.skipif(
    os.getenv("WW_RESTORE_NATIVE") != "1", reason="Dedicated owned Restore drill contract CI"
)


@pytest.mark.parametrize("case", ["empty", "populated"])
async def test_real_native_pg_capability_and_independent_schema_capture(case) -> None:
    root = Path(os.environ["WW_RESTORE_TEST_ROOT"]) / case
    secure_dir(root)
    job = case_job(os.environ["WW_RESTORE_JOB_UUID"], case)
    source = SourceFixture(root / "source", role_run(job, "source"), time.monotonic() + 840)
    target = OwnedPostgres(root / "target", role_run(job, "target"), time.monotonic() + 840)
    redis = RedisFixture(source)
    engine = None
    try:
        print("Restore G2: exact admitted image pull", flush=True)
        await source.command(
            ["pull", "--platform=linux/amd64", PG_REFERENCE], "image_pull", 120, cap=262144
        )
        await source.create()
        source_tools = await source.boot()
        assert source.port is not None
        target.archive.write_bytes(b"capability fixture only: never passed to pg_restore")
        target.archive.chmod(0o444)
        await target.create()
        target_tools = await target.boot()
        # These are actual before-restore connections; no source app/queue jobs.
        provisional = SchemaReference(
            1,
            HEAD,
            migration_fingerprint(),
            "sha256:" + "0" * 64,
            "0" * 40,
            "approved synthetic PG16.16: alembic upgrade head",
        )
        target_repo = TargetInspectionRepository(target, provisional)
        target_identity = await target_repo.physical_identity()
        source_repo = TargetInspectionRepository(source, provisional)
        source_identity = await source_repo.physical_identity()
        assert target_identity.cluster != source_identity.cluster
        # A corrupt fixture is rejected by the actual tool in this already
        # admitted capability cluster. No extra container/helper or SOURCE
        # connection, no migration/repair and no expected failure as success.
        empty_catalog = await target_repo._json(CATALOG_QUERY)
        with pytest.raises(ChildFailedError):
            await target.exec(
                [
                    "pg_restore",
                    "--single-transaction",
                    "--exit-on-error",
                    "--no-owner",
                    "--no-acl",
                    "--host=" + SOCKET,
                    "--username=" + target.user,
                    "--dbname=" + target.database,
                    "/input.dump",
                ],
                "corrupt_restore_control",
                30,
            )
        assert await target_repo.physical_identity() == target_identity
        assert await target_repo._json(CATALOG_QUERY) == empty_catalog
        print("Restore G2: actual corrupt archive rejected; target schema unchanged", flush=True)
        print("Restore G2: actual non-root/C/none/ports/caps/tools admitted", flush=True)
        assert set(target_tools) == set(source_tools)
        settings = Settings(
            _env_file=None,
            bot_token="synthetic",
            webhook_base_url="https://own.invalid",
            webhook_secret="synthetic",
            postgres_host="127.0.0.1",
            postgres_port=source.port,
            postgres_user=source.user,
            postgres_password=source.password,
            postgres_db=source.database,
        )
        # Actual accepted migrations in our newly created synthetic SOURCE, not
        # a copied production dump or schema learned from arbitrary input.
        migration_config = Config("alembic.ini")
        migration_config.set_main_option("path_separator", "os")
        with patch("src.config.settings.get_settings", autospec=True, return_value=settings):
            await owned_thread(command.upgrade, migration_config, "head")
        engine = create_async_engine(settings.postgres_dsn, pool_size=1, max_overflow=0)
        async with engine.connect() as connection, connection.begin():
            repo = RestoreInspectionRepository(connection, provisional)
            await repo.configure()
            identity = await repo.identity()
            catalog = (await connection.exec_driver_sql(CATALOG_QUERY)).scalar_one()
            catalog_diagnostics("SOURCE", catalog)
            schema = catalog_digest(catalog)
            catalog_object_diagnostics(
                "SOURCE", (await connection.exec_driver_sql(CATALOG_OBJECT_QUERY)).scalar_one()
            )
            await repo.invariants()
        source_sha = (
            await owned_thread(
                subprocess.run,
                ["git", "rev-parse", "HEAD"],
                check=True,
                capture_output=True,
                text=True,
                timeout=5,
            )
        ).stdout.strip()
        captured = SchemaReference(
            1,
            HEAD,
            migration_fingerprint(),
            schema,
            source_sha,
            "approved synthetic PG16.16: alembic upgrade head",
        )
        captured.validate()
        print("RESTORE_SCHEMA_CAPTURE=" + canonical(captured.data()).decode(), flush=True)
        await redis.create()
        await redis.boot()
        assert redis.port is not None
        await marker_control("redis://127.0.0.1:" + str(redis.port) + "/0")
        await redis.inspect()
        print("Restore G3: actual owned Redis marker970 + normal finish admitted", flush=True)
        # Capture provenance remains independently visible if a later existing
        # operational-profile compatibility gate fails. Neither gate is skipped.
        async with engine.connect() as connection, connection.begin():
            repo = RestoreInspectionRepository(connection, captured)
            await repo.configure()
            await repo.operational_digest()
        assert identity.cluster == source_identity.cluster
        reference = Path("src/db/repositories/restore_schema_profile.json")
        require(reference.is_file(), "schema_reference_missing_after_real_capture")
        expected = SchemaReference.read(json.loads(reference.read_bytes()))
        assert expected.catalog == captured.catalog and expected.migrations == captured.migrations
        # R127-03: public ordinary entry, REAL same pinned PG binaries and TOC,
        # default-off, with a much smaller unrelated drill diagnostic budget.
        ordinary_settings = settings.model_copy(
            update={
                "backup_dir": str(root / "ordinary-backups"),
                "restore_drill_enabled": False,
            }
        )
        toc_chunks = []
        with source_tool_processes(
            source, require_snapshot=False, toc_chunks=toc_chunks
        ) as ordinary_dumps:
            ordinary = await backup_postgres(
                {
                    "settings": ordinary_settings,
                    "limits": Limits(_env_file=None, restore_drill_max_diagnostic_bytes=128),
                }
            )
        assert ordinary["ok"] and not ordinary["drill_eligible"]
        assert len(ordinary_dumps) == 1
        assert sum(toc_chunks) > 128
        assert Path(ordinary["path"]).is_file()
        print("Restore R127-03: real ordinary backup/TOC succeeds with drill budget128", flush=True)
        # The capability cluster is retired before allocating a distinct actual
        # restore cluster, preserving the approved single TARGET resource cap.
        target.deadline = target.phase_deadline = time.monotonic() + 60
        assert await target.cleanup()
        await roundtrip(
            root,
            source,
            engine,
            settings,
            expected,
            source_sha,
            role_run(job, "target"),
            populated=case == "populated",
        )
    finally:
        if engine is not None:
            await engine.dispose()
        # Controller also reconciles these exact durable IDs after child failure.
        cleanup_errors = []
        for owner in (target, source):
            try:
                if owner.resource is not None or isinstance(owner, SourceFixture) and owner.network:
                    owner.deadline = owner.phase_deadline = time.monotonic() + 60
                    assert await owner.cleanup()
            except BaseException as error:
                cleanup_errors.append(error)
        if cleanup_errors:
            # Try both independently recorded roles before surfacing cleanup
            # failure. The parent still reconciles exact IDs on child failure.
            raise BaseExceptionGroup("Restore capability cleanup unconfirmed", cleanup_errors)
        print("Restore capability cleanup: confirmed", flush=True)
