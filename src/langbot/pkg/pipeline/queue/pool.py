"""Kafka-backed admission; local cache holds only live request references."""

from __future__ import annotations

import os
import inspect

from ..pool import QueryPool, QueryPoolCapacityError, QueryNotFoundError, get_query_execution_context
from ..binding_guard import ensure_execution_binding_active
from ...utils import constants
from ...workspace.errors import WorkspaceError
from .envelope import QueueEnvelope, UnsupportedQueueSource
from .kafka import KafkaQueueConfig, PreDispatchError, PermanentPreDispatchError
from .ledger import DeliveryLedger, DeliveryStatus
from .processor import DurableQueueProcessor
from .source import adapter_source_codec
from .route_ledger import RouteLedger
from .route_processor import DurableAdmissionRouter
from .transport import RoutedKafkaTransport


class KafkaQueryPool(QueryPool):
    def __init__(self, ap, config: KafkaQueueConfig, *, admission_topic: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self.ap = ap
        execution = DurableQueueProcessor(DeliveryLedger(ap.persistence_mgr), self.rebuild, self.execute, self.complete)

        def route_factory(forward):
            return DurableAdmissionRouter(
                RouteLedger(ap.persistence_mgr), self.rebuild, self.steer, forward, self.complete
            )

        instance_data = getattr(getattr(ap, 'instance_config', None), 'data', {})
        self.transport = RoutedKafkaTransport(
            config,
            ap.persistence_mgr,
            execution,
            route_factory,
            admission_topic=admission_topic,
            execution_capacity=instance_data.get('concurrency', {}).get('pipeline'),
        )

    def _admit_query_locked(self, workspace_uuid):
        # Never discard a broker-owned message to make space in the local cache.
        if self.active_query_count_by_workspace.get(workspace_uuid, 0) >= self.max_queries_per_workspace:
            raise QueryPoolCapacityError('Workspace live query capacity reached')
        if len(self.cached_queries) >= self.max_queries:
            raise QueryPoolCapacityError('Global live query capacity reached')

    async def add_query(self, *args, enqueue=True, **kwargs):
        query = await super().add_query(*args, enqueue=False, **kwargs)
        if enqueue:
            await self.enqueue_registered(query)
        return query

    async def enqueue_registered(self, query):
        scope = get_query_execution_context(query)
        try:
            async with self.condition:
                if self.cached_queries.get((scope.workspace_uuid, query.query_uuid)) is not query:
                    raise QueryNotFoundError('Query no longer registered')
                if getattr(query, '_kafka_digest', None):
                    raise ValueError('Query already published or publication pending')
                encoder = adapter_source_codec(query.adapter)
                envelope = QueueEnvelope.from_query(query, encode_source=encoder if callable(encoder) else None)
                object.__setattr__(query, '_kafka_digest', envelope.digest)
            await self.transport.publish(envelope)
        except BaseException:
            # Publication may have succeeded remotely; never resubmit automatically.
            await self.remove_query(query)
            raise

    def remove_query_locked(self, query):
        # Pipeline/Controller can remove runtime references before ledger completion.
        # The durable processor alone releases completion for published work.
        completion = getattr(query, '_completion_event', None)
        if getattr(query, '_kafka_digest', None) and completion is not None:
            object.__setattr__(query, '_completion_event', None)
            try:
                return super().remove_query_locked(query)
            finally:
                object.__setattr__(query, '_completion_event', completion)
        return super().remove_query_locked(query)

    async def rebuild(self, envelope):
        context = envelope.scope.context()
        try:
            await ensure_execution_binding_active(self.ap, context, require_instance_match=True, force=True)
        except WorkspaceError as exc:
            raise PermanentPreDispatchError('stale_workspace') from exc
        async with self.condition:
            cached = self.cached_queries.get((context.workspace_uuid, context.query_uuid))
            if cached is not None:
                if getattr(cached, '_kafka_digest', None) != envelope.digest:
                    raise PermanentPreDispatchError('payload_conflict')
                return cached
        if envelope.live_only:
            raise PermanentPreDispatchError('response_collector_lost')
        if context.bot_uuid == constants.WEBSOCKET_PROXY_BOT_UUID:
            bot = await self.ap.platform_mgr.get_websocket_proxy_bot(context)
        else:
            bot = await self.ap.platform_mgr.get_bot_by_uuid(context, context.bot_uuid)
        if bot is None:
            raise PreDispatchError('Bot unavailable')
        try:
            decoder = adapter_source_codec(bot.adapter, decode=True)
            # Some platform SDKs must fetch a message by its durable IDs.
            # Never await that network lookup under the global query pool lock.
            if callable(decoder):
                decoded = decoder(envelope.source_codec, envelope.source)
                if inspect.isawaitable(decoded):
                    decoded = await decoded

                def source_decoder(_codec, _source):
                    return decoded
            else:
                source_decoder = None
            # The SDK fetch may have crossed a placement change or raced the
            # other Kafka lane reconstructing the same durable query.
            try:
                await ensure_execution_binding_active(self.ap, context, require_instance_match=True, force=True)
            except WorkspaceError as exc:
                raise PermanentPreDispatchError('stale_workspace') from exc
            async with self.condition:
                cached = self.cached_queries.get((context.workspace_uuid, context.query_uuid))
                if cached is not None:
                    if getattr(cached, '_kafka_digest', None) != envelope.digest:
                        raise PermanentPreDispatchError('payload_conflict')
                    return cached
                self._admit_query_locked(context.workspace_uuid)
                query = envelope.rebuild(bot.adapter, query_id=self.query_id_counter, decode_source=source_decoder)
                self.query_id_counter += 1
                object.__setattr__(query, '_kafka_digest', envelope.digest)
                self.cached_queries[(context.workspace_uuid, context.query_uuid)] = query
                self.legacy_query_index[(context.workspace_uuid, query.query_id)] = context.query_uuid
                self.active_query_count_by_workspace[context.workspace_uuid] = (
                    self.active_query_count_by_workspace.get(context.workspace_uuid, 0) + 1
                )
                return query
        except QueryPoolCapacityError as exc:
            raise PreDispatchError('Local execution cache full') from exc
        except UnsupportedQueueSource as exc:
            raise PermanentPreDispatchError('unsupported_source') from exc

    async def steer(self, query):
        return await self.ap.ctrl.try_route_durable_steering(query, verify_owner=self.transport.owner.check)

    async def execute(self, query):
        return await self.ap.ctrl.execute_durable(query, verify_owner=self.transport.owner.check)

    async def complete(self, query, status: DeliveryStatus):
        await self.remove_query(query)
        if status is DeliveryStatus.UNKNOWN and '_cli_run_status' in query.variables:
            query.variables['_cli_run_status'] = 'unknown'
        completion = getattr(query, '_completion_event', None)
        if completion is not None:
            completion.set()


def build_pipeline_pool(ap, **kwargs):
    """Kafka is the default. Legacy memory mode requires explicit opt-in."""
    config = ap.instance_config.data.get('pipeline_queue', {})
    backend = os.environ.get('LANGBOT_PIPELINE_QUEUE_BACKEND', config.get('backend', 'kafka'))
    if backend == 'memory':
        ap.logger.warning('Explicit legacy memory pipeline queue configured; requests are not durable')
        return QueryPool(**kwargs)
    if backend != 'kafka':
        raise ValueError(f'Unknown pipeline queue backend: {backend}')
    return KafkaQueryPool(
        ap,
        KafkaQueueConfig(
            bootstrap_servers=os.environ.get(
                'LANGBOT_KAFKA_BOOTSTRAP_SERVERS', config.get('bootstrap_servers', 'localhost:9092')
            ),
            topic=os.environ.get('LANGBOT_KAFKA_PIPELINE_TOPIC', config.get('topic', 'langbot.pipeline.v1')),
            dead_letter_topic=os.environ.get(
                'LANGBOT_KAFKA_DLQ_TOPIC', config.get('dead_letter_topic', 'langbot.pipeline.dlq.v1')
            ),
            group_id=os.environ.get('LANGBOT_KAFKA_GROUP_ID', config.get('group_id', 'langbot.pipeline.v1')),
            max_inflight=int(config.get('max_inflight', 32)),
            max_inflight_per_workspace=(
                int(config['max_inflight_per_workspace'])
                if config.get('max_inflight_per_workspace') is not None
                else None
            ),
            client_options=config.get('client_options', {}),
        ),
        admission_topic=os.environ.get('LANGBOT_KAFKA_ADMISSION_TOPIC', config.get('admission_topic')),
        **kwargs,
    )
