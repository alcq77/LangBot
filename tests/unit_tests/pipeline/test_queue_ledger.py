import asyncio
from types import SimpleNamespace

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine

from langbot.pkg.entity.persistence.pipeline_delivery import PipelineDelivery
from langbot.pkg.entity.persistence.pipeline_route import PipelineRouteReceipt
from langbot.pkg.entity.persistence.runner_state import RunnerState
from langbot.pkg.persistence.mgr import PersistenceManager, PersistenceMode
from langbot.pkg.pipeline.queue.envelope import QueueEnvelope
from langbot.pkg.pipeline.queue.ledger import DeliveryConflict, DeliveryLedger, DeliveryOwnershipLost, DeliveryStatus
from tests.unit_tests.pipeline.test_queue_envelope import make_query


@pytest.fixture
async def ledger(tmp_path):
    engine = create_async_engine(f'sqlite+aiosqlite:///{tmp_path / "receipt.db"}')
    async with engine.begin() as connection:
        await connection.run_sync(PipelineDelivery.__table__.create)
        await connection.run_sync(PipelineRouteReceipt.__table__.create)
        await connection.run_sync(RunnerState.__table__.create)
    manager = PersistenceManager(object(), mode=PersistenceMode.CLOUD_RUNTIME)
    manager.db = SimpleNamespace(get_engine=lambda: engine)
    try:
        yield DeliveryLedger(manager)
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_success_receipt_dedupes_and_rejects_mismatched_payload(ledger):
    envelope = QueueEnvelope.from_query(await make_query())
    claim = await ledger.claim(envelope)
    assert claim.acquired
    await ledger.finish(envelope, claim.owner, DeliveryStatus.SUCCEEDED)
    duplicate = await ledger.claim(envelope)
    assert not duplicate.acquired
    assert duplicate.status is DeliveryStatus.SUCCEEDED
    with pytest.raises(DeliveryConflict):
        await ledger.claim(envelope.model_copy(update={'variables': {'different': True}}))


@pytest.mark.asyncio
async def test_simultaneous_claim_fences_unknown_and_does_not_execute_twice(ledger):
    envelope = QueueEnvelope.from_query(await make_query())
    results = await asyncio.gather(ledger.claim(envelope), ledger.claim(envelope))
    acquired = [claim for claim in results if claim.acquired]
    assert len(acquired) == 1
    assert DeliveryStatus.UNKNOWN in [claim.status for claim in results]
    with pytest.raises(DeliveryOwnershipLost):
        await ledger.finish(envelope, acquired[0].owner, DeliveryStatus.SUCCEEDED)
    assert (await ledger.claim(envelope)).status is DeliveryStatus.UNKNOWN


@pytest.mark.asyncio
async def test_workspace_and_generation_are_independent_receipt_keys(ledger):
    a = QueueEnvelope.from_query(await make_query())
    b = a.model_copy(update={'scope': a.scope.model_copy(update={'workspace_uuid': 'workspace-b'})})
    c = a.model_copy(update={'scope': a.scope.model_copy(update={'placement_generation': 2})})
    assert (await ledger.claim(a)).acquired
    assert (await ledger.claim(b)).acquired
    assert (await ledger.claim(c)).acquired
    async with ledger.persistence.tenant_uow('workspace-a') as uow:
        table = PipelineDelivery.__table__
        rows = (
            (await uow.execute(sa.select(table.c.placement_generation).where(table.c.workspace_uuid == 'workspace-a')))
            .scalars()
            .all()
        )
        assert sorted(rows) == [1, 2]
