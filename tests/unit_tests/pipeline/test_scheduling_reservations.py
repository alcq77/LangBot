import asyncio
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from langbot.pkg.pipeline.controller import Controller
from langbot.pkg.pipeline.pool import QueryPool, QueryPoolCapacityError, get_query_execution_context
from tests.unit_tests.pipeline.test_queue_envelope import make_query


async def register(pool, workspace, launcher=123):
    example = await make_query(workspace, launcher)
    return await pool.add_query(
        bot_uuid=example.bot_uuid,
        launcher_type=example.launcher_type,
        launcher_id=example.launcher_id,
        sender_id=example.sender_id,
        message_event=example.message_event,
        message_chain=example.message_chain,
        adapter=None,
        pipeline_uuid='pipeline',
        execution_context=replace(example._execution_context, query_uuid=None, pipeline_uuid=None),
    )


@pytest.mark.asyncio
async def test_steering_reservation_preserves_query_and_revalidates_exact_scope():
    pool = QueryPool(max_queries=2, max_queries_per_workspace=1)
    query = await register(pool, 'workspace-a')
    other = await register(pool, 'workspace-b')
    async with pool:
        reservation = pool.reserve_steering_locked(query, object())
        assert reservation is not None
        assert pool.steering_reservation_valid_locked(reservation)
        assert pool.reserve_steering_locked(query, object()) is None
        with pytest.raises(RuntimeError, match='reserved'):
            pool.mark_query_running_locked(query)
    with pytest.raises(QueryPoolCapacityError):
        await register(pool, 'workspace-a')
    assert await pool.get_query('workspace-b', other.query_uuid) is other
    assert await pool.remove_query(query)
    async with pool:
        assert not pool.steering_reservation_valid_locked(reservation)
        pool.release_steering_locked(reservation)
    assert not pool.steering_reservations


@pytest.mark.asyncio
async def test_slow_steering_does_not_lock_unrelated_workspace_or_claim_removed_query():
    pool = QueryPool()
    a = await register(pool, 'workspace-a')
    slow_started = asyncio.Event()
    release = asyncio.Event()
    other_completed = asyncio.Event()
    busy = SimpleNamespace(_semaphore=asyncio.Semaphore(0))
    idle = SimpleNamespace(_semaphore=asyncio.Semaphore(1))
    tasks = []
    claims = []

    def session(q):
        return busy if get_query_execution_context(q).workspace_uuid == 'workspace-a' else idle

    def spawn(coro, **_):
        task = asyncio.create_task(coro)
        tasks.append(task)
        return task

    app = SimpleNamespace(
        instance_config=SimpleNamespace(data={'concurrency': {'pipeline': 2}}),
        query_pool=pool,
        sess_mgr=SimpleNamespace(get_scheduling_session=session),
        persistence_mgr=SimpleNamespace(mode='oss'),
        logger=MagicMock(),
        task_mgr=SimpleNamespace(create_task=spawn),
    )
    controller = Controller(app)
    controller._assert_query_execution_active = AsyncMock()

    async def probe(query, *, verify, strict):
        slow_started.set()
        assert not pool.pool_lock.locked()
        await release.wait()
        if await verify():
            claims.append(query.query_uuid)
            return True
        return False

    async def process(query, *, selected_session, global_slot_reserved):
        assert get_query_execution_context(query).workspace_uuid == 'workspace-b'
        await pool.remove_query(query)
        async with pool:
            selected_session._semaphore.release()
            controller.semaphore.release()
            pool.condition.notify_all()
        other_completed.set()

    controller._try_claim_steering_before_session_slot = probe
    controller._process_query = process
    consumer = asyncio.create_task(controller.consumer())
    try:
        await asyncio.wait_for(slow_started.wait(), 2)
        b = await asyncio.wait_for(register(pool, 'workspace-b'), 1)
        await asyncio.wait_for(other_completed.wait(), 1)
        assert await pool.get_query('workspace-b', b.query_uuid) is None
        assert await pool.remove_query(a)
        release.set()
        async with asyncio.timeout(2):
            while controller._probe_by_session:
                await asyncio.sleep(0)
        assert claims == []
        assert not pool.steering_reservations
        assert controller.semaphore._value == 2
    finally:
        consumer.cancel()
        await asyncio.gather(consumer, *tasks, return_exceptions=True)


