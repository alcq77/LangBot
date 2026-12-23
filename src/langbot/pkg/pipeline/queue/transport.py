"""Two durable Kafka lanes under one effective instance owner."""

import asyncio
import dataclasses

from ...core.task_boundary import create_detached_task
from .kafka import KafkaPipelineQueue, KafkaQueueConfig, QueueUnavailable
from .owner import KafkaQueueOwner


class RoutedKafkaTransport:
    def __init__(
        self,
        config: KafkaQueueConfig,
        persistence,
        execute,
        route_factory,
        *,
        admission_topic: str | None = None,
        execution_capacity: int | None = None,
    ):
        self.owner = KafkaQueueOwner(persistence, config.topic)
        execution_config = config.for_execution_capacity(
            execution_capacity if execution_capacity is not None else config.max_inflight
        )
        self.execution = KafkaPipelineQueue(execution_config, self._guarded(execute))
        route_topic = admission_topic or f'{config.topic}.admission'
        if route_topic in (config.topic, config.dead_letter_topic):
            raise ValueError('Kafka admission topic must differ from execution and DLQ topics')
        admission_config = dataclasses.replace(config, topic=route_topic, group_id=f'{config.group_id}.admission')
        self.admission = KafkaPipelineQueue(admission_config, self._guarded(route_factory(self.forward)))
        self._monitor = None
        self._shutdown_task = None
        self._failure = None

    def _guarded(self, process):
        async def guarded(envelope):
            await self.owner.check()
            return await process(envelope)

        return guarded

    @property
    def ready(self):
        return self._failure is None and self.execution.ready and self.admission.ready

    async def start(self):
        if self._shutdown_task is not None:
            await asyncio.shield(self._shutdown_task)
            self._shutdown_task = None
        self._failure = None
        await self.owner.start()
        try:
            await self.execution.start()
            await self.admission.start()
            self._monitor = create_detached_task(self._watch_owner(), name='pipeline-kafka-owner')
        except BaseException:
            await self.close()
            raise

    async def publish(self, envelope):
        if not self.ready:
            raise QueueUnavailable('Kafka admission/execution lanes unavailable')
        await self.owner.check()
        await self.admission.publish(envelope)

    async def forward(self, envelope):
        await self.owner.check()
        await self.execution.publish(envelope)

    async def _watch_owner(self):
        try:
            while True:
                await asyncio.sleep(0.5)
                await self.owner.check()
                if not self.ready:
                    raise QueueUnavailable('A durable Kafka lane failed')
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self._failure = exc
            # A process that no longer owns both lanes must not continue steering.
            await self._shutdown()

    async def _close_lanes(self):
        try:
            await self.admission.close()
        finally:
            await self.execution.close()

    async def _shutdown(self):
        # Explicit close and owner monitor use a single shielded teardown.
        # Cancelling the monitor must not interrupt lane close or retain owner.
        if self._shutdown_task is None:

            async def teardown():
                try:
                    await self._close_lanes()
                finally:
                    await self.owner.close()

            self._shutdown_task = create_detached_task(teardown(), name='pipeline-kafka-shutdown')
        await asyncio.shield(self._shutdown_task)

    async def close(self):
        if self._monitor is not None:
            self._monitor.cancel()
            await asyncio.gather(self._monitor, return_exceptions=True)
            self._monitor = None
        await self._shutdown()
