"""Real Kafka integration. Set bootstrap only for a disposable test broker."""

import asyncio
import os
import uuid

import pytest
from aiokafka import AIOKafkaConsumer
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from aiokafka.structs import TopicPartition

from langbot.pkg.pipeline.queue.envelope import QueueEnvelope
from langbot.pkg.pipeline.queue.kafka import KafkaPipelineQueue, KafkaQueueConfig
from langbot.pkg.pipeline.queue.ledger import DeliveryStatus
from langbot.pkg.pipeline.queue.processor import DurableQueueProcessor
from tests.unit_tests.pipeline.test_queue_envelope import make_query
from tests.unit_tests.pipeline.test_queue_ledger import ledger  # noqa: F401


@pytest.mark.asyncio
async def test_real_broker_order_terminal_dedup_dlq_and_restart(ledger):  # noqa: F811
    address = os.getenv('LANGBOT_TEST_KAFKA_BOOTSTRAP_SERVERS')
    if not address:
        pytest.skip('Dedicated Kafka integration broker not configured')
    uid = uuid.uuid4().hex
    topic, dlq, group = f'test-q-{uid}', f'test-dlq-{uid}', f'test-g-{uid}'
    admin = AIOKafkaAdminClient(bootstrap_servers=address)
    await admin.start()
    try:
        await admin.create_topics([NewTopic(topic, 3, 1), NewTopic(dlq, 1, 1)])
        seen = []

        async def rebuild(envelope):
            return envelope

        async def execute(envelope):
            seen.append(envelope.scope.query_uuid)
            return DeliveryStatus.UNKNOWN if len(seen) == 3 else DeliveryStatus.SUCCEEDED

        processor = DurableQueueProcessor(ledger, rebuild, execute)
        config = KafkaQueueConfig(address, topic, dlq, group)
        queue = KafkaPipelineQueue(config, processor)
        envelopes = [QueueEnvelope.from_query(await make_query()) for _ in range(3)]
        await queue.start()
        try:
            for envelope in [envelopes[0], envelopes[0], *envelopes[1:]]:
                await queue.publish(envelope)
            async with asyncio.timeout(20):
                while len(seen) != 3:
                    await asyncio.sleep(0.05)
                assert seen == [envelope.scope.query_uuid for envelope in envelopes]
                # Wait for all four physical records to be committed.
                while True:
                    offsets = [
                        await queue.consumer.committed(TopicPartition(topic, partition)) for partition in range(3)
                    ]
                    if max(offset or 0 for offset in offsets) == 4:
                        break
                    assert queue.ready
                    await asyncio.sleep(0.05)
        finally:
            await queue.close()
        reader = AIOKafkaConsumer(dlq, bootstrap_servers=address, auto_offset_reset='earliest', group_id=f'dlq-{uid}')
        await reader.start()
        try:
            record = await asyncio.wait_for(reader.getone(), 15)
            assert b'unknown_execution' in record.value
        finally:
            await reader.stop()
        restarted = KafkaPipelineQueue(config, processor)
        await restarted.start()
        try:
            final = QueueEnvelope.from_query(await make_query())
            await restarted.publish(final)
            async with asyncio.timeout(20):
                while len(seen) != 4:
                    await asyncio.sleep(0.05)
            assert seen[-1] == final.scope.query_uuid
        finally:
            await restarted.close()
    finally:
        try:
            await admin.delete_topics([topic, dlq])
        finally:
            await admin.close()


