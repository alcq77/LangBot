"""Independent resource maintenance lifecycle and tenant-isolation tests."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from langbot.pkg.core.resource_maintenance import MaintenancePlan, ResourceMaintenance


@pytest.mark.asyncio
async def test_one_cycle_discovers_once_and_isolates_workspace_errors():
    bindings = [
        SimpleNamespace(instance_uuid='i', workspace_uuid=scope, placement_generation=generation)
        for scope, generation in [('a', 3), ('b', 4)]
    ]
    ap = SimpleNamespace(
        workspace_service=SimpleNamespace(list_active_execution_bindings=AsyncMock(return_value=bindings)),
        monitoring_service=SimpleNamespace(
            cleanup_expired_records=AsyncMock(side_effect=[RuntimeError('failed A'), {'rows': 1}])
        ),
        workspace_settings_service=SimpleNamespace(prune=AsyncMock(return_value={'expired': 0, 'trimmed': 0})),
        workspace_collaboration_service=SimpleNamespace(cleanup_expired_invitations=AsyncMock()),
        logger=Mock(),
    )
    maintenance = ResourceMaintenance(ap, MaintenancePlan({'monitoring': 1, 'invitations': 1}, 7, 20))
    await maintenance.run_once({'monitoring', 'operation_logs', 'invitations'})
    ap.workspace_service.list_active_execution_bindings.assert_awaited_once()
    contexts = [call.args[0] for call in ap.monitoring_service.cleanup_expired_records.await_args_list]
    assert [(ctx.workspace_uuid, ctx.placement_generation) for ctx in contexts] == [('a', 3), ('b', 4)]
    assert all(
        call.args[1:] == (7,) and call.kwargs == {'batch_size': 20}
        for call in ap.monitoring_service.cleanup_expired_records.await_args_list
    )
    assert [call.args[0] for call in ap.workspace_settings_service.prune.await_args_list] == ['a', 'b']
    ap.workspace_collaboration_service.cleanup_expired_invitations.assert_awaited_once_with(active_bindings=bindings)
    ap.logger.warning.assert_called_once()


@pytest.mark.asyncio
async def test_cancellation_propagates_without_discovering_or_executing_other_tenants():
    ap = SimpleNamespace(
        workspace_service=SimpleNamespace(list_active_execution_bindings=AsyncMock(side_effect=asyncio.CancelledError)),
        logger=Mock(),
    )
    maintenance = ResourceMaintenance(ap, MaintenancePlan({'monitoring': 1}, 7, 20))
    with pytest.raises(asyncio.CancelledError):
        await maintenance.run_once({'monitoring'})
    ap.logger.warning.assert_not_called()


def test_plan_construction_uses_injected_services_and_cloud_monitoring_default():
    members = object()
    ap = SimpleNamespace(
        instance_config=SimpleNamespace(data={'monitoring': {'auto_cleanup': {'enabled': False}}}),
        deployment=SimpleNamespace(mode='cloud'),
        persistence_mgr=object(),
        maintenance_service=None,
        workspace_settings_service=object(),
        workspace_collaboration_service=object(),
        workflow_service=object(),
        box_service=SimpleNamespace(enabled=True),
        user_service=SimpleNamespace(_space_dedicated_members=lambda: members),
        _get_positive_int_config=lambda value, **_: int(value),
        _get_positive_float_config=lambda value, **_: float(value),
    )
    maintenance = ResourceMaintenance.from_app(ap)
    assert maintenance.dedicated_members is members
    assert set(maintenance.plan.intervals) == {
        'scheduled_runs',
        'monitoring',
        'invitations',
        'operation_logs',
        'assistant_records',
        'workflow_runs',
        'assistant_sandbox',
        'dedicated_members',
    }
    assert maintenance.plan.intervals['dedicated_members'] == 600
    assert (maintenance.plan.retention_days, maintenance.plan.delete_batch_size) == (30, 1000)
