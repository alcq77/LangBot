import asyncio
from unittest.mock import AsyncMock

import pytest

from langbot.pkg.pipeline.queue.envelope import QueueEnvelope
from langbot.pkg.pipeline.queue.kafka import QueueUnavailable
from langbot.pkg.pipeline.queue.ledger import DeliveryStatus
from langbot.pkg.pipeline.queue.owner import KafkaQueueOwner
from langbot.pkg.pipeline.queue.route_ledger import RouteLedger, RouteStatus, RouteOwnershipLost, RouteConflict
from langbot.pkg.pipeline.queue.route_processor import DurableAdmissionRouter
from tests.unit_tests.pipeline.test_queue_envelope import make_query
from tests.unit_tests.pipeline.test_queue_ledger import ledger  # noqa: F401


@pytest.mark.asyncio
async def test_route_receipts_fence_unknown_and_conflicting_payload(ledger):  # noqa: F811
    routes = RouteLedger(ledger.persistence)
    envelope = QueueEnvelope.from_query(await make_query())
    claims = await asyncio.gather(routes.claim(envelope), routes.claim(envelope))
    winner = [claim for claim in claims if claim.acquired]
    assert len(winner) == 1
    assert (await routes.claim(envelope)).status is RouteStatus.UNKNOWN
    with pytest.raises(RouteOwnershipLost):
        await routes.finish(envelope, winner[0].owner, RouteStatus.FORWARD)
    with pytest.raises(RouteConflict):
        await routes.claim(envelope.model_copy(update={'variables': {'different': True}}))


@pytest.mark.asyncio
async def test_forward_receipt_precedes_publish_and_retry_does_not_steer_twice(ledger):  # noqa: F811
    routes = RouteLedger(ledger.persistence)
    envelope = QueueEnvelope.from_query(await make_query())
    steer = AsyncMock(return_value=False)
    complete = AsyncMock()

    async def publish_then_fail(value):
        assert value.digest == envelope.digest
        assert (await routes.claim(value)).status is RouteStatus.FORWARD
        raise QueueUnavailable('ambiguous broker acknowledgement')

    router = DurableAdmissionRouter(routes, AsyncMock(return_value=object()), steer, publish_then_fail, complete)
    with pytest.raises(QueueUnavailable):
        await router(envelope)
    router.forward = AsyncMock()
    assert await router(envelope) is None
    steer.assert_awaited_once()
    router.forward.assert_awaited_once_with(envelope)
    complete.assert_not_awaited()


@pytest.mark.asyncio
async def test_steered_and_unknown_receipts_do_not_reexecute(ledger):  # noqa: F811
    routes = RouteLedger(ledger.persistence)
    rebuild = AsyncMock(return_value=object())
    steer = AsyncMock(return_value=True)
    forward, complete = AsyncMock(), AsyncMock()
    router = DurableAdmissionRouter(routes, rebuild, steer, forward, complete)
    envelope = QueueEnvelope.from_query(await make_query())
    await router(envelope)
    await router(envelope)
    steer.assert_awaited_once()
    forward.assert_not_awaited()
    assert complete.call_args.args[1] is DeliveryStatus.SUCCEEDED
    unknown = QueueEnvelope.from_query(await make_query())
    steer.side_effect = RuntimeError('ambiguous effect')
    assert await router(unknown) == 'routing_exception'
    assert (await routes.claim(unknown)).status is RouteStatus.UNKNOWN
    assert await router(unknown) == 'interrupted_route'
    assert steer.await_count == 2


@pytest.mark.asyncio
async def test_sqlite_owner_lock_rejects_second_process_and_releases(ledger):  # noqa: F811
    first = KafkaQueueOwner(ledger.persistence, 'instance-topic')
    second = KafkaQueueOwner(ledger.persistence, 'instance-topic')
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
    finally:
        await second.close()
