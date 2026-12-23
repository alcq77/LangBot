"""安装身份仓储与运行时绑定缓存，不依赖协议处理器或 Application。"""

from __future__ import annotations

from dataclasses import dataclass

import sqlalchemy
from langbot_plugin.entities.io.context import ActionContext, InstallationBinding

from ..entity.persistence import plugin as persistence_plugin


@dataclass(frozen=True, slots=True)
class PluginInstallationIdentity:
    workspace_uuid: str
    plugin_author: str
    plugin_name: str
    installation_uuid: str
    runtime_revision: int
    artifact_digest: str


class InstallationRegistry:
    """管理一个 Runtime 连接的安装绑定，持久数据经注入的租户仓储读取。"""

    def __init__(self):
        self.entries: dict[str, tuple[InstallationBinding, PluginInstallationIdentity]] = {}

    @staticmethod
    async def _read_identity(persistence_mgr, action_context: ActionContext) -> PluginInstallationIdentity:
        result = await persistence_mgr.execute_async(
            sqlalchemy.select(
                persistence_plugin.PluginSetting.plugin_author,
                persistence_plugin.PluginSetting.plugin_name,
                persistence_plugin.PluginSetting.installation_uuid,
                persistence_plugin.PluginSetting.runtime_revision,
                persistence_plugin.PluginSetting.artifact_digest,
            )
            .where(persistence_plugin.PluginSetting.workspace_uuid == action_context.workspace_uuid)
            .where(persistence_plugin.PluginSetting.installation_uuid == action_context.installation_uuid)
        )
        setting = result.first()
        if setting is None:
            raise ValueError('Plugin installation is not registered in this Workspace')
        return PluginInstallationIdentity(
            workspace_uuid=action_context.workspace_uuid,
            plugin_author=setting.plugin_author,
            plugin_name=setting.plugin_name,
            installation_uuid=setting.installation_uuid,
            runtime_revision=setting.runtime_revision,
            artifact_digest=setting.artifact_digest,
        )

    async def resolve(self, persistence_mgr, action_context: InstallationBinding) -> PluginInstallationIdentity:
        cached = self.entries.get(action_context.installation_uuid)
        if cached is not None:
            cached_binding, identity = cached
            if cached_binding != action_context:
                raise ValueError('Plugin installation revision or artifact is stale')
            return identity
        identity = await self._read_identity(persistence_mgr, action_context)
        if (
            identity.runtime_revision != action_context.runtime_revision
            or identity.artifact_digest != action_context.artifact_digest
        ):
            raise ValueError('Plugin installation revision or artifact is stale')
        self.entries[action_context.installation_uuid] = (action_context, identity)
        return identity

    async def resolve_legacy(self, persistence_mgr, action_context: ActionContext) -> PluginInstallationIdentity:
        if not action_context.installation_uuid:
            raise ValueError('Legacy OSS plugin action is missing its installation capability')
        return await self._read_identity(persistence_mgr, action_context)

    def has_installation_binding(self, binding: InstallationBinding, *, plugin_author: str, plugin_name: str) -> bool:
        """Check the inbound fence without publishing a new binding."""
        registered = self.entries.get(binding.installation_uuid)
        return (
            registered is not None
            and registered[0] == binding
            and registered[1].plugin_author == plugin_author
            and registered[1].plugin_name == plugin_name
        )

    def register_installation_binding(
        self,
        binding: InstallationBinding,
        *,
        plugin_author: str,
        plugin_name: str,
    ) -> None:
        """Install Core's current desired-state fence for inbound actions."""

        existing = self.entries.get(binding.installation_uuid)
        if existing is not None:
            existing_binding = existing[0]
            if existing_binding.workspace_uuid != binding.workspace_uuid:
                raise ValueError('Plugin installation cannot move between Workspaces')
            if binding.placement_generation < existing_binding.placement_generation or (
                binding.placement_generation == existing_binding.placement_generation
                and binding.runtime_revision < existing_binding.runtime_revision
            ):
                raise ValueError('Cannot register a stale plugin installation binding')
        self.entries[binding.installation_uuid] = (
            binding,
            PluginInstallationIdentity(
                workspace_uuid=binding.workspace_uuid,
                plugin_author=plugin_author,
                plugin_name=plugin_name,
                installation_uuid=binding.installation_uuid,
                runtime_revision=binding.runtime_revision,
                artifact_digest=binding.artifact_digest,
            ),
        )

    def unregister_installation_binding(self, binding: InstallationBinding) -> None:
        existing = self.entries.get(binding.installation_uuid)
        if existing is not None and existing[0] == binding:
            self.entries.pop(binding.installation_uuid, None)
