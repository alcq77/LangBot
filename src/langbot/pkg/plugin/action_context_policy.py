"""Runtime 协议上下文策略：可信绑定、旧版兼容、载荷清理与租户边界。"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, Callable

from langbot_plugin.entities.io.context import ActionContext, InstallationBinding
from langbot_plugin.entities.io.actions.enums import CommonAction, RuntimeToLangBotAction

from ..api.http.context import ExecutionContext
from .installation_registry import PluginInstallationIdentity


UNTRUSTED_SCOPE_FIELDS = frozenset(
    {
        'context',
        'action_context',
        'instance_uuid',
        'workspace_uuid',
        'placement_generation',
        'installation_uuid',
        'runtime_revision',
        'artifact_digest',
        '_permission_tool_source',
    }
)

# Protocol actions that carry no plugin capability. Stream acknowledgements and
# cancellations are bound by the SDK to the caller's own in-flight action, so
# the installation grants of the original action already apply.
RUNTIME_SCOPED_ACTIONS = frozenset(
    {
        CommonAction.FILE_CHUNK.value,
        CommonAction.STREAM_ACK.value,
        CommonAction.CANCEL_ACTION.value,
        RuntimeToLangBotAction.INITIALIZE_PLUGIN_SETTINGS.value,
        RuntimeToLangBotAction.GET_PLUGIN_SETTINGS.value,
    }
)


def allow_legacy_oss_context(deployment_mode: str, action: str, action_context: ActionContext | None) -> bool:
    if not (
        deployment_mode == 'oss'
        and isinstance(action_context, ActionContext)
        and not isinstance(action_context, InstallationBinding)
    ):
        return False
    if action in {
        RuntimeToLangBotAction.INITIALIZE_PLUGIN_SETTINGS.value,
        RuntimeToLangBotAction.GET_PLUGIN_SETTINGS.value,
        CommonAction.FILE_CHUNK.value,
    }:
        return True
    return bool(action_context.installation_uuid)


def validate_inbound_context(
    action: str,
    action_context: ActionContext | None,
    allow_legacy: Callable[[str, ActionContext | None], bool],
) -> ActionContext | None:
    if action == CommonAction.PING.value:
        if action_context is not None:
            raise ValueError('PING does not accept an installation binding')
        return None
    if isinstance(action_context, InstallationBinding) or allow_legacy(action, action_context):
        return action_context
    raise ValueError(f'{action} requires a complete InstallationBinding context')


def scrub_action_payload(data: dict[str, Any], *, execution_operation: bool = False) -> dict[str, Any]:
    excluded = UNTRUSTED_SCOPE_FIELDS
    if execution_operation:
        # ExecutionAPI receives these correlations separately, never as operations payload.
        excluded = excluded | {'run_id', 'caller_plugin_identity'}
    return {key: value for key, value in data.items() if key not in excluded}


def execution_context(action_context: ActionContext) -> ExecutionContext:
    return ExecutionContext(
        instance_uuid=action_context.instance_uuid,
        workspace_uuid=action_context.workspace_uuid,
        placement_generation=action_context.placement_generation,
    )


def binary_storage_owner(action_context: ActionContext, identity: PluginInstallationIdentity, owner_type: str) -> str:
    if owner_type == 'workspace':
        return action_context.workspace_uuid
    if owner_type == 'plugin':
        return f'{identity.plugin_author}/{identity.plugin_name}'
    raise ValueError(f'Unsupported binary storage owner_type {owner_type!r}')


async def require_active_context(workspace_service, action_context: ActionContext) -> None:
    if workspace_service is None:
        raise ValueError('Workspace execution service is unavailable')
    binding = await workspace_service.get_execution_binding(
        action_context.workspace_uuid,
        expected_generation=action_context.placement_generation,
    )
    if (
        binding.instance_uuid != action_context.instance_uuid
        or binding.workspace_uuid != action_context.workspace_uuid
        or binding.placement_generation != action_context.placement_generation
    ):
        raise ValueError('Plugin Runtime action uses a stale Workspace execution binding')


@asynccontextmanager
async def tenant_action_scope(persistence_mgr, action_context: ActionContext):
    """Enter scope only, not a DB transaction, across provider/network waits."""
    if persistence_mgr is None:
        yield
        return
    tenant_scope_descriptor = getattr(type(persistence_mgr), 'tenant_scope', None)
    if not callable(tenant_scope_descriptor):
        # Lightweight test doubles and legacy OSS managers have no scope API.
        yield
        return
    async with persistence_mgr.tenant_scope(action_context.workspace_uuid):
        yield
