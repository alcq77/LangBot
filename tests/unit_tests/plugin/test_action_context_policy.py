"""独立验证协议上下文策略，不构造 RuntimeConnectionHandler。"""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import sqlalchemy as sa
from langbot_plugin.entities.io.actions.enums import CommonAction, RuntimeToLangBotAction
from langbot_plugin.entities.io.context import ActionContext, InstallationBinding

from langbot.pkg.entity.persistence.plugin import PluginSetting
from langbot.pkg.api.http.service.tenant import scope_statement
from langbot.pkg.persistence.tenant_uow import PersistenceScope, CrossScopeTransactionError
from langbot.pkg.plugin.action_context_policy import (
    allow_legacy_oss_context,
    validate_inbound_context,
    scrub_action_payload,
    require_active_context,
    tenant_action_scope,
    execution_context,
)
from tests.unit_tests.persistence.test_resource_admission import manager, seed_resource  # noqa: F401


def test_wire_context_and_payload_policy():
    legacy = ActionContext(instance_uuid='i', workspace_uuid='workspace-a', placement_generation=1)
    binding = InstallationBinding(
        instance_uuid='i',
        workspace_uuid='workspace-a',
        placement_generation=1,
        installation_uuid='00000000-0000-4000-8000-000000000001',
        runtime_revision=1,
        artifact_digest='a' * 64,
    )

    def legacy_ok(action, context):
        return allow_legacy_oss_context('oss', action, context)

    def cloud_ok(action, context):
        return allow_legacy_oss_context('cloud', action, context)

    assert validate_inbound_context(CommonAction.PING.value, None, legacy_ok) is None
    with pytest.raises(ValueError, match='PING'):
        validate_inbound_context(CommonAction.PING.value, binding, legacy_ok)
    action = RuntimeToLangBotAction.GET_PLUGIN_SETTINGS.value
    assert validate_inbound_context(action, legacy, legacy_ok) is legacy
    with pytest.raises(ValueError, match='complete InstallationBinding'):
        validate_inbound_context(action, legacy, cloud_ok)
    assert validate_inbound_context(action, binding, cloud_ok) is binding
    data = {
        'workspace_uuid': 'forged',
        'installation_uuid': 'forged',
        'run_id': 'r',
        'caller_plugin_identity': 'caller',
        'payload': 'ok',
    }
    assert scrub_action_payload(data, execution_operation=True) == {'payload': 'ok'}
    assert scrub_action_payload(data) == {'run_id': 'r', 'caller_plugin_identity': 'caller', 'payload': 'ok'}
    assert data['workspace_uuid'] == 'forged'
    ctx = execution_context(binding)
    assert (ctx.workspace_uuid, ctx.instance_uuid, ctx.placement_generation) == ('workspace-a', 'i', 1)


@pytest.mark.asyncio
async def test_active_generation_and_actual_tenant_scope(manager):  # noqa: F811
    context = ActionContext(instance_uuid='i', workspace_uuid='workspace-a', placement_generation=1)
    service = SimpleNamespace(get_execution_binding=AsyncMock(return_value=context))
    await require_active_context(service, context)
    service.get_execution_binding.assert_awaited_once_with('workspace-a', expected_generation=1)
    service.get_execution_binding.return_value = context.model_copy(update={'placement_generation': 2})
    with pytest.raises(ValueError, match='stale'):
        await require_active_context(service, context)
    await seed_resource(manager, 'workspace-a', 'extensions', 1)
    await seed_resource(manager, 'workspace-b', 'extensions', 2)
    async with tenant_action_scope(manager, context):
        assert manager.current_scope() == PersistenceScope.workspace('workspace-a')
        assert manager.current_session() is None
        # SQLite has no database row-level policies. Its repository contract
        # uses an explicit Workspace predicate in addition to the active scope.
        result = await manager.execute_async(
            scope_statement(sa.select(PluginSetting.workspace_uuid), PluginSetting, execution_context(context))
        )
        assert result.scalars().all() == ['workspace-a']
        with pytest.raises(CrossScopeTransactionError):
            async with manager.tenant_scope('workspace-b'):
                pytest.fail('A nested request must not change the active Workspace')
    assert manager.current_scope() is None