@pytest.mark.asyncio
async def test_real_broker_query_pool_controller_and_rebuilt_delivery(ledger):  # noqa: F811
    from types import SimpleNamespace
    from unittest.mock import MagicMock, AsyncMock
    from langbot.pkg.api.context import ExecutionContext
    from langbot.pkg.pipeline.controller import Controller
    from langbot.pkg.pipeline.pool import get_query_execution_context
    from langbot.pkg.pipeline.queue.pool import KafkaQueryPool
    from langbot.pkg.provider.session.sessionmgr import SessionManager
    from langbot_plugin.api.entities.builtin.provider.session import LauncherTypes
    from tests.factories.message import text_chain, friend_message_event

    address = os.getenv('LANGBOT_TEST_KAFKA_BOOTSTRAP_SERVERS')
    if not address:
        pytest.skip('Dedicated Kafka integration broker not configured')
    uid = uuid.uuid4().hex
    topic, dlq, group = f'test-ctrl-{uid}', f'test-ctrl-dlq-{uid}', f'test-ctrl-g-{uid}'
    admin = AIOKafkaAdminClient(bootstrap_servers=address)
    await admin.start()
    admission_topic = f'{topic}.admission'
    await admin.create_topics([NewTopic(topic, 3, 1), NewTopic(dlq, 1, 1), NewTopic(admission_topic, 3, 1)])
    config = KafkaQueueConfig(address, topic, dlq, group)
    seen = []
    blocked = asyncio.Event()
    release = asyncio.Event()
    steering = []

    class LocalPipeline:
        pipeline_entity = SimpleNamespace(config={})
        bound_plugins = []
        bound_mcp_servers = []

        async def run(self, query):
            ctx = get_query_execution_context(query)
            assert ctx.workspace_uuid == 'workspace-a'
            seen.append((ctx.query_uuid, str(query.message_chain)))
            if str(query.message_chain) == 'blocked':
                blocked.set()
                await release.wait()

    async def binding(workspace, *, expected_generation):
        assert workspace == 'workspace-a'
        assert expected_generation == 1
        return SimpleNamespace(instance_uuid='instance')

    async def pipeline_lookup(ctx, pipeline_uuid):
        assert ctx.workspace_uuid == 'workspace-a'
        assert pipeline_uuid == 'pipeline'
        return LocalPipeline()

    async def bot_lookup(ctx, bot_uuid):
        assert ctx.workspace_uuid == 'workspace-a'
        assert bot_uuid == 'bot'
        return SimpleNamespace(adapter=None)

    async def claim_steering(query):
        if str(query.message_chain) == 'steer':
            steering.append(query.query_uuid)
            release.set()
            return True
        return False

    ap = SimpleNamespace(
        persistence_mgr=ledger.persistence,
        workspace_service=SimpleNamespace(get_execution_binding=binding),
        pipeline_mgr=SimpleNamespace(get_pipeline_by_uuid=pipeline_lookup),
        platform_mgr=SimpleNamespace(get_bot_by_uuid=bot_lookup),
        instance_config=SimpleNamespace(data={'concurrency': {'pipeline': 2, 'session': 1}}),
        logger=MagicMock(),
        message_policy_mgr=SimpleNamespace(bind_query=AsyncMock()),
        agent_run_orchestrator=SimpleNamespace(try_claim_steering_from_query=claim_steering),
    )
    ap.query_pool = KafkaQueryPool(ap, config)
    ap.sess_mgr = SessionManager(ap)
    ap.ctrl = Controller(ap)
    transport = ap.query_pool.transport
    try:
        await transport.start()
        chain = text_chain('real controller')
        query = await ap.query_pool.add_query(
            bot_uuid='bot',
            pipeline_uuid='pipeline',
            launcher_type=LauncherTypes.PERSON,
            launcher_id='sender',
            sender_id='sender',
            message_chain=chain,
            message_event=friend_message_event(chain),
            adapter=None,
            execution_context=ExecutionContext('instance', 'workspace-a', 1),
            enqueue=False,
        )
        completed = asyncio.Event()
        object.__setattr__(query, '_completion_event', completed)
        envelope = QueueEnvelope.from_query(query)
        await ap.query_pool.enqueue_registered(query)
        await asyncio.wait_for(completed.wait(), 20)
        assert seen == [(query.query_uuid, 'real controller')]
        assert (await ledger.claim(envelope)).status is DeliveryStatus.SUCCEEDED
        assert not ap.query_pool.cached_queries
        assert not ap.query_pool.queries
        # Simulate a delivery to a new process with no cached Query object.
        uncached = await ap.query_pool.add_query(
            bot_uuid='bot',
            pipeline_uuid='pipeline',
            launcher_type=LauncherTypes.PERSON,
            launcher_id='sender',
            sender_id='sender',
            message_chain=chain,
            message_event=friend_message_event(chain),
            adapter=None,
            execution_context=ExecutionContext('instance', 'workspace-a', 1),
            enqueue=False,
        )
        recovered = QueueEnvelope.from_query(uncached)
        await ap.query_pool.remove_query(uncached)
        await transport.publish(recovered)
        async with asyncio.timeout(20):
            while len(seen) != 2:
                await asyncio.sleep(0.05)
            while ap.query_pool.cached_queries:
                await asyncio.sleep(0.05)
        assert seen[-1] == (uncached.query_uuid, 'real controller')
        assert (await ledger.claim(recovered)).status is DeliveryStatus.SUCCEEDED
        assert transport.ready

        async def submit(text):
            chain = text_chain(text)
            query = await ap.query_pool.add_query(
                bot_uuid='bot',
                pipeline_uuid='pipeline',
                launcher_type=LauncherTypes.PERSON,
                launcher_id='sender',
                sender_id='sender',
                message_chain=chain,
                message_event=friend_message_event(chain),
                adapter=None,
                execution_context=ExecutionContext('instance', 'workspace-a', 1),
                enqueue=False,
            )
            completed = asyncio.Event()
            object.__setattr__(query, '_completion_event', completed)
            envelope = QueueEnvelope.from_query(query)
            await ap.query_pool.enqueue_registered(query)
            return query, completed, envelope

        # The first ordinary turn remains running while subsequent ingress is routed.
        first, first_done, _ = await submit('blocked')
        await asyncio.wait_for(blocked.wait(), 20)
        ordinary, ordinary_done, _ = await submit('ordinary')
        control, control_done, control_envelope = await submit('steer')
        await asyncio.wait_for(control_done.wait(), 20)
        await asyncio.wait_for(first_done.wait(), 20)
        await asyncio.wait_for(ordinary_done.wait(), 20)
        assert steering == [control.query_uuid]
        assert seen[-2:] == [(first.query_uuid, 'blocked'), (ordinary.query_uuid, 'ordinary')]
        from langbot.pkg.pipeline.queue.route_ledger import RouteLedger, RouteStatus

        assert (await RouteLedger(ledger.persistence).claim(control_envelope)).status is RouteStatus.STEERED
        # The route remains STEERED after a physical duplicate.
        await transport.publish(control_envelope)
        await asyncio.sleep(1)
        assert steering == [control.query_uuid]
        assert all(query_id != control.query_uuid for query_id, _ in seen)
    finally:
        await transport.close()
        try:
            await admin.delete_topics([topic, dlq, admission_topic])
        finally:
            await admin.close()


