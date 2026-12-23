"""Resource admissions must count and insert in one transaction."""

import asyncio
from types import SimpleNamespace
import uuid

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine

from langbot.pkg.entity.persistence.base import Base
from langbot.pkg.entity.persistence.workspace import Workspace
from langbot.pkg.entity.persistence.pipeline import LegacyPipeline
from langbot.pkg.entity.persistence.bot import Bot
from langbot.pkg.entity.persistence.mcp import MCPServer
from langbot.pkg.entity.persistence.plugin import PluginSetting
from langbot.pkg.entity.persistence.rag import KnowledgeBase
from langbot.pkg.entity.persistence.workflow import Workflow
from langbot.pkg.entity.persistence.resource_admission import WorkspaceResourceAdmission
from langbot.pkg.persistence.mgr import PersistenceManager, PersistenceMode
from langbot.pkg.persistence.repositories.resource_admission import (
    ResourceQuota,
    ResourceQuotaExceeded,
    admit_resource,
    count_resources,
)
from langbot.pkg.persistence.write_admission import enable_sqlite_write_queue

A = 'workspace-a'
B = 'workspace-b'


async def create_processor(manager, workspace, kind, quota, entered=None, release=None):
    model = LegacyPipeline if kind == 'pipeline' else Workflow
    values = dict(uuid=str(uuid.uuid4()), workspace_uuid=workspace, name='test')
    if kind == 'pipeline':
        values.update(description='', for_version='test', stages=[], config={})
    else:
        values.update(graph={})
    async with admit_resource(manager, workspace, quota):
        await manager.execute_async(sa.insert(model).values(**values))
        if entered:
            entered.set()
            await release.wait()
    return values['uuid']


async def seed_resource(manager, workspace, kind, count):
    model = {'bots': Bot, 'knowledge_bases': KnowledgeBase, 'extensions': PluginSetting}[kind]
    async with manager.tenant_uow(workspace) as uow:
        for _ in range(count):
            values = dict(uuid=str(uuid.uuid4()), workspace_uuid=workspace, name='test')
            if kind == 'bots':
                values.update(description='', adapter='aiocqhttp', adapter_config={})
            elif kind == 'extensions':
                values = dict(workspace_uuid=workspace, plugin_author='author', plugin_name=str(uuid.uuid4()))

            await uow.execute(sa.insert(model).values(**values))


@pytest.fixture
async def manager(tmp_path):
    engine = create_async_engine(f'sqlite+aiosqlite:///{tmp_path / "admission.db"}', connect_args={'timeout': 10})

    @sa.event.listens_for(engine.sync_engine, 'connect')
    def fk(conn, _):
        conn.execute('PRAGMA foreign_keys=ON')

    enable_sqlite_write_queue(engine)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(
                lambda sync: Base.metadata.create_all(
                    sync,
                    tables=[
                        Base.metadata.tables['users'],
                        Workspace.__table__,
                        LegacyPipeline.__table__,
                        Workflow.__table__,
                        Bot.__table__,
                        MCPServer.__table__,
                        PluginSetting.__table__,
                        KnowledgeBase.__table__,
                        WorkspaceResourceAdmission.__table__,
                    ],
                )
            )
            await conn.execute(
                sa.insert(Workspace),
                [
                    dict(uuid=A, instance_uuid='i', name='A', slug='a', source='cloud_projection'),
                    dict(uuid=B, instance_uuid='i', name='B', slug='b', source='cloud_projection'),
                ],
            )
        pm = PersistenceManager(object(), mode=PersistenceMode.CLOUD_RUNTIME)
        pm.db = SimpleNamespace(get_engine=lambda: engine)
        yield pm
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_sqlite_shared_processor_limit_atomic_rollback_and_deletion(manager):
    quota = ResourceQuota('processors', 1)
    entered, release = asyncio.Event(), asyncio.Event()
    first = asyncio.create_task(create_processor(manager, A, 'pipeline', quota, entered, release))
    await asyncio.wait_for(entered.wait(), 2)
    second = asyncio.create_task(create_processor(manager, A, 'workflow', quota))
    try:
        await asyncio.sleep(0.05)
        assert not second.done()
        release.set()
        winner = await asyncio.wait_for(first, 2)
        with pytest.raises(ResourceQuotaExceeded):
            await asyncio.wait_for(second, 2)
        await create_processor(manager, B, 'workflow', quota)
        async with manager.tenant_uow(A) as uow:
            assert await count_resources(uow, A, 'processors') == 1
            await uow.execute(
                sa.delete(LegacyPipeline).where(LegacyPipeline.workspace_uuid == A, LegacyPipeline.uuid == winner)
            )
        # Failed insert/rollback cannot consume a permanent counter.
        with pytest.raises(RuntimeError):
            async with admit_resource(manager, A, quota):
                await manager.execute_async(
                    sa.insert(Workflow).values(uuid='rollback', workspace_uuid=A, name='x', graph={})
                )
                raise RuntimeError('abort')
        await create_processor(manager, A, 'workflow', quota)
        async with manager.tenant_uow(A) as uow:
            assert await count_resources(uow, A, 'processors') == 1
        async with manager.tenant_uow(B) as uow:
            assert await count_resources(uow, B, 'processors') == 1
    finally:
        release.set()
        await asyncio.gather(first, second, return_exceptions=True)


