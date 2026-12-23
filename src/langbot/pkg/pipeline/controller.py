from __future__ import annotations

import asyncio
import copy
import traceback

from ..core import app
from ..core import entities as core_entities
from ..core.task_boundary import create_detached_task
from ..provider.session.sessionmgr import SessionCacheFullError
from ..utils import perf
from ..workspace.errors import WorkspaceError

import langbot_plugin.api.entities.builtin.pipeline.query as pipeline_query
from .binding_guard import ensure_execution_binding_active, execution_binding_scope
from .command_text import command_name_from_chain
from .pool import get_query_execution_context
from .scheduling import SteeringReservation
from .process.command_settings import get_bot_command_settings


class Controller:
    """总控制器"""

    ap: app.Application

    semaphore: asyncio.Semaphore = None
    """请求并发控制信号量"""

    def __init__(self, ap: app.Application):
        self.ap = ap
        concurrency = self.ap.instance_config.data['concurrency']['pipeline']
        self.semaphore = asyncio.Semaphore(concurrency)
        self._probe_limit = max(2, min(8, concurrency))
        self._probe_by_session = {}
        self._probe_attempted = {}
        self._prestart_cleanup = set()
        self._dispatching_sessions = set()

    async def _command_name(self, query: pipeline_query.Query) -> str | None:
        """Return a command name while ignoring non-text platform components."""

        cmd_enable, cmd_prefixes = await get_bot_command_settings(self.ap, query)
        if not cmd_enable:
            return None
        return command_name_from_chain(
            getattr(query, 'message_chain', None),
            sorted(cmd_prefixes, key=len, reverse=True),
        )

    async def _assert_query_execution_active(
        self,
        query: pipeline_query.Query,
    ):
        """Revalidate a queued query immediately before runtime work starts."""

        execution_context = get_query_execution_context(query)
        return await ensure_execution_binding_active(
            self.ap,
            execution_context,
            require_instance_match=True,
            instance_mismatch_message='Queued query instance does not match the active Workspace binding',
            force=True,
        )

    async def _try_claim_steering_before_session_slot(
        self,
        query: pipeline_query.Query,
        *,
        strict: bool = False,
        verify=None,
    ) -> bool:
        """Offer follow-up input to an active Runner before it queues."""

        try:
            pipeline_uuid = query.pipeline_uuid
            if not pipeline_uuid:
                return False
            execution_context = get_query_execution_context(query)
            pipeline = await self.ap.pipeline_mgr.get_pipeline_by_uuid(
                execution_context,
                pipeline_uuid,
            )
            if pipeline is None:
                return False
            query.session = await self.ap.sess_mgr.get_session(query)
            # Same view the stage chain gets: Messaging config with the message
            # policy of the matched route laid over it.
            await self.ap.message_policy_mgr.bind_query(query, pipeline.pipeline_entity.config)
            query.variables['_pipeline_bound_plugins'] = pipeline.bound_plugins
            query.variables['_pipeline_bound_mcp_servers'] = pipeline.bound_mcp_servers
            query.variables['_pipeline_workspace_operations'] = getattr(pipeline, 'workspace_operations', [])
            query.variables['_pipeline_allowed_platform_tools'] = getattr(pipeline, 'allowed_platform_tools', [])
            query.variables['_pipeline_allow_reminders'] = getattr(pipeline, 'allow_reminders', True)
            command = await self._command_name(query)
            if getattr(getattr(query, 'launcher_type', None), 'value', None) == 'group':
                from .resprule.resprule import GroupRespondRuleCheckStage
                from .entities import ResultType

                candidate = copy.copy(query)
                candidate.message_chain = query.message_chain.model_copy(deep=True)
                candidate.variables = dict(query.variables)
                gate = GroupRespondRuleCheckStage(self.ap)
                await gate.initialize(query.pipeline_config)
                result = await gate.process(candidate, 'GroupRespondRuleCheckStage')
                random_key = '_group_response_random_draw'
                if random_key in candidate.variables:
                    query.variables[random_key] = candidate.variables[random_key]
                if result.result_type == ResultType.INTERRUPT:
                    return False
                query = candidate
                command = await self._command_name(query)
            if command:
                # Commands must reach CommandHandler after the active run releases
                # the session slot. They must never become Runner steering input.
                return False
            if verify is not None and not await verify():
                return False
            return await self.ap.agent_run_orchestrator.try_claim_steering_from_query(query)
        except Exception as exc:
            if strict:
                # A steering exception may follow an irreversible effect. The
                # durable admission receipt must mark UNKNOWN, not forward it.
                raise
            self.ap.logger.warning(
                f'Failed to claim query {query.query_id} as steering input: {exc}',
                exc_info=True,
            )
            return False

    async def _process_query(
        self,
        selected_query: pipeline_query.Query,
        *,
        selected_session=None,
        global_slot_reserved: bool = False,
        verify_owner=None,
    ) -> None:
        """Run one selected query and always release its scheduling slot."""

        try:
            queued_context = get_query_execution_context(selected_query)

            async def run_scoped_query() -> None:
                with execution_binding_scope():
                    execution_context = await self._assert_query_execution_active(selected_query)
                    pipeline_uuid = selected_query.pipeline_uuid

                    if pipeline_uuid:
                        pipeline = await self.ap.pipeline_mgr.get_pipeline_by_uuid(
                            execution_context,
                            pipeline_uuid,
                        )
                        if pipeline:
                            if verify_owner is not None:
                                await verify_owner()
                            await pipeline.run(selected_query)
                            object.__setattr__(selected_query, '_durable_pipeline_ran', True)
                        else:
                            self.ap.logger.warning(
                                f'Pipeline {pipeline_uuid} not found for query {selected_query.query_id}, query dropped'
                            )
                    else:
                        self.ap.logger.warning(f'No pipeline_uuid for query {selected_query.query_id}, query dropped')

            tenant_scope = getattr(self.ap.persistence_mgr, 'tenant_scope', None)
            cloud_runtime = getattr(getattr(self.ap.persistence_mgr, 'mode', None), 'value', None) == 'cloud_runtime'
            if cloud_runtime:
                if not callable(tenant_scope):
                    raise RuntimeError('Cloud query processing requires an explicit tenant scope')
                async with tenant_scope(queued_context.workspace_uuid):
                    await run_scoped_query()
            else:
                await run_scoped_query()
        except WorkspaceError as exc:
            self.ap.logger.info(
                f'Dropped query {selected_query.query_id} because its Workspace execution binding is stale: {exc}'
            )
        finally:
            # A query that never reached its Pipeline lane still closes the
            # execution chain it was handed off from.
            self._settle_telemetry_handoff(selected_query, 'Query dropped before its Pipeline ran')
            try:
                try:
                    await self.ap.query_pool.remove_query(selected_query)
                finally:
                    session = selected_session or await self.ap.sess_mgr.get_session(selected_query)
                    async with self.ap.query_pool:
                        try:
                            session._semaphore.release()
                        finally:
                            self.ap.query_pool.condition.notify_all()
            finally:
                if global_slot_reserved:
                    self.semaphore.release()

    async def try_route_durable_steering(self, query, *, verify_owner=None):
        """Use the original busy-session steering logic on the short admission lane."""
        try:
            session = self.ap.sess_mgr.get_scheduling_session(query)
        except SessionCacheFullError:
            return False
        if not session._semaphore.locked():
            return False
        context = get_query_execution_context(query)
        await self._assert_query_execution_active(query)

        async def verify():
            await self._assert_query_execution_active(query)
            if verify_owner is not None:
                await verify_owner()
            return (
                get_query_execution_context(query) == context
                and self.ap.sess_mgr.get_scheduling_session(query) is session
                and session._semaphore.locked()
            )

        tenant_scope = getattr(self.ap.persistence_mgr, 'tenant_scope', None)
        cloud_runtime = getattr(getattr(self.ap.persistence_mgr, 'mode', None), 'value', None) == 'cloud_runtime'
        if cloud_runtime:
            if not callable(tenant_scope):
                raise RuntimeError('Cloud steering requires an explicit tenant scope')
            async with tenant_scope(context.workspace_uuid):
                steered = await self._try_claim_steering_before_session_slot(query, strict=True, verify=verify)
        else:
            steered = await self._try_claim_steering_before_session_slot(query, strict=True, verify=verify)
        if steered:
            self._settle_telemetry_handoff(query, merged=True)
        return steered

    async def execute_durable(self, query, *, verify_owner=None):
        """Run a claimed Kafka delivery with the normal session and global slots."""
        from .queue.ledger import DeliveryStatus

        session = self.ap.sess_mgr.get_scheduling_session(query)
        await session._semaphore.acquire()
        try:
            await self.semaphore.acquire()
        except BaseException:
            session._semaphore.release()
            raise
        # _process_query owns both slots from here, including cancellation.
        await self._process_query(query, selected_session=session, global_slot_reserved=True, verify_owner=verify_owner)
        if not getattr(query, '_durable_pipeline_ran', False):
            return DeliveryStatus.FAILED
        if query.variables.get('_monitoring_has_error'):
            return DeliveryStatus.FAILED
        return DeliveryStatus.SUCCEEDED

    def _settle_telemetry_handoff(self, query, error: str = '', *, merged: bool = False) -> None:
        try:
            from ..telemetry import execution as telemetry_execution

            telemetry_execution.release_handoff(
                self.ap,
                getattr(query, 'variables', None),
                error='' if merged else error,
                merged_into='' if merged else None,
            )
        except Exception:
            pass

    async def _drop_selected_query(self, selected_query, selected_session) -> None:
        """Undo scheduler ownership when work cannot be handed to a task."""

        self._settle_telemetry_handoff(selected_query, 'Query dropped before its Pipeline ran')
        try:
            await self.ap.query_pool.remove_query(selected_query)
        finally:
            async with self.ap.query_pool:
                selected_session._semaphore.release()
                self.ap.query_pool.condition.notify_all()

    @staticmethod
    def _probe_key(query):
        scope = get_query_execution_context(query)
        return scope.instance_uuid, scope.workspace_uuid, scope.placement_generation, scope.query_uuid

    async def _probe_steering(self, reservation: SteeringReservation):
        pool = self.ap.query_pool
        query = reservation.query
        claimed = False
        effect_started = False
        cancelled = False
        uncertain = False

        async def verify():
            nonlocal effect_started
            await self._assert_query_execution_active(query)
            async with pool:
                valid = (
                    pool.steering_reservation_valid_locked(reservation)
                    and self.ap.sess_mgr.get_scheduling_session(query) is reservation.session
                    and reservation.session._semaphore.locked()
                )
                if valid:
                    effect_started = True
                return valid

        try:
            tenant_scope = (
                getattr(self.ap.persistence_mgr, 'tenant_scope', None) if hasattr(self.ap, 'persistence_mgr') else None
            )
            cloud_runtime = (
                getattr(getattr(getattr(self.ap, 'persistence_mgr', None), 'mode', None), 'value', None)
                == 'cloud_runtime'
            )
            if cloud_runtime:
                if not callable(tenant_scope):
                    raise RuntimeError('Cloud steering requires an explicit tenant scope')
                async with tenant_scope(reservation.scope.workspace_uuid):
                    claimed = await self._try_claim_steering_before_session_slot(query, verify=verify, strict=True)
            else:
                claimed = await self._try_claim_steering_before_session_slot(query, verify=verify, strict=True)
        except asyncio.CancelledError:
            cancelled = True
            raise
        except Exception as exc:
            uncertain = effect_started
            self.ap.logger.warning(f'Legacy steering attempt failed: {exc}', exc_info=True)
        finally:
            async with pool:
                if pool.steering_reservation_valid_locked(reservation):
                    if claimed or uncertain or (cancelled and effect_started):
                        self._settle_telemetry_handoff(
                            query, 'Steering interrupted' if cancelled or uncertain else '', merged=claimed
                        )
                        pool.remove_query_locked(query)
                    else:
                        # Try each queued query once per busy interval, not on
                        # unrelated tenant notifications. It remains executable.
                        self._probe_attempted[self._probe_key(query)] = reservation.session_key
                pool.release_steering_locked(reservation)
                current = self._probe_by_session.get(reservation.session_key)
                if current is not None and current[0] is reservation:
                    del self._probe_by_session[reservation.session_key]

    async def _dispatch_reserved(self, query, session):
        """Transfer both slots to a lifecycle task, including pre-start cancellation."""
        started = False
        session_key = getattr(session, '_langbot_session_key', None) or id(session)
        self._dispatching_sessions.add(session_key)

        async def run():
            nonlocal started
            # A reservation alone is not an active turn. Do not probe queued
            # controls until the lifecycle task has actually entered.
            async with self.ap.query_pool:
                self._dispatching_sessions.discard(session_key)
                self.ap.query_pool.condition.notify_all()
            started = True
            await self._process_query(query, selected_session=session, global_slot_reserved=True)

        async def cleanup():
            self._dispatching_sessions.discard(session_key)
            try:
                await self._drop_selected_query(query, session)
            finally:
                self.semaphore.release()

        def finished(task):
            if started:
                return
            # A cancelled TaskWrapper may never enter run() and its finally.
            cleanup_task = create_detached_task(cleanup(), name='pipeline-prestart-cleanup')
            self._prestart_cleanup.add(cleanup_task)
            cleanup_task.add_done_callback(self._prestart_cleanup.discard)

        coro = run()
        try:
            context = get_query_execution_context(query)
            wrapper = self.ap.task_mgr.create_task(
                coro,
                kind='query',
                name=f'query-{query.query_id}',
                scopes=[
                    core_entities.LifecycleControlScope.APPLICATION,
                    core_entities.LifecycleControlScope.PLATFORM,
                ],
                instance_uuid=context.instance_uuid,
                workspace_uuid=context.workspace_uuid,
                placement_generation=context.placement_generation,
            )
            task = getattr(wrapper, 'task', wrapper)
            if isinstance(task, asyncio.Task):
                task.add_done_callback(finished)
        except BaseException:
            coro.close()
            await cleanup()
            raise

    async def consumer(self):
        """Reserve scheduling state synchronously; never await steering I/O under pool lock."""
        pool = self.ap.query_pool
        try:
            while True:
                selected_query = None
                selected_session = None
                try:
                    async with pool:
                        queued_keys = {self._probe_key(q) for q in pool.queries}
                        self._probe_attempted = {
                            key: session_key for key, session_key in self._probe_attempted.items() if key in queued_keys
                        }
                        for query in pool.queries:
                            try:
                                session = self.ap.sess_mgr.get_scheduling_session(query)
                            except SessionCacheFullError:
                                continue
                            scope = get_query_execution_context(query)
                            # The stable session key contains instance/workspace/generation.
                            session_key = getattr(session, '_langbot_session_key', None) or id(session)
                            if session_key in self._probe_by_session:
                                continue
                            if session._semaphore.locked():
                                if session_key in self._dispatching_sessions:
                                    continue
                                if (
                                    len(self._probe_by_session) >= self._probe_limit
                                    or sum(
                                        r.scope.workspace_uuid == scope.workspace_uuid
                                        for r, _ in self._probe_by_session.values()
                                    )
                                    >= max(1, self._probe_limit // 2)
                                    or self._probe_key(query) in self._probe_attempted
                                ):
                                    continue
                                reservation = pool.reserve_steering_locked(query, session)
                                if reservation is not None:
                                    task = create_detached_task(
                                        self._probe_steering(reservation),
                                        name='pipeline-steering-probe',
                                        workspace_uuid=scope.workspace_uuid,
                                    )
                                    self._probe_by_session[session_key] = reservation, task
                                continue
                            if self.semaphore.locked():
                                # Still allow steering probes on busy sessions while
                                # execution capacity is exhausted.
                                continue
                            if (scope.workspace_uuid, scope.query_uuid) in pool.steering_reservations:
                                continue
                            # Semaphore.acquire cannot suspend when locked() is false.
                            # Both checks and acquisitions happen in the same event-loop turn.
                            await session._semaphore.acquire()
                            try:
                                await self.semaphore.acquire()
                            except BaseException:
                                # No execution reservation was committed: keep the
                                # query queued and restore the acquired session slot.
                                session._semaphore.release()
                                pool.condition.notify_all()
                                raise
                            try:
                                pool.mark_query_running_locked(query)
                            except BaseException:
                                self.semaphore.release()
                                session._semaphore.release()
                                raise
                            selected_query, selected_session = query, session
                            self._probe_attempted = {
                                key: attempted_session
                                for key, attempted_session in self._probe_attempted.items()
                                if attempted_session != session_key
                            }
                            self.ap.logger.debug(f'Selected query {query.query_id} for processing')
                            break
                        if selected_query is None:
                            await pool.condition.wait()
                            continue

                    trace_id = getattr(selected_query, '_message_log_trace', None)
                    perf.record('pipeline.queue', getattr(selected_query, '_perf_enqueued', 0), trace_id=trace_id)
                    await self._dispatch_reserved(selected_query, selected_session)
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    self.ap.logger.error(f'控制器循环出错: {e}')
                    self.ap.logger.error(f'Traceback: {traceback.format_exc()}')
                    await asyncio.sleep(1)
        finally:
            remaining = tuple(self._probe_by_session.values())
            for _, task in remaining:
                task.cancel()
            if remaining:
                await asyncio.gather(*(task for _, task in remaining), return_exceptions=True)
                # A task cancelled before entering its coroutine cannot clean up itself.
                async with pool:
                    for reservation, _ in remaining:
                        pool.release_steering_locked(reservation)
                    self._probe_by_session.clear()
            self._probe_attempted.clear()
            if self._prestart_cleanup:
                await asyncio.gather(*self._prestart_cleanup, return_exceptions=True)

    async def run(self):
        """运行控制器"""
        transport = getattr(self.ap.query_pool, 'transport', None)
        if transport is not None:
            while transport.ready:
                await asyncio.sleep(0.2)
            raise RuntimeError('Kafka pipeline consumer stopped')
        else:
            await self.consumer()