@pytest.mark.asyncio
async def test_real_broker_workspace_quota_cross_partition_progress_and_collision_order():
    from aiokafka.partitioner import DefaultPartitioner

    address = os.getenv('LANGBOT_TEST_KAFKA_BOOTSTRAP_SERVERS')
    if not address:
        pytest.skip('Dedicated Kafka integration broker not configured')
    uid = uuid.uuid4().hex
    topic, dlq, group = f'test-fair-{uid}', f'test-fair-dlq-{uid}', f'test-fair-g-{uid}'
    admin = AIOKafkaAdminClient(bootstrap_servers=address)
    await admin.start()
    await admin.create_topics([NewTopic(topic, 3, 1), NewTopic(dlq, 1, 1)])
    release = asyncio.Event()
    entered = asyncio.Event()
    independent_done = asyncio.Event()
    seen = []
    active = {'workspace-a': 0, 'workspace-b': 0}
    partitioner = DefaultPartitioner()

    async def envelope_at(workspace, partition):
        for launcher in range(100, 300):
            e = QueueEnvelope.from_query(await make_query(workspace, launcher))
            if partitioner(e.partition_key, [0, 1, 2], [0, 1, 2]) == partition:
                return e
        raise AssertionError('Cannot find fixture partition key')

    first = await envelope_at('workspace-a', 0)
    deferred = await envelope_at('workspace-a', 1)
    burst = [await envelope_at('workspace-a', 1) for _ in range(4)]
    collision = await envelope_at('workspace-b', 1)
    independent = await envelope_at('workspace-b', 2)

    async def execute(e):
        workspace = e.scope.workspace_uuid
        active[workspace] += 1
        try:
            assert active[workspace] == 1
            seen.append(e.scope.query_uuid)
            if e.scope.query_uuid == first.scope.query_uuid:
                entered.set()
                await release.wait()
            if e.scope.query_uuid == independent.scope.query_uuid:
                independent_done.set()
        finally:
            active[workspace] -= 1

    queue = KafkaPipelineQueue(
        KafkaQueueConfig(address, topic, dlq, group, max_inflight=2, max_inflight_per_workspace=1),
        execute,
    )
    try:
        await queue.start()
        await queue.publish(first)
        await asyncio.wait_for(entered.wait(), 20)
        for e in [deferred, *burst, collision, independent]:
            await queue.publish(e)
        await asyncio.wait_for(independent_done.wait(), 20)
        assert seen == [first.scope.query_uuid, independent.scope.query_uuid]
        assert queue.workspace_inflight[('instance', 'workspace-a')] == 1
        assert len(queue.pending) <= 3
        async with asyncio.timeout(20):
            while TopicPartition(topic, 1) not in queue.pending:
                assert queue.ready
                await asyncio.sleep(0.05)
        assert queue.pending[TopicPartition(topic, 1)][1] == ('instance', 'workspace-a')
        assert await queue.consumer.committed(TopicPartition(topic, 1)) in (None, 0)
        assert queue.ready
        release.set()
        async with asyncio.timeout(20):
            while (await queue.consumer.committed(TopicPartition(topic, 1))) != 6:
                assert queue.ready
                await asyncio.sleep(0.05)
        # Partition 1's shared physical log remains ordered, including colliding tenant B.
        assert seen[2:] == [e.scope.query_uuid for e in [deferred, *burst, collision]]
        assert not queue.pending
        assert not queue.workspace_inflight
    finally:
        release.set()
        await queue.close()
        try:
            await admin.delete_topics([topic, dlq])
        finally:
            await admin.close()