@pytest.mark.asyncio
async def test_legacy_task_cancelled_before_first_coroutine_turn_releases_both_slots():
    pool = QueryPool()
    query = await register(pool, 'workspace-a')
    session = SimpleNamespace(_semaphore=asyncio.Semaphore(1))
    created = asyncio.Event()

    def spawn(coro, **kwargs):
        task = asyncio.create_task(coro)
        task.cancel()
        created.set()
        return SimpleNamespace(task=task)

    app = SimpleNamespace(
        instance_config=SimpleNamespace(data={'concurrency': {'pipeline': 1}}),
        query_pool=pool,
        sess_mgr=SimpleNamespace(get_scheduling_session=lambda _: session),
        task_mgr=SimpleNamespace(create_task=spawn),
        logger=MagicMock(),
    )
    controller = Controller(app)
    controller._process_query = AsyncMock()
    consumer = asyncio.create_task(controller.consumer())
    try:
        await asyncio.wait_for(created.wait(), 2)
        async with asyncio.timeout(2):
            while controller.semaphore.locked() or pool.cached_queries:
                await asyncio.sleep(0)
        assert session._semaphore._value == 1
        assert await pool.get_query('workspace-a', query.query_uuid) is None
        assert not pool.active_query_count_by_workspace
        controller._process_query.assert_not_awaited()
    finally:
        consumer.cancel()
        await asyncio.gather(consumer, return_exceptions=True)


@pytest.mark.asyncio
async def test_same_session_order_is_preserved_while_steering_probe_is_pending():
    pool = QueryPool()
    first, second = await register(pool, 'workspace-a'), await register(pool, 'workspace-a')
    session = SimpleNamespace(_semaphore=asyncio.Semaphore(0))
    entered, release, completed = asyncio.Event(), asyncio.Event(), asyncio.Event()
    seen, probed, tasks = [], [], []

    def spawn(coro, **kwargs):
        task = asyncio.create_task(coro)
        tasks.append(task)
        return task

    app = SimpleNamespace(
        instance_config=SimpleNamespace(data={'concurrency': {'pipeline': 2}}),
        query_pool=pool,
        sess_mgr=SimpleNamespace(get_scheduling_session=lambda _: session),
        task_mgr=SimpleNamespace(create_task=spawn),
        logger=MagicMock(),
    )
    controller = Controller(app)

    async def probe(query, **kwargs):
        probed.append(query.query_uuid)
        entered.set()
        await release.wait()
        return False

    async def process(query, *, selected_session, global_slot_reserved):
        seen.append(query.query_uuid)
        await pool.remove_query(query)
        async with pool:
            selected_session._semaphore.release()
            controller.semaphore.release()
            pool.condition.notify_all()
        if len(seen) == 2:
            completed.set()

    controller._try_claim_steering_before_session_slot = probe
    controller._process_query = process
    consumer = asyncio.create_task(controller.consumer())
    try:
        await asyncio.wait_for(entered.wait(), 2)
        assert probed == [first.query_uuid]
        # The active turn finishes while the first queued probe is still pending.
        async with pool:
            session._semaphore.release()
            pool.condition.notify_all()
        await asyncio.sleep(0)
        assert not seen
        release.set()
        await asyncio.wait_for(completed.wait(), 2)
        assert seen == [first.query_uuid, second.query_uuid]
        assert probed == [first.query_uuid]
        assert controller.semaphore._value == 2
        assert session._semaphore._value == 1
        assert not pool.steering_reservations
    finally:
        release.set()
        consumer.cancel()
        await asyncio.gather(consumer, *tasks, return_exceptions=True)


@pytest.mark.asyncio
async def test_owner_fence_before_pipeline_effect_restores_execution_capacity():
    from langbot.pkg.pipeline.queue.kafka import QueueUnavailable

    pool = QueryPool()
    query = await register(pool, 'workspace-a')
    session = SimpleNamespace(_semaphore=asyncio.Semaphore(1))
    pipeline = SimpleNamespace(run=AsyncMock())
    app = SimpleNamespace(
        instance_config=SimpleNamespace(data={'concurrency': {'pipeline': 1}}),
        query_pool=pool,
        sess_mgr=SimpleNamespace(get_scheduling_session=lambda _: session),
        pipeline_mgr=SimpleNamespace(get_pipeline_by_uuid=AsyncMock(return_value=pipeline)),
        persistence_mgr=SimpleNamespace(mode='oss'),
        logger=MagicMock(),
    )
    controller = Controller(app)
    controller._assert_query_execution_active = AsyncMock(return_value=get_query_execution_context(query))
    owner = AsyncMock(side_effect=QueueUnavailable('owner lost during pipeline lookup'))
    with pytest.raises(QueueUnavailable):
        await controller.execute_durable(query, verify_owner=owner)
    pipeline.run.assert_not_awaited()
    owner.assert_awaited_once()
    assert not pool.cached_queries
    assert session._semaphore._value == 1
    assert controller.semaphore._value == 1
