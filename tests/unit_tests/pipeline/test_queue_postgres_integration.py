"""Real isolated PostgreSQL migration and execution ledger/RLS tests."""

import asyncio
import importlib
import os
from types import SimpleNamespace

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy.ext.asyncio import create_async_engine

from langbot.pkg.entity.persistence.pipeline_delivery import PipelineDelivery
from langbot.pkg.entity.persistence.pipeline_route import PipelineRouteReceipt
from langbot.pkg.pipeline.queue.route_ledger import RouteLedger, RouteStatus
from langbot.pkg.pipeline.queue.owner import KafkaQueueOwner
from langbot.pkg.pipeline.queue.kafka import QueueUnavailable
from langbot.pkg.persistence.mgr import PersistenceManager, PersistenceMode
from langbot.pkg.pipeline.queue.envelope import QueueEnvelope
from langbot.pkg.pipeline.queue.ledger import DeliveryLedger, DeliveryStatus
from tests.unit_tests.pipeline.test_queue_envelope import make_query


@pytest.mark.asyncio
async def test_real_postgres_migration_rls_and_atomic_claim():
    admin_url = os.getenv('LANGBOT_TEST_POSTGRES_ADMIN_URL')
    runtime_url = os.getenv('LANGBOT_TEST_POSTGRES_RUNTIME_URL')
    if not admin_url or not runtime_url:
        pytest.skip('Dedicated PostgreSQL admin/runtime test database not configured')
    from sqlalchemy.engine import make_url

    a_url, r_url = make_url(admin_url), make_url(runtime_url)
    if (
        a_url.host not in ('127.0.0.1', 'localhost', '::1')
        or a_url.host != r_url.host
        or a_url.port != r_url.port
        or a_url.database != r_url.database
        or not a_url.database.startswith('langbot_queue_test_')
        or r_url.username != 'queue_runtime'
    ):
        raise ValueError('Refusing non-disposable PostgreSQL integration database')
    admin = create_async_engine(admin_url)
    runtime = create_async_engine(runtime_url)
    migration = importlib.import_module('langbot.pkg.persistence.alembic.versions.0080_pipeline_deliveries')
    routing_migration = importlib.import_module('langbot.pkg.persistence.alembic.versions.0081_pipeline_route_receipts')

    identity_migration = importlib.import_module(
        'langbot.pkg.persistence.alembic.versions.0083_pipeline_receipt_identity_width'
    )

    def migrate(connection, fn):
        with Operations.context(MigrationContext.configure(connection)):
            fn()

    try:
        async with admin.begin() as conn:
            await conn.run_sync(migrate, migration.upgrade)
            await conn.run_sync(migrate, routing_migration.upgrade)
            await conn.run_sync(migrate, identity_migration.upgrade)
            await conn.execute(
                sa.text('GRANT SELECT, INSERT, UPDATE ON pipeline_deliveries, pipeline_route_receipts TO queue_runtime')
            )
        manager = PersistenceManager(object(), mode=PersistenceMode.CLOUD_RUNTIME)
        manager.db = SimpleNamespace(get_engine=lambda: runtime)
        ledger = DeliveryLedger(manager)
        a = QueueEnvelope.from_query(await make_query('workspace-a'))
        b = QueueEnvelope.from_query(await make_query('workspace-b'))
        claims = await asyncio.gather(ledger.claim(a), ledger.claim(a))
        assert sum(claim.acquired for claim in claims) == 1
        assert (await ledger.claim(a)).status is DeliveryStatus.UNKNOWN
        b_claim = await ledger.claim(b)
        await ledger.finish(b, b_claim.owner, DeliveryStatus.SUCCEEDED)
        assert (await ledger.claim(b)).status is DeliveryStatus.SUCCEEDED
        routes = RouteLedger(manager)
        route_claims = await asyncio.gather(routes.claim(a), routes.claim(a))
        assert sum(claim.acquired for claim in route_claims) == 1
        assert (await routes.claim(a)).status is RouteStatus.UNKNOWN
        route_b = await routes.claim(b)
        await routes.finish(b, route_b.owner, RouteStatus.FORWARD)
        assert (await routes.claim(b)).status is RouteStatus.FORWARD
        route_table = PipelineRouteReceipt.__table__
        async with runtime.begin() as conn:
            await conn.execute(sa.text("SELECT set_config('langbot.workspace_uuid', 'workspace-a', true)"))
            assert (await conn.execute(sa.select(route_table.c.workspace_uuid))).scalars().all() == ['workspace-a']
        first, second = KafkaQueueOwner(manager, 'pg-instance'), KafkaQueueOwner(manager, 'pg-instance')
        await first.start()
        try:
            await first.check()
            with pytest.raises(QueueUnavailable):
                await second.start()
        finally:
            await first.close()
        await second.start()
        try:
            await second.check()
            async with admin.begin() as conn:
                assert (
                    await conn.execute(sa.text('SELECT pg_terminate_backend(:pid)'), {'pid': second.backend_pid})
                ).scalar_one()
            with pytest.raises(QueueUnavailable, match='owner connection lost'):
                await second.check()
        finally:
            await second.close()
        # Session loss must release the advisory lock, and cleanup must not
        # poison the pool or prevent a new actual owner from starting.
        await first.start()
        try:
            await first.check()
        finally:
            await first.close()
        async with runtime.begin() as conn:
            await conn.execute(sa.text("SELECT set_config('langbot.workspace_uuid', 'workspace-a', true)"))
            with pytest.raises(sa.exc.DBAPIError) as error:
                await conn.execute(
                    sa.insert(route_table).values(
                        workspace_uuid='workspace-b',
                        instance_uuid='other',
                        placement_generation=1,
                        query_uuid='cross-tenant',
                        owner='owner',
                        payload_digest='0' * 64,
                        status='routing',
                    )
                )
            assert getattr(error.value.orig, 'sqlstate', None) == '42501'
        table = PipelineDelivery.__table__
        async with runtime.begin() as conn:
            await conn.execute(sa.text("SELECT set_config('langbot.workspace_uuid', 'workspace-a', true)"))
            rows = (await conn.execute(sa.select(table.c.workspace_uuid))).scalars().all()
            assert rows == ['workspace-a']
            assert not (await conn.execute(sa.select(table).where(table.c.workspace_uuid == 'workspace-b'))).all()
        async with runtime.connect() as conn:
            assert not (await conn.execute(sa.select(table))).all()
        async with runtime.begin() as conn:
            await conn.execute(sa.text("SELECT set_config('langbot.workspace_uuid', 'workspace-a', true)"))
            with pytest.raises(sa.exc.DBAPIError) as error:
                await conn.execute(
                    sa.insert(table).values(
                        workspace_uuid='workspace-b',
                        instance_uuid='other',
                        placement_generation=1,
                        query_uuid='cross-tenant',
                        owner='owner',
                        payload_digest='0' * 64,
                        status='running',
                    )
                )
            assert getattr(error.value.orig, 'sqlstate', None) == '42501'
        # Core creates prefixed instance and debug identifiers, not bare UUIDs.
        long_scope = a.scope.model_copy(
            update={
                'instance_uuid': 'instance_12345678-1234-1234-1234-123456789abc',
                'query_uuid': 'debug:11111111-1111-1111-1111-111111111111:22222222-2222-2222-2222-222222222222',
            }
        )
        long_event = {**a.event}
        if long_event.get('instance_uuid') is not None:
            long_event['instance_uuid'] = long_scope.instance_uuid
        long = QueueEnvelope.model_validate({**a.model_dump(), 'event': long_event, 'scope': long_scope.model_dump()})
        long_delivery = await ledger.claim(long)
        assert long_delivery.acquired
        await ledger.finish(long, long_delivery.owner, DeliveryStatus.SUCCEEDED)
        assert (await ledger.claim(long)).status is DeliveryStatus.SUCCEEDED
        long_route = await routes.claim(long)
        assert long_route.acquired
        await routes.finish(long, long_route.owner, RouteStatus.FORWARD)
        assert (await routes.claim(long)).status is RouteStatus.FORWARD
        async with admin.begin() as conn:
            with pytest.raises(RuntimeError, match='extended receipt identifiers'):
                await conn.run_sync(migrate, identity_migration.downgrade)
        async with admin.begin() as conn:
            with pytest.raises(RuntimeError, match='Export and remove'):
                await conn.run_sync(migrate, migration.downgrade)
            with pytest.raises(RuntimeError, match='Export and remove'):
                await conn.run_sync(migrate, routing_migration.downgrade)
    finally:
        await runtime.dispose()
        async with admin.begin() as conn:
            # This test is only for a disposable dedicated database.
            await conn.execute(sa.text('DROP TABLE IF EXISTS pipeline_deliveries'))
            await conn.execute(sa.text('DROP TABLE IF EXISTS pipeline_route_receipts'))
        await admin.dispose()