@pytest.mark.asyncio
async def test_real_broker_lost_owner_cancels_steering_replays_receipt_not_effect(ledger):  # noqa: F811
    from langbot.pkg.pipeline.queue.route_ledger import RouteLedger, RouteStatus
    from langbot.pkg.pipeline.queue.route_processor import DurableAdmissionRouter
    from langbot.pkg.pipeline.queue.transport import RoutedKafkaTransport

    address = os.getenv('LANGBOT_TEST_KAFKA_BOOTSTRAP_SERVERS')
    if not address:
        pytest.skip('Dedicated Kafka integration broker not configured')
    uid = uuid.uuid4().hex
    topic, dlq, group = f'test-owner-{uid}', f'test-owner-dlq-{uid}', f'test-owner-g-{uid}'
    admission = f'{topic}.admission'
    admin = AIOKafkaAdminClient(bootstrap_servers=address)
    await admin.start()
    await admin.create_topics([NewTopic(topic, 1, 1), NewTopic(dlq, 1, 1), NewTopic(admission, 1, 1)])
    config = KafkaQueueConfig(address, topic, dlq, group)
    routes = RouteLedger(ledger.persistence)
    entered = asyncio.Event()
    calls = []
    normal_done = asyncio.Event()
    first = QueueEnvelope.from_query(await make_query())
    second = QueueEnvelope.from_query(await make_query())

    async def rebuild(envelope):
        return envelope

    async def steer(envelope):
        calls.append(envelope.scope.query_uuid)
        if envelope == first:
            entered.set()
            await asyncio.Event().wait()
        return False

    async def execute(envelope):
        assert envelope == second
        normal_done.set()
        return DeliveryStatus.SUCCEEDED

    async def complete(_, status):
        pass

    processor = DurableQueueProcessor(ledger, rebuild, execute)

    def route_factory(forward):
        return DurableAdmissionRouter(routes, rebuild, steer, forward, complete)

    transport = RoutedKafkaTransport(config, ledger.persistence, processor, route_factory)
    replacement = RoutedKafkaTransport(config, ledger.persistence, processor, route_factory)
    try:
        await transport.start()
        await transport.publish(first)
        await asyncio.wait_for(entered.wait(), 20)
        # Actual OS lock loss, not mocked owner.check. The monitor must cancel
        # the live routing coroutine and drain both lanes before reacquisition.
        transport.owner.lock_file.close()
        async with asyncio.timeout(20):
            while transport._shutdown_task is None or not transport._shutdown_task.done():
                await asyncio.sleep(0.05)
        assert not transport.ready
        assert transport.owner.lock_file is None
        assert (await routes.claim(first)).status is RouteStatus.UNKNOWN
        await replacement.start()
        await replacement.publish(second)
        await asyncio.wait_for(normal_done.wait(), 20)
        async with asyncio.timeout(20):
            while await replacement.admission.consumer.committed(TopicPartition(admission, 0)) != 2:
                assert replacement.ready
                await asyncio.sleep(0.05)
        assert calls == [first.scope.query_uuid, second.scope.query_uuid]
    finally:
        await transport.close()
        await replacement.close()
        try:
            await admin.delete_topics([topic, dlq, admission])
        finally:
            await admin.close()
