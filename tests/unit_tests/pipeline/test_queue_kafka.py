import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiokafka.structs import TopicPartition

from langbot.pkg.pipeline.queue.envelope import QueueEnvelope
from langbot.pkg.pipeline.queue.kafka import KafkaPipelineQueue, KafkaQueueConfig, PreDispatchError
from tests.unit_tests.pipeline.test_queue_envelope import make_query


@pytest.fixture
async def delivery():
    envelope = QueueEnvelope.from_query(await make_query())
    return envelope, SimpleNamespace(
        topic='input', partition=0, offset=5, key=envelope.partition_key, value=envelope.encode()
    )


def queue_with_mocks(process):
    queue = KafkaPipelineQueue(KafkaQueueConfig('local', 'input', 'dlq', 'group', retry_seconds=0), process)
    queue.producer = SimpleNamespace(send_and_wait=AsyncMock())
    queue.consumer = SimpleNamespace(commit=AsyncMock(), resume=MagicMock())
    tp = TopicPartition('input', 0)
    queue.assigned.add(tp)
    return queue, tp


@pytest.mark.asyncio
async def test_terminal_receipt_precedes_offset_commit(delivery):
    envelope, record = delivery
    completed = asyncio.Event()

    async def execute(value):
        assert value.digest == envelope.digest
        await completed.wait()

    queue, tp = queue_with_mocks(execute)
    task = asyncio.create_task(queue._handle(tp, record))
    await asyncio.sleep(0)
    queue.consumer.commit.assert_not_awaited()
    completed.set()
    await task
    queue.consumer.commit.assert_awaited_once_with({tp: 6})
    queue.producer.send_and_wait.assert_not_awaited()


@pytest.mark.asyncio
async def test_predispatch_retries_then_dlq_ack_precedes_commit(delivery):
    _, record = delivery
    process = AsyncMock(side_effect=PreDispatchError('not dispatched'))
    queue, tp = queue_with_mocks(process)
    queue.producer.send_and_wait.side_effect = lambda *a, **k: queue.consumer.commit.assert_not_awaited()
    await queue._handle(tp, record)
    assert process.await_count == 3
    queue.producer.send_and_wait.assert_awaited_once()
    assert b'predispatch_exhausted' in queue.producer.send_and_wait.call_args.kwargs['value']
    assert b'external-1' not in queue.producer.send_and_wait.call_args.kwargs['value']
    queue.consumer.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_failed_dlq_and_failed_commit_stop_instead_of_advancing(delivery):
    _, record = delivery
    queue, tp = queue_with_mocks(AsyncMock(return_value='unknown_execution'))
    queue.producer.send_and_wait.side_effect = RuntimeError('broker unavailable')
    await queue._handle(tp, record)
    assert queue._failure is not None
    queue.consumer.commit.assert_not_awaited()
    queue, tp = queue_with_mocks(AsyncMock(return_value=None))
    queue.consumer.commit.side_effect = RuntimeError('commit rejected')
    await queue._handle(tp, record)
    assert queue._failure is not None


@pytest.mark.asyncio
async def test_revoke_cancels_inflight_without_offset_commit(delivery):
    _, record = delivery
    started = asyncio.Event()

    async def process(_):
        started.set()
        await asyncio.Event().wait()

    queue, tp = queue_with_mocks(process)
    task = asyncio.create_task(queue._handle(tp, record))
    queue.inflight[tp] = task
    await started.wait()
    await queue.revoke({tp})
    assert task.cancelled()
    queue.consumer.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_paused_partition_resumes_while_poll_awaits_record(delivery):
    _, record = delivery
    release = asyncio.Event()
    first_started = asyncio.Event()
    second_done = asyncio.Event()

    async def process(_):
        if not first_started.is_set():
            first_started.set()
            await release.wait()
        else:
            second_done.set()

    queue, tp = queue_with_mocks(process)
    queue._closed = False
    queue.consumer.pause = MagicMock()
    queue.pending[tp] = (record, queue._record_scope(record))
    queue._schedule_pending()
    await first_started.wait()
    first_task = queue.inflight[tp]
    returned = False

    async def getmany(*partitions, **kwargs):
        nonlocal returned
        if not returned:
            returned = True
            assert tp in partitions
            release.set()
            await first_task
            next_record = SimpleNamespace(**vars(record))
            next_record.offset += 1
            return {tp: [next_record]}
        await asyncio.sleep(0.01)
        return {}

    queue.consumer.getmany = AsyncMock(side_effect=getmany)
    poll = asyncio.create_task(queue._poll())
    try:
        await asyncio.wait_for(second_done.wait(), 2)
        async with asyncio.timeout(2):
            while queue.inflight:
                await asyncio.sleep(0)
        assert queue._failure is None
        assert queue.consumer.commit.await_args_list[-1].args == ({tp: 7},)
        assert not queue.pending
        assert not queue.workspace_inflight
    finally:
        queue._closed = True
        poll.cancel()
        await asyncio.gather(poll, return_exceptions=True)
        await queue.revoke({tp})


@pytest.mark.asyncio
async def test_revoke_releases_pending_head_and_budget_before_task_starts(delivery):
    _, record = delivery
    queue, tp = queue_with_mocks(AsyncMock())
    other = TopicPartition('input', 1)
    queue.assigned.add(other)
    queue.pending[tp] = (record, queue._record_scope(record))
    queue._schedule_pending()
    queue.pending[other] = (record, queue._record_scope(record))
    await queue.revoke({tp, other})
    assert not queue.pending
    assert not queue.inflight
    assert not queue.workspace_inflight
    queue.consumer.commit.assert_not_awaited()
    queue.process.assert_not_awaited()


@pytest.mark.asyncio
async def test_cancellation_while_assigned_does_not_resume_past_uncommitted_record(delivery):
    _, record = delivery
    entered = asyncio.Event()

    async def process(_):
        entered.set()
        await asyncio.Event().wait()

    queue, tp = queue_with_mocks(process)
    task = asyncio.create_task(queue._handle(tp, record))
    queue.inflight[tp] = task
    await entered.wait()
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    assert queue._failure is not None
    assert tp in queue.assigned
    assert not queue.inflight
    queue.consumer.commit.assert_not_awaited()
    queue.consumer.resume.assert_not_called()
