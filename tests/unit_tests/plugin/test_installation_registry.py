"""安装身份仓储可脱离 RuntimeConnectionHandler 独立验证。"""

import pytest
import sqlalchemy as sa
from langbot_plugin.entities.io.context import ActionContext, InstallationBinding

from langbot.pkg.entity.persistence.plugin import PluginSetting
from langbot.pkg.plugin.installation_registry import InstallationRegistry
from tests.unit_tests.persistence.test_resource_admission import manager  # noqa: F401


@pytest.mark.asyncio
async def test_registry_resolves_persisted_identity_and_preserves_tenant_revision_fence(manager):  # noqa: F811
    registry = InstallationRegistry()
    installation = '00000000-0000-4000-8000-000000000001'
    async with manager.tenant_uow('workspace-a') as uow:
        await uow.execute(
            sa.insert(PluginSetting).values(
                workspace_uuid='workspace-a',
                plugin_author='author',
                plugin_name='plugin',
                installation_uuid=installation,
                runtime_revision=1,
                artifact_digest='a' * 64,
            )
        )
    binding = InstallationBinding(
        instance_uuid='i',
        workspace_uuid='workspace-a',
        placement_generation=1,
        installation_uuid=installation,
        runtime_revision=1,
        artifact_digest='a' * 64,
    )
    async with manager.tenant_scope('workspace-a'):
        identity = await registry.resolve(manager, binding)
        assert identity.plugin_name == 'plugin'
        assert await registry.resolve(None, binding) == identity
        assert registry.has_installation_binding(binding, plugin_author='author', plugin_name='plugin')
        assert not registry.has_installation_binding(binding, plugin_author='wrong', plugin_name='plugin')
        with pytest.raises(ValueError, match='stale'):
            await registry.resolve(manager, binding.model_copy(update={'runtime_revision': 2}))
    stale = binding.model_copy(update={'workspace_uuid': 'workspace-b'})
    with pytest.raises(ValueError, match='cannot move'):
        registry.register_installation_binding(stale, plugin_author='author', plugin_name='plugin')
    registry.unregister_installation_binding(stale)
    assert registry.has_installation_binding(binding, plugin_author='author', plugin_name='plugin')
    registry.unregister_installation_binding(binding)
    async with manager.tenant_scope('workspace-b'):
        with pytest.raises(ValueError, match='not registered'):
            await registry.resolve(manager, stale)
    async with manager.tenant_scope('workspace-a'):
        legacy = ActionContext(
            instance_uuid='i', workspace_uuid='workspace-a', placement_generation=1, installation_uuid=installation
        )
        assert await registry.resolve_legacy(manager, legacy) == identity
        assert not registry.entries
