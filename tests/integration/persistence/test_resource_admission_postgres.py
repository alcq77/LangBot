"""Real PostgreSQL tenant quota transaction and RLS acceptance."""

import asyncio

import pytest
import sqlalchemy as sa

from langbot.pkg.entity.persistence.pipeline import LegacyPipeline
from langbot.pkg.entity.persistence.resource_admission import WorkspaceResourceAdmission
from langbot.pkg.persistence.repositories.resource_admission import (
    ResourceQuota,
    ResourceQuotaExceeded,
    admit_resource,
    count_resources,
)
from tests.integration.persistence.test_postgres_multi_instance_isolation import (
    WORKSPACE_A,
    WORKSPACE_B,
    manager_pair,  # noqa: F401
)
from tests.unit_tests.persistence.test_resource_admission import create_processor

pytestmark = [pytest.mark.postgres, pytest.mark.integration, pytest.mark.slow, pytest.mark.asyncio]


async def test_quota_atomic_across_runtime_instances_and_tenants(manager_pair):  # noqa: F811
    first_manager, second_manager, _ = manager_pair
    quota = ResourceQuota('processors', 1)
    entered, release = asyncio.Event(), asyncio.Event()
    first = asyncio.create_task(create_processor(first_manager, WORKSPACE_A, 'pipeline', quota, entered, release))
    await asyncio.wait_for(entered.wait(), 5)
    competitor = asyncio.create_task(create_processor(second_manager, WORKSPACE_A, 'workflow', quota))
    try:
        await asyncio.sleep(0.1)
        assert not competitor.done()
        # Unlike SQLite's single writer, a different tenant can commit while A
        # holds its row lock, even though it uses the same quota bucket.
        await asyncio.wait_for(create_processor(second_manager, WORKSPACE_B, 'workflow', quota), 5)
        release.set()
        winner = await asyncio.wait_for(first, 5)
        with pytest.raises(ResourceQuotaExceeded):
            await asyncio.wait_for(competitor, 5)

        async with first_manager.tenant_uow(WORKSPACE_A) as uow:
            assert await count_resources(uow, WORKSPACE_A, 'processors') == 1
            await uow.execute(
                sa.delete(LegacyPipeline).where(
                    LegacyPipeline.workspace_uuid == WORKSPACE_A,
                    LegacyPipeline.uuid == winner,
                )
            )
        # Roll back after a real INSERT; quota remains based on committed rows.
        with pytest.raises(RuntimeError, match='abort'):
            async with admit_resource(first_manager, WORKSPACE_A, quota):
                await first_manager.execute_async(
                    sa.insert(LegacyPipeline).values(
                        uuid='rollback',
                        workspace_uuid=WORKSPACE_A,
                        name='rollback',
                        description='',
                        for_version='test',
                        stages=[],
                        config={},
                    )
                )
                raise RuntimeError('abort')
        await create_processor(second_manager, WORKSPACE_A, 'workflow', quota)
        for workspace in (WORKSPACE_A, WORKSPACE_B):
            async with first_manager.tenant_uow(workspace) as uow:
                assert await count_resources(uow, workspace, 'processors') == 1

        # Use the actual non-superuser runtime connection. Explicit predicates
        # are intentionally omitted here to test the database RLS itself.
        table = WorkspaceResourceAdmission.__table__
        async with first_manager.get_db_engine().begin() as conn:
            role = (
                await conn.execute(sa.text('SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname=current_user'))
            ).one()
            assert tuple(role) == (False, False)
            flags = (
                await conn.execute(
                    sa.text(
                        "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname='workspace_resource_admissions'"
                    )
                )
            ).one()
            assert tuple(flags) == (True, True)
            await conn.execute(sa.text("SELECT set_config('langbot.workspace_uuid', :ws, true)"), {'ws': WORKSPACE_A})
            assert (await conn.execute(sa.select(table.c.workspace_uuid))).scalars().all() == [WORKSPACE_A]
            assert (await conn.execute(sa.select(table).where(table.c.workspace_uuid == WORKSPACE_B))).all() == []
        async with first_manager.get_db_engine().begin() as conn:
            await conn.execute(sa.text("SELECT set_config('langbot.workspace_uuid', :ws, true)"), {'ws': WORKSPACE_A})
            with pytest.raises(sa.exc.DBAPIError) as error:
                await conn.execute(sa.insert(table).values(workspace_uuid=WORKSPACE_B, bucket='bots'))
            assert getattr(error.value.orig, 'sqlstate', None) == '42501'
        async with first_manager.get_db_engine().connect() as conn:
            assert (await conn.execute(sa.select(table))).all() == []
    finally:
        release.set()
        await asyncio.gather(first, competitor, return_exceptions=True)


