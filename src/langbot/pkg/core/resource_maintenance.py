"""周期性空间资源维护：独立于 Application 的启动等待与退出过程。"""

from __future__ import annotations

import asyncio
import datetime
from dataclasses import dataclass

from ..api.http.context import ExecutionContext, PrincipalContext, PrincipalType
from ..persistence.repositories.schedule import SchedulerRepository


@dataclass(frozen=True)
class MaintenancePlan:
    intervals: dict[str, float]
    retention_days: int
    delete_batch_size: int


class ResourceMaintenance:
    """单一调度循环共享 Workspace 发现；每个维护操作使用可信执行上下文。"""

    def __init__(self, ap, plan: MaintenancePlan, dedicated_members=None):
        self.ap = ap
        self.plan = plan
        self.dedicated_members = dedicated_members

    @classmethod
    def from_app(cls, ap) -> ResourceMaintenance:
        monitoring_cfg = ap.instance_config.data.get('monitoring', {})
        auto_cleanup_cfg = monitoring_cfg.get('auto_cleanup', {})
        monitoring_enabled = (
            auto_cleanup_cfg.get('enabled', True) or getattr(getattr(ap, 'deployment', None), 'mode', None) == 'cloud'
        )
        retention_days = ap._get_positive_int_config(
            auto_cleanup_cfg.get('retention_days', 30),
            default=30,
            name='monitoring.auto_cleanup.retention_days',
        )
        delete_batch_size = ap._get_positive_int_config(
            auto_cleanup_cfg.get('delete_batch_size', 1000),
            default=1000,
            name='monitoring.auto_cleanup.delete_batch_size',
        )
        monitoring_interval_seconds = (
            ap._get_positive_float_config(
                auto_cleanup_cfg.get('check_interval_hours', 1),
                default=1,
                name='monitoring.auto_cleanup.check_interval_hours',
            )
            * 3600
        )

        storage_cleanup_cfg = ap.instance_config.data.get('storage', {}).get('cleanup', {})
        storage_enabled = storage_cleanup_cfg.get('enabled', True) and ap.maintenance_service is not None
        storage_interval_seconds = (
            ap._get_positive_float_config(
                storage_cleanup_cfg.get('check_interval_hours', 1),
                default=1,
                name='storage.cleanup.check_interval_hours',
            )
            * 3600
        )

        # Operation-log retention piggybacks on the shared maintenance loop
        # instead of starting another long-lived task, so enabling
        # traceability adds no scheduling cost of its own.
        operation_log_cleanup_cfg = ap.instance_config.data.get('operation_log', {}).get('auto_cleanup', {})
        operation_log_enabled = (
            operation_log_cleanup_cfg.get('enabled', True) and ap.workspace_settings_service is not None
        )
        operation_log_interval_seconds = (
            ap._get_positive_float_config(
                operation_log_cleanup_cfg.get('check_interval_hours', 1),
                default=1,
                name='operation_log.auto_cleanup.check_interval_hours',
            )
            * 3600
        )

        maintenance_intervals: dict[str, float] = {}
        if ap.persistence_mgr is not None:
            maintenance_intervals['scheduled_runs'] = monitoring_interval_seconds
        if monitoring_enabled:
            maintenance_intervals['monitoring'] = monitoring_interval_seconds
        if storage_enabled:
            maintenance_intervals['storage'] = storage_interval_seconds
        if ap.workspace_collaboration_service is not None:
            maintenance_intervals['invitations'] = 3600.0
        if operation_log_enabled:
            maintenance_intervals['operation_logs'] = operation_log_interval_seconds
        if ap.persistence_mgr is not None:
            # Each Workspace sets how long assistant conversations are kept; 0 keeps them.
            maintenance_intervals['assistant_records'] = 3600.0
        if getattr(ap, 'workflow_service', None) is not None:
            # Workflow runs lost with a stopped process would otherwise stay "running".
            maintenance_intervals['workflow_runs'] = 3600.0
        if getattr(ap, 'box_service', None) is not None and getattr(ap.box_service, 'enabled', False):
            # Files of assistant sandboxes nobody used for box.assistant_sandbox_retention_days.
            maintenance_intervals['assistant_sandbox'] = 3600.0
        dedicated_members = None
        if getattr(ap, 'user_service', None) is not None:
            dedicated_members = ap.user_service._space_dedicated_members()
        if dedicated_members is not None:
            # Dedicated Cloud instances re-check Space-managed members so a
            # removal on LangBot Space takes effect without a new login.
            maintenance_intervals['dedicated_members'] = 600.0

        return cls(ap, MaintenancePlan(maintenance_intervals, retention_days, delete_batch_size), dedicated_members)

    async def run(self) -> None:
        """按完成时间计算下次执行，保持原有串行和背压行为。"""
        intervals = self.plan.intervals
        if not intervals:
            return
        loop = asyncio.get_running_loop()
        started_at = loop.time()
        next_due = {name: started_at + interval for name, interval in intervals.items()}
        while True:
            await asyncio.sleep(max(min(next_due.values()) - loop.time(), 0.0))
            observed_at = loop.time()
            due = {name for name, due_at in next_due.items() if due_at <= observed_at}
            if not due:
                continue
            await self.run_once(due)
            completed_at = loop.time()
            for name in due:
                next_due[name] = completed_at + intervals[name]

    async def run_once(self, due: set[str]) -> None:
        """执行已到期任务；不等待时间、不启动任务，供单独验证。"""
        ap = self.ap
        retention_days = self.plan.retention_days
        delete_batch_size = self.plan.delete_batch_size
        dedicated_members = self.dedicated_members
        try:
            bindings = await ap.workspace_service.list_active_execution_bindings()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            ap.logger.warning(f'Resource maintenance Workspace discovery failed: {exc}')
        else:
            for binding in bindings:
                context = ExecutionContext(
                    instance_uuid=binding.instance_uuid,
                    workspace_uuid=binding.workspace_uuid,
                    placement_generation=binding.placement_generation,
                    trigger_principal=PrincipalContext(PrincipalType.SYSTEM),
                )
                if 'monitoring' in due:
                    try:
                        deleted = await ap.monitoring_service.cleanup_expired_records(
                            context,
                            retention_days,
                            batch_size=delete_batch_size,
                        )
                        total_deleted = sum(deleted.values())
                        if total_deleted > 0:
                            ap.logger.info(
                                f'Monitoring auto-cleanup: deleted {total_deleted} expired records '
                                f'for Workspace {context.workspace_uuid} '
                                f'(retention={retention_days}d): {deleted}'
                            )
                    except asyncio.CancelledError:
                        raise
                    except Exception as exc:
                        ap.logger.warning(
                            f'Monitoring auto-cleanup failed for Workspace {context.workspace_uuid}: {exc}'
                        )
                if 'assistant_records' in due:
                    try:
                        from ..api.http.service.assistant_records import shared_records

                        removed = await shared_records(ap).cleanup(context.workspace_uuid)
                        if any(removed.values()):
                            ap.logger.info(
                                f'Assistant record retention for Workspace {context.workspace_uuid}: removed {removed}'
                            )
                    except asyncio.CancelledError:
                        raise
                    except Exception as exc:
                        ap.logger.warning(
                            f'Assistant record retention failed for Workspace {context.workspace_uuid}: {exc}'
                        )
                if 'workflow_runs' in due:
                    try:
                        stale = await ap.workflow_service.fail_stale_runs(context)
                        if stale:
                            ap.logger.warning(
                                f'{stale} workflow runs of Workspace {context.workspace_uuid} '
                                f'stopped with their process; marked as failed'
                            )
                    except asyncio.CancelledError:
                        raise
                    except Exception as exc:
                        ap.logger.warning(f'Workflow run cleanup failed for Workspace {context.workspace_uuid}: {exc}')
                if 'assistant_sandbox' in due:
                    try:
                        from ..box.agent_retention import cleanup_idle_agent_directories

                        await cleanup_idle_agent_directories(ap.box_service, context)
                    except Exception as exc:
                        ap.logger.warning(
                            f'Agent workspace cleanup failed for Workspace {context.workspace_uuid}: {type(exc).__name__}'
                        )
                    try:
                        if await ap.box_service.assistant.cleanup_idle(context):
                            ap.logger.info(
                                f'Assistant sandbox of Workspace {context.workspace_uuid} '
                                f'was idle past its retention; its files were deleted'
                            )
                    except asyncio.CancelledError:
                        raise
                    except Exception as exc:
                        ap.logger.warning(
                            f'Assistant sandbox cleanup failed for Workspace {context.workspace_uuid}: {exc}'
                        )
                if 'scheduled_runs' in due:
                    try:
                        scheduler_repository = SchedulerRepository(ap.persistence_mgr)
                        await scheduler_repository.reconcile_workspace_counter(context.workspace_uuid)
                        removed = await scheduler_repository.cleanup_terminal_runs(
                            context.workspace_uuid,
                            datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=retention_days),
                            batch_size=delete_batch_size,
                        )
                        if removed:
                            ap.logger.info(
                                f'Scheduled task run cleanup for Workspace {context.workspace_uuid}: '
                                f'removed {removed} terminal records'
                            )
                    except asyncio.CancelledError:
                        raise
                    except Exception as exc:
                        ap.logger.warning(
                            f'Scheduled task run cleanup failed for Workspace {context.workspace_uuid}: {exc}'
                        )
                if 'storage' in due:
                    try:
                        deleted = await ap.maintenance_service.cleanup_expired_files(context)
                        total_deleted = sum(deleted.values())
                        if total_deleted > 0:
                            ap.logger.info(
                                f'Storage maintenance for Workspace {context.workspace_uuid}: '
                                f'cleaned expired storage data: {deleted}'
                            )
                    except asyncio.CancelledError:
                        raise
                    except Exception as exc:
                        ap.logger.warning(f'Storage maintenance failed for Workspace {context.workspace_uuid}: {exc}')
                if 'operation_logs' in due:
                    # Retention is per Workspace, so this must run
                    # inside the binding loop; left outside it only
                    # the last discovered Workspace would ever be
                    # pruned while the others grew unbounded.
                    try:
                        report = await ap.workspace_settings_service.prune(
                            context.workspace_uuid,
                        )
                        removed = report['expired'] + report['trimmed']
                        if removed > 0:
                            ap.logger.info(
                                f'Operation log auto-cleanup for Workspace '
                                f'{context.workspace_uuid}: removed {removed} records'
                            )
                    except asyncio.CancelledError:
                        raise
                    except Exception as exc:
                        ap.logger.warning(
                            f'Operation log auto-cleanup failed for Workspace {context.workspace_uuid}: {exc}'
                        )
            if 'dedicated_members' in due and dedicated_members is not None:
                try:
                    removed_members = await dedicated_members.sync_all()
                    if removed_members:
                        ap.logger.info(f'Removed {removed_members} member(s) no longer invited on LangBot Space')
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    ap.logger.warning(f'Space dedicated member sync failed: {exc}')
            if 'invitations' in due:
                try:
                    await ap.workspace_collaboration_service.cleanup_expired_invitations(
                        active_bindings=bindings,
                    )
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    ap.logger.warning(f'Expired Workspace invitation cleanup failed: {exc}')
