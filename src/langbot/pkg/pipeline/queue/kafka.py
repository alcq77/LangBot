"""Async Kafka transport. Commit only an acknowledged terminal receipt."""

from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
import hashlib
import json
import logging

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer, ConsumerRebalanceListener
from aiokafka.structs import TopicPartition

from ...core.task_boundary import create_detached_task
from .envelope import QueueEnvelope

logger = logging.getLogger(__name__)


class PreDispatchError(RuntimeError):
    """No business side effects have started; retry is permitted."""


class PermanentPreDispatchError(RuntimeError):
    """An unrecoverable admission rejection with a safe diagnostic reason."""


class QueueUnavailable(RuntimeError):
    """Durable transport is not available. Never fall back to local memory."""


@dataclass(frozen=True)
class KafkaQueueConfig:
    bootstrap_servers: str
    topic: str
    dead_letter_topic: str
    group_id: str
    max_inflight: int = 32
    predispatch_attempts: int = 3
    retry_seconds: float = 1.0
    client_options: dict = field(default_factory=dict)
    max_inflight_per_workspace: int | None = None

    def __post_init__(self):
        if not all((self.bootstrap_servers, self.topic, self.dead_letter_topic, self.group_id)):
            raise ValueError('Kafka addresses, both topics and consumer group are required')
        if self.topic == self.dead_letter_topic:
            raise ValueError('Kafka queue and dead-letter topics must differ')
        if self.max_inflight < 1 or self.predispatch_attempts < 1 or self.retry_seconds < 0:
            raise ValueError('Invalid Kafka concurrency/retry settings')
        if (
            self.max_inflight_per_workspace is not None
            and not 1 <= self.max_inflight_per_workspace <= self.max_inflight
        ):
            raise ValueError('Invalid Kafka per-workspace concurrency limit')

    def for_execution_capacity(self, pipeline_capacity: int) -> KafkaQueueConfig:
        # Controller has its own execution semaphore. Budget against that real
        # capacity, not a larger broker fetch capacity, to reserve another slot.
        from dataclasses import replace

        if pipeline_capacity < 1:
            raise ValueError('Pipeline concurrency must be positive')
        capacity = min(self.max_inflight, pipeline_capacity)
        budget = min(
            self.max_inflight_per_workspace
            if self.max_inflight_per_workspace is not None
            else max(1, min(8, capacity // 2)),
            max(1, capacity - 1),
        )
        return replace(self, max_inflight=capacity, max_inflight_per_workspace=budget)

    @property
    def workspace_limit(self) -> int:
        if self.max_inflight_per_workspace is not None:
            return self.max_inflight_per_workspace
        return max(1, min(8, self.max_inflight // 2))


RecordProcessor = Callable[[QueueEnvelope], Awaitable[str | None]]


class _Rebalance(ConsumerRebalanceListener):
    def __init__(self, queue: KafkaPipelineQueue):
        self.queue = queue

    async def on_partitions_revoked(self, revoked):
        await self.queue.revoke(set(revoked))

    async def on_partitions_assigned(self, assigned):
        self.queue.assigned.update(assigned)


class KafkaPipelineQueue:
    def __init__(self, config: KafkaQueueConfig, process: RecordProcessor):
        self.config = config
        self.process = process
        self.producer = None
        self.consumer = None
        self.assigned: set[TopicPartition] = set()
        self.inflight: dict[TopicPartition, asyncio.Task] = {}
        # One fetched, uncommitted head per partition. Deferred heads remain
        # paused rather than being evicted, skipped, or committed out of order.
        self.pending: dict[TopicPartition, tuple[object, tuple[str, str] | None]] = {}
        self.inflight_scope: dict[TopicPartition, tuple[str, str] | None] = {}
        self.workspace_inflight: Counter = Counter()
        self._poll_task: asyncio.Task | None = None
        self._failure: BaseException | None = None
        self._closed = True

    @property
    def ready(self) -> bool:
        return not self._closed and self._failure is None and self._poll_task is not None

    async def start(self) -> None:
        if not self._closed:
            raise RuntimeError('Kafka queue already started')
        self._failure = None
        options = dict(self.config.client_options)
        self.producer = AIOKafkaProducer(
            bootstrap_servers=self.config.bootstrap_servers,
            acks='all',
            enable_idempotence=True,
            **options,
        )
        self.consumer = AIOKafkaConsumer(
            bootstrap_servers=self.config.bootstrap_servers,
            group_id=self.config.group_id,
            enable_auto_commit=False,
            auto_offset_reset='earliest',
            **options,
        )
        try:
            await self.producer.start()
            for topic in (self.config.topic, self.config.dead_letter_topic):
                if not await self.producer.partitions_for(topic):
                    raise QueueUnavailable(f'Kafka topic unavailable: {topic}')
            self.consumer.subscribe([self.config.topic], listener=_Rebalance(self))
            await self.consumer.start()
            self._closed = False
            self._poll_task = create_detached_task(self._poll(), name='pipeline-kafka-poll')
        except BaseException:
            await self.close()
            raise

    async def publish(self, envelope: QueueEnvelope) -> None:
        if not self.ready:
            raise QueueUnavailable('Kafka pipeline queue is not healthy') from self._failure
        await self.producer.send_and_wait(
            self.config.topic,
            value=envelope.encode(),
            key=envelope.partition_key,
        )

    async def revoke(self, revoked: set[TopicPartition]) -> None:
        self.assigned.difference_update(revoked)
        for tp in revoked:
            self.pending.pop(tp, None)
        tasks = [self.inflight[tp] for tp in revoked if tp in self.inflight]
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        # A task may be cancelled before its coroutine enters the finally block.
        for tp in revoked:
            self._release_inflight(tp)

    def _release_inflight(self, tp):
        self.inflight.pop(tp, None)
        if tp in self.inflight_scope:
            scope = self.inflight_scope.pop(tp)
            self.workspace_inflight[scope] -= 1
            if self.workspace_inflight[scope] == 0:
                del self.workspace_inflight[scope]

    @staticmethod
    def _record_scope(record):
        try:
            scope = QueueEnvelope.decode(record.value, record.key).scope
        except (ValueError, TypeError):
            # Malformed envelopes get their own bounded diagnostic lane.
            return None
        return scope.instance_uuid, scope.workspace_uuid

    def _schedule_pending(self) -> None:
        # Ordered dict insertion tracks arrival of partition heads. Skip a
        # saturated workspace without discarding its head or blocking eligible
        # work from other partitions; FIFO within a partition is unchanged.
        for tp, (record, scope) in list(self.pending.items()):
            if len(self.inflight) >= self.config.max_inflight:
                break
            if self.workspace_inflight[scope] >= self.config.workspace_limit:
                continue
            del self.pending[tp]
            self.workspace_inflight[scope] += 1
            self.inflight_scope[tp] = scope
            self.inflight[tp] = create_detached_task(
                self._handle(tp, record),
                name=f'pipeline-kafka-{tp.partition}',
                workspace_uuid=scope[1] if scope is not None else None,
            )

    async def _poll(self) -> None:
        try:
            while not self._closed and self._failure is None:
                self._schedule_pending()
                free = self.config.max_inflight - len(self.inflight)
                eligible = self.assigned - self.inflight.keys() - self.pending.keys()
                if free <= 0 or not eligible:
                    # Keep poll progress alive during long queries. A paused
                    # partition may resume while getmany awaits; its newly
                    # fetched head is valid and remains bounded, not discarded.
                    paused = self.assigned.intersection(self.inflight.keys() | self.pending.keys())
                    if not paused:
                        await asyncio.sleep(0.02)
                        continue
                    records = await self.consumer.getmany(*paused, timeout_ms=50, max_records=1)
                else:
                    records = await self.consumer.getmany(*eligible, timeout_ms=100, max_records=1)
                for tp, messages in records.items():
                    if tp not in self.assigned:
                        continue
                    if len(messages) != 1 or tp in self.inflight or tp in self.pending:
                        raise RuntimeError('Kafka returned records outside single-partition scheduling contract')
                    self.consumer.pause(tp)
                    self.pending[tp] = (messages[0], self._record_scope(messages[0]))
                    self._schedule_pending()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self._failure = exc
            logger.exception('Kafka pipeline polling stopped')

    async def _dead_letter(self, record, reason: str) -> None:
        # Never copy private message bodies or adapter tokens into a diagnostic topic.
        receipt = {
            'version': 1,
            'topic': record.topic,
            'partition': record.partition,
            'offset': record.offset,
            'payload_sha256': hashlib.sha256(record.value or b'').hexdigest(),
            'reason': reason,
        }
        key = f'{record.topic}:{record.partition}:{record.offset}'.encode()
        await self.producer.send_and_wait(
            self.config.dead_letter_topic,
            key=key,
            value=json.dumps(receipt, separators=(',', ':')).encode(),
        )

    async def _handle(self, tp: TopicPartition, record) -> None:
        try:
            try:
                envelope = QueueEnvelope.decode(record.value, record.key)
            except (ValueError, TypeError):
                await self._dead_letter(record, 'invalid_envelope')
            else:
                for attempt in range(self.config.predispatch_attempts):
                    try:
                        reason = await self.process(envelope)
                    except PermanentPreDispatchError as exc:
                        await self._dead_letter(record, str(exc))
                        break
                    except PreDispatchError:
                        if attempt + 1 == self.config.predispatch_attempts:
                            await self._dead_letter(record, 'predispatch_exhausted')
                            break
                        await asyncio.sleep(self.config.retry_seconds)
                    else:
                        if reason is not None:
                            await self._dead_letter(record, reason)
                        break
            if tp in self.assigned:
                # Any commit error stops polling: never skip a prior offset.
                await self.consumer.commit({tp: record.offset + 1})
        except asyncio.CancelledError:
            if tp in self.assigned:
                # A lifecycle cancellation while we still own this partition
                # must not resume at the next fetched offset and skip this one.
                # Stop the lane; restart uses the last committed offset.
                self._failure = QueueUnavailable('Kafka delivery cancelled while partition remained assigned')
            raise
        except Exception as exc:
            self._failure = exc
            logger.exception('Kafka pipeline delivery stopped without commit')
        finally:
            if self.inflight.get(tp) is asyncio.current_task():
                self._release_inflight(tp)
                if tp in self.assigned and self._failure is None:
                    self.consumer.resume(tp)

    async def close(self) -> None:
        self._closed = True
        if self._poll_task is not None:
            self._poll_task.cancel()
            await asyncio.gather(self._poll_task, return_exceptions=True)
            self._poll_task = None
        await self.revoke(set(self.assigned) | set(self.inflight) | set(self.pending))
        try:
            if self.consumer is not None:
                await self.consumer.stop()
        finally:
            if self.producer is not None:
                await self.producer.stop()
        self.consumer = self.producer = None