@pytest.mark.asyncio
async def test_actual_plugin_install_and_mcp_share_finite_extension_quota(manager):
    from unittest.mock import AsyncMock, Mock
    from langbot.pkg.api.http.context import ExecutionContext
    from langbot.pkg.api.http.service.mcp import MCPService
    from langbot.pkg.plugin.connector import PluginRuntimeConnector
    from langbot_plugin.runtime.plugin.mgr import PluginInstallSource
    from langbot.pkg.workspace.errors import ExtensionLimitReachedError

    app = SimpleNamespace(
        persistence_mgr=manager,
        instance_config=SimpleNamespace(
            data={'system': {'limitation': {'max_extensions': 1}}, 'plugin': {'enable': True}}
        ),
        workspace_service=SimpleNamespace(
            get_execution_binding=AsyncMock(return_value=SimpleNamespace(instance_uuid='i'))
        ),
        tool_mgr=SimpleNamespace(mcp_tool_loader=None),
        logger=Mock(),
    )
    connector = PluginRuntimeConnector(app, AsyncMock())
    mcp = MCPService(app)

    def context(workspace):
        return ExecutionContext('i', workspace, 1)

    async def install(workspace, digest='a' * 64):
        return await connector._persist_installation_package(
            context(workspace),
            plugin_author='author',
            plugin_name='one',
            install_source=PluginInstallSource.LOCAL,
            install_info={},
            artifact_digest=digest,
        )

    async def server(workspace):
        async with manager.tenant_scope(workspace):
            return await mcp.create_mcp_server(context(workspace), {'name': 'one', 'mode': 'remote'})

    binding, _, _ = await install(A)
    with pytest.raises(ExtensionLimitReachedError):
        await server(A)
    upgraded, _, _ = await install(A, 'b' * 64)
    assert upgraded.installation_uuid == binding.installation_uuid
    assert upgraded.runtime_revision == binding.runtime_revision + 1
    results = await asyncio.gather(install(B), server(B), return_exceptions=True)
    assert sum(isinstance(item, (ResourceQuotaExceeded, ExtensionLimitReachedError)) for item in results) == 1
    assert sum(not isinstance(item, BaseException) for item in results) == 1
    for workspace in (A, B):
        async with manager.tenant_uow(workspace) as uow:
            assert await count_resources(uow, workspace, 'extensions') == 1


@pytest.mark.asyncio
async def test_legacy_debug_plugin_setting_shares_extension_quota(manager):
    from unittest.mock import AsyncMock, Mock
    from langbot_plugin.entities.io.context import ActionContext
    from langbot.pkg.plugin.handler import RuntimeConnectionHandler

    app = SimpleNamespace(
        persistence_mgr=manager,
        instance_config=SimpleNamespace(data={'system': {'limitation': {'max_extensions': 1}}}),
        logger=Mock(),
    )
    handler = RuntimeConnectionHandler(Mock(), AsyncMock(return_value=True), app)
    context_a = ActionContext(instance_uuid='i', workspace_uuid=A, placement_generation=1)
    context_b = ActionContext(instance_uuid='i', workspace_uuid=B, placement_generation=1)
    await seed_resource(manager, A, 'extensions', 1)
    with pytest.raises(ResourceQuotaExceeded):
        await handler._create_legacy_setting(context_a, plugin_author='legacy', plugin_name='debug')
    await handler._create_legacy_setting(context_b, plugin_author='legacy', plugin_name='debug')
    # Same logical plugin is idempotent at the limit; a second identity is denied.
    await handler._create_legacy_setting(context_b, plugin_author='legacy', plugin_name='debug')
    with pytest.raises(ResourceQuotaExceeded):
        await handler._create_legacy_setting(context_b, plugin_author='legacy', plugin_name='second')
    for scope in (A, B):
        async with manager.tenant_uow(scope) as uow:
            assert await count_resources(uow, scope, 'extensions') == 1
