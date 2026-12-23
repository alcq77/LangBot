"""插件设置的租户级数据访问与 SDK 响应投影。"""

from __future__ import annotations

import hashlib
import uuid

import sqlalchemy
from langbot_plugin.entities.io.context import InstallationBinding

from ..entity.persistence import plugin as persistence_plugin
from ..persistence.repositories.resource_admission import lock_resource_bucket, require_capacity
from .config_coercion import coerce_plugin_config


class PluginSettingsRepository:
    """只负责配置行；调用方提供可信 Workspace 和既定配额。"""

    def __init__(self, persistence_mgr):
        self.persistence = persistence_mgr

    @staticmethod
    def _scope(statement, workspace_uuid: str, plugin_author: str, plugin_name: str):
        return (
            statement.where(persistence_plugin.PluginSetting.workspace_uuid == workspace_uuid)
            .where(persistence_plugin.PluginSetting.plugin_author == plugin_author)
            .where(persistence_plugin.PluginSetting.plugin_name == plugin_name)
        )

    async def get(self, workspace_uuid: str, plugin_author: str, plugin_name: str):
        result = await self.persistence.execute_async(
            self._scope(sqlalchemy.select(persistence_plugin.PluginSetting), workspace_uuid, plugin_author, plugin_name)
        )
        return result.first()

    async def update(self, workspace_uuid: str, plugin_author: str, plugin_name: str, **values):
        await self.persistence.execute_async(
            self._scope(
                sqlalchemy.update(persistence_plugin.PluginSetting), workspace_uuid, plugin_author, plugin_name
            ).values(**values)
        )

    async def delete(self, workspace_uuid: str, plugin_author: str, plugin_name: str):
        await self.persistence.execute_async(
            self._scope(sqlalchemy.delete(persistence_plugin.PluginSetting), workspace_uuid, plugin_author, plugin_name)
        )

    async def create_legacy(self, workspace_uuid: str, quota, **values) -> None:
        statement = sqlalchemy.insert(persistence_plugin.PluginSetting).values(workspace_uuid=workspace_uuid, **values)
        if quota.limit < 0:
            await self.persistence.execute_async(statement)
            return
        async with self.persistence.tenant_write_uow(workspace_uuid, operation='resource.admission') as uow:
            await lock_resource_bucket(self.persistence, uow, workspace_uuid, quota)
            if await self.get(workspace_uuid, values['plugin_author'], values['plugin_name']) is not None:
                return
            await require_capacity(uow, workspace_uuid, quota)
            await self.persistence.execute_async(statement)


def require_setting_binding(setting, action_context: InstallationBinding) -> None:
    if setting is None:
        raise ValueError('Plugin installation setting was not found')
    if (
        setting.installation_uuid != action_context.installation_uuid
        or setting.runtime_revision != action_context.runtime_revision
        or setting.artifact_digest != action_context.artifact_digest
    ):
        raise ValueError('Plugin installation binding does not match the active setting')


def legacy_installation_identity(plugin_author: str, plugin_name: str) -> dict:
    return {
        'installation_uuid': str(uuid.uuid4()),
        'artifact_digest': hashlib.sha256(f'local:{plugin_author}/{plugin_name}'.encode()).hexdigest(),
    }


def settings_payload(setting) -> dict:
    """Project the SDK response without writing coerced values back to the row."""
    if setting is None:
        return {
            'enabled': True,
            'priority': 0,
            'plugin_config': {},
            'install_source': 'local',
            'install_info': {},
            'installation_uuid': None,
            'runtime_revision': None,
            'artifact_digest': None,
        }
    install_info = setting.install_info if isinstance(setting.install_info, dict) else {}
    return {
        'enabled': setting.enabled,
        'priority': setting.priority,
        'plugin_config': coerce_plugin_config(setting.config, install_info.get('_manifest')),
        'install_source': setting.install_source,
        'install_info': setting.install_info,
        'installation_uuid': setting.installation_uuid,
        'runtime_revision': setting.runtime_revision,
        'artifact_digest': setting.artifact_digest,
    }
