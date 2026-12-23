import asyncio
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from langbot.pkg.pipeline.queue.kafka import KafkaQueueConfig, QueueUnavailable
from langbot.pkg.pipeline.queue.ledger import DeliveryStatus
from langbot.pkg.pipeline.queue.pool import KafkaQueryPool
from tests.unit_tests.pipeline.test_queue_envelope import make_query


async def register(pool):
    example = await make_query()
    scope = example._execution_context
    return await pool.add_query(
        bot_uuid=example.bot_uuid,
        launcher_type=example.launcher_type,
        launcher_id=example.launcher_id,
        sender_id=example.sender_id,
        message_event=example.message_event,
        message_chain=example.message_chain,
        adapter=None,
        execution_context=replace(scope, query_uuid=None),
        enqueue=False,
    )


@pytest.mark.asyncio
async def test_broker_is_only_admission_path_and_durable_completion():
    pool = KafkaQueryPool(SimpleNamespace(persistence_mgr=None), KafkaQueueConfig('local', 'input', 'dlq', 'group'))
    pool.transport.publish = AsyncMock()
    query = await register(pool)
    event = asyncio.Event()
    object.__setattr__(query, '_completion_event', event)
    await pool.enqueue_registered(query)
    assert not pool.queries
    pool.transport.publish.assert_awaited_once()
    await pool.remove_query(query)
    assert not event.is_set()
    await pool.complete(query, DeliveryStatus.SUCCEEDED)
    assert event.is_set()


@pytest.mark.asyncio
async def test_kafka_unavailable_rejects_instead_of_memory_fallback():
    pool = KafkaQueryPool(SimpleNamespace(persistence_mgr=None), KafkaQueueConfig('local', 'input', 'dlq', 'group'))
    query = await register(pool)
    with pytest.raises(QueueUnavailable):
        await pool.enqueue_registered(query)
    assert not pool.queries
    assert not pool.cached_queries


def test_execution_workspace_budget_respects_controller_capacity():
    ap = SimpleNamespace(persistence_mgr=None, instance_config=SimpleNamespace(data={'concurrency': {'pipeline': 3}}))
    config = KafkaQueueConfig('local', 'input', 'dlq', 'group', max_inflight=32, max_inflight_per_workspace=8)
    pool = KafkaQueryPool(ap, config)
    assert pool.transport.execution.config.max_inflight == 3
    assert pool.transport.execution.config.workspace_limit == 2
    assert pool.transport.admission.config.max_inflight == 32
    assert pool.transport.admission.config.workspace_limit == 8


@pytest.mark.asyncio
async def test_concurrent_rebuild_after_sdk_io_reuses_identity_and_count(monkeypatch):
    from langbot.pkg.pipeline.queue.envelope import QueueEnvelope
    from langbot.pkg.pipeline.queue import pool as pool_module

    source = QueueEnvelope.from_query(await make_query())
    entered = asyncio.Event()
    release = asyncio.Event()
    fetch_count = 0

    async def decode_source(codec, payload):
        nonlocal fetch_count
        fetch_count += 1
        if fetch_count == 2:
            entered.set()
        await release.wait()
        return payload

    monkeypatch.setattr(pool_module, 'adapter_source_codec', lambda adapter, decode=False: decode_source)
    binding = AsyncMock()
    monkeypatch.setattr(pool_module, 'ensure_execution_binding_active', binding)
    app = SimpleNamespace(
        persistence_mgr=None,
        platform_mgr=SimpleNamespace(get_bot_by_uuid=AsyncMock(return_value=SimpleNamespace(adapter=None))),
    )
    pool = KafkaQueryPool(app, KafkaQueueConfig('local', 'input', 'dlq', 'group'))
    first = asyncio.create_task(pool.rebuild(source))
    second = asyncio.create_task(pool.rebuild(source))
    try:
        await asyncio.wait_for(entered.wait(), 2)
        assert not pool.pool_lock.locked()
        release.set()
        a, b = await asyncio.gather(first, second)
        assert a is b
        assert len(pool.cached_queries) == 1
        assert pool.active_query_count_by_workspace == {'workspace-a': 1}
        assert binding.await_count == 4
        await pool.remove_query(a)
        assert not pool.cached_queries and not pool.active_query_count_by_workspace
    finally:
        release.set()
        await asyncio.gather(first, second, return_exceptions=True)


@pytest.mark.asyncio
async def test_rebuild_rechecks_generation_after_slow_sdk_fetch(monkeypatch):
    from langbot.pkg.pipeline.queue.envelope import QueueEnvelope
    from langbot.pkg.pipeline.queue import pool as pool_module
    from langbot.pkg.pipeline.queue.kafka import PermanentPreDispatchError
    from langbot.pkg.workspace.errors import WorkspaceGenerationMismatchError

    source = QueueEnvelope.from_query(await make_query())
    decoder = AsyncMock(side_effect=lambda codec, payload: payload)
    monkeypatch.setattr(pool_module, 'adapter_source_codec', lambda adapter, decode=False: decoder)
    binding = AsyncMock(side_effect=[None, WorkspaceGenerationMismatchError('placement changed during fetch')])
    monkeypatch.setattr(pool_module, 'ensure_execution_binding_active', binding)
    app = SimpleNamespace(
        persistence_mgr=None,
        platform_mgr=SimpleNamespace(get_bot_by_uuid=AsyncMock(return_value=SimpleNamespace(adapter=None))),
    )
    pool = KafkaQueryPool(app, KafkaQueueConfig('local', 'input', 'dlq', 'group'))
    with pytest.raises(PermanentPreDispatchError, match='stale_workspace'):
        await pool.rebuild(source)
    decoder.assert_awaited_once()
    assert binding.await_count == 2
    assert not pool.cached_queries and not pool.active_query_count_by_workspace