async def test_pg_backup_restore_keeps_quota_rls_and_legacy_scoped_history(manager_pair, tmp_path):  # noqa: F811
    """Restore a full disposable release snapshot using actual PG client tools."""
    import os
    import uuid
    from types import SimpleNamespace

    from sqlalchemy.ext.asyncio import create_async_engine
    from langbot.pkg.agent.runner.event_log_store import EventLogStore
    from langbot.pkg.agent.runner.run_ledger_store import RunLedgerStore
    from langbot.pkg.persistence.mgr import PersistenceManager, PersistenceMode

    dump_bin = os.getenv('LANGBOT_TEST_PG_DUMP')
    restore_bin = os.getenv('LANGBOT_TEST_PG_RESTORE')
    if not dump_bin or not restore_bin:
        pytest.skip('Actual PostgreSQL dump/restore binaries not configured')
    first, _, _ = manager_pair
    runtime_url = first.get_db_engine().url
    admin_url = sa.engine.make_url(os.environ['TEST_POSTGRES_URL'])
    if (
        admin_url.host not in ('127.0.0.1', 'localhost', '::1')
        or runtime_url.host != admin_url.host
        or runtime_url.port != admin_url.port
        or not runtime_url.database.startswith('lb_multi_instance_')
    ):
        raise ValueError('Refusing non-disposable backup source')
    name = f'lb_quota_restore_{uuid.uuid4().hex[:12]}'
    admin = create_async_engine(admin_url, isolation_level='AUTOCOMMIT')
    restore_engine = None
    backup_path = tmp_path / 'synthetic-release.dump'
    quota = ResourceQuota('processors', 1)

    async def client(binary, *args, database):
        env = dict(os.environ)
        if admin_url.password:
            env['PGPASSWORD'] = admin_url.password
        proc = await asyncio.create_subprocess_exec(
            binary,
            '--host',
            admin_url.host,
            '--port',
            str(admin_url.port or 5432),
            '--username',
            admin_url.username,
            '--dbname',
            database,
            *map(str, args),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), 60)
        assert proc.returncode == 0, (stdout + stderr).decode(errors='replace')

    try:
        row_a = await create_processor(first, WORKSPACE_A, 'pipeline', quota)
        await create_processor(first, WORKSPACE_B, 'workflow', quota)
        source_runs = RunLedgerStore(first.get_db_engine())
        source_events = EventLogStore(first.get_db_engine())
        for workspace, label in [(WORKSPACE_A, 'a'), (WORKSPACE_B, 'b')]:
            await source_runs.create_run(
                run_id=f'run-{label}',
                event_id=f'event-{label}',
                binding_id='binding',
                runner_id='runner',
                workspace_id=workspace,
                status='queued',
            )
            await source_runs.append_event(
                run_id=f'run-{label}', sequence=1, event_type='run.progress', data={'label': label}
            )
            await source_events.append_event(
                event_id=f'event-{label}',
                event_type='message.received',
                source='platform',
                workspace_id=workspace,
                run_id=f'run-{label}',
                input_summary=f'synthetic-{label}',
            )
        await client(dump_bin, '--format=custom', '--file', backup_path, database=runtime_url.database)
        assert backup_path.stat().st_size > 0
        # Simulated data-loss mutation affects only fixture data.
        async with first.tenant_uow(WORKSPACE_A) as uow:
            await uow.execute(
                sa.delete(LegacyPipeline).where(
                    LegacyPipeline.workspace_uuid == WORKSPACE_A, LegacyPipeline.uuid == row_a
                )
            )
            assert await count_resources(uow, WORKSPACE_A, 'processors') == 0
        async with admin.connect() as conn:
            await conn.execute(sa.text(f'CREATE DATABASE "{name}"'))
        await client(restore_bin, '--exit-on-error', backup_path, database=name)
        restore_engine = create_async_engine(runtime_url.set(database=name))
        restored = PersistenceManager(object(), mode=PersistenceMode.CLOUD_RUNTIME)
        restored.db = SimpleNamespace(get_engine=lambda: restore_engine)
        for workspace in (WORKSPACE_A, WORKSPACE_B):
            async with restored.tenant_uow(workspace) as uow:
                assert await count_resources(uow, workspace, 'processors') == 1
            with pytest.raises(ResourceQuotaExceeded):
                await create_processor(restored, workspace, 'workflow', quota)
        async with restore_engine.connect() as conn:
            assert (await conn.execute(sa.select(WorkspaceResourceAdmission.__table__))).all() == []
        async with restore_engine.begin() as conn:
            await conn.execute(sa.text("SELECT set_config('langbot.workspace_uuid', :ws, true)"), {'ws': WORKSPACE_A})
            assert (await conn.execute(sa.select(WorkspaceResourceAdmission.workspace_uuid))).scalars().all() == [
                WORKSPACE_A
            ]
            with pytest.raises(sa.exc.DBAPIError) as error:
                await conn.execute(
                    sa.insert(WorkspaceResourceAdmission).values(workspace_uuid=WORKSPACE_B, bucket='bots')
                )
            assert getattr(error.value.orig, 'sqlstate', None) == '42501'

        restored_runs = RunLedgerStore(restore_engine)
        restored_events = EventLogStore(restore_engine)
        assert await restored_runs.get_run('run-a', workspace_uuid=WORKSPACE_A)
        assert await restored_runs.get_run('run-a', workspace_uuid=WORKSPACE_B) is None
        assert len((await restored_runs.page_run_events(run_id='run-a', workspace_uuid=WORKSPACE_A))[0]) == 1
        assert (await restored_runs.page_run_events(run_id='run-a', workspace_uuid=WORKSPACE_B))[0] == []
        assert (await restored_events.get_event('event-a', workspace_id=WORKSPACE_A))['input_summary'] == 'synthetic-a'
        assert await restored_events.get_event('event-a', workspace_id=WORKSPACE_B) is None
    finally:
        if restore_engine is not None:
            await restore_engine.dispose()
        async with admin.connect() as conn:
            await conn.execute(sa.text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        await admin.dispose()


async def test_real_pg_extension_install_restore_mcp_compete(manager_pair):  # noqa: F811
    """Two runtime managers contend for the same tenant quota, not other tenants."""
    import datetime
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, Mock
    from langbot.pkg.api.http.context import ExecutionContext
    from langbot.pkg.api.http.service.mcp import MCPService
    from langbot.pkg.entity.persistence.plugin import PluginSetting
    from langbot.pkg.entity.persistence.mcp import MCPServer
    from langbot.pkg.plugin import tombstone
    from langbot.pkg.plugin.connector import PluginRuntimeConnector
    from langbot.pkg.workspace.errors import ExtensionLimitReachedError
    from langbot_plugin.runtime.plugin.mgr import PluginInstallSource

    first, second, _ = manager_pair

    def context(workspace):
        return ExecutionContext('i', workspace, 1)

    def app(manager):
        return SimpleNamespace(
            persistence_mgr=manager,
            deployment=SimpleNamespace(mode='cloud'),
            entitlement_resolver=SimpleNamespace(resolve=AsyncMock(return_value=SimpleNamespace(
                limits={'plugins.max': 1}, limit=lambda key: 1 if key == 'plugins.max' else 100,
            ))),
            instance_config=SimpleNamespace(
                data={'system': {'limitation': {'max_extensions': 1}}, 'plugin': {'enable': True}}
            ),
            workspace_service=SimpleNamespace(
                get_execution_binding=AsyncMock(return_value=SimpleNamespace(instance_uuid='i'))
            ),
            plugin_connector=SimpleNamespace(
                _synchronize_workspace=AsyncMock(),
                _wait_for_installed_plugin_ready=AsyncMock(),
            ),
            tool_mgr=SimpleNamespace(mcp_tool_loader=None),
            logger=Mock(),
        )

    one, two = app(first), app(second)
    connector = PluginRuntimeConnector(one, AsyncMock())
    mcp = MCPService(two)

    async def install(workspace, digest='a' * 64):
        return await connector._persist_installation_package(
            context(workspace), plugin_author='author', plugin_name='new',
            install_source=PluginInstallSource.LOCAL, install_info={}, artifact_digest=digest,
        )

    async def server(workspace):
        async with second.tenant_scope(workspace):
            return await mcp.create_mcp_server(context(workspace), {'name': 'one', 'mode': 'remote'})

    # Restore is a real database mutation; its external Runtime calls are isolated.
    async with first.tenant_uow(WORKSPACE_A) as uow:
        await uow.execute(sa.insert(PluginSetting).values(
            workspace_uuid=WORKSPACE_A, plugin_author='author', plugin_name='old',
            enabled=False, tombstoned_at=datetime.datetime.now(datetime.UTC).replace(tzinfo=None),
            tombstone_reason='workspace_idle', tombstone_idle_days=3,
        ))
    results = await asyncio.gather(
        install(WORKSPACE_A),
        server(WORKSPACE_A),
        tombstone.restore(one, context(WORKSPACE_A), ('author', 'old')),
        install(WORKSPACE_B),
        return_exceptions=True,
    )
    assert sum(isinstance(item, (ResourceQuotaExceeded, ExtensionLimitReachedError)) for item in results[:3]) == 2, [repr(value) for value in results]
    assert sum(not isinstance(item, BaseException) for item in results[:3]) == 1, results
    assert not isinstance(results[3], BaseException), results
    upgraded, _, _ = await install(WORKSPACE_B, 'b' * 64)
    assert upgraded.runtime_revision == 2
    for workspace in (WORKSPACE_A, WORKSPACE_B):
        async with first.tenant_uow(workspace) as uow:
            assert await count_resources(uow, workspace, 'extensions') == 1
    async with second.tenant_uow(WORKSPACE_A) as uow:
        # RLS denies guessed other-tenant rows even without a workspace predicate.
        assert (await uow.execute(sa.delete(PluginSetting).where(
            PluginSetting.workspace_uuid == WORKSPACE_B
        ))).rowcount == 0
        await uow.execute(sa.delete(MCPServer).where(MCPServer.workspace_uuid == WORKSPACE_A))
        await uow.execute(sa.delete(PluginSetting).where(PluginSetting.workspace_uuid == WORKSPACE_A))
        assert await count_resources(uow, WORKSPACE_A, 'extensions') == 0
    # Deletion releases capacity but cannot release tenant B's capacity.
    await server(WORKSPACE_A)
    with pytest.raises(ExtensionLimitReachedError):
        await server(WORKSPACE_B)
