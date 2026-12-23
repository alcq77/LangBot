"""插件设置仓储的真实 SQLite 数据边界。"""

import asyncio

import pytest

from langbot.pkg.persistence.repositories.resource_admission import ResourceQuota, ResourceQuotaExceeded
from langbot.pkg.plugin.settings_repository import (
    PluginSettingsRepository,
    legacy_installation_identity,
    settings_payload,
)
from tests.unit_tests.persistence.test_resource_admission import manager  # noqa: F401


@pytest.mark.asyncio
async def test_plugin_settings_repo_scoped_create_update_delete_and_quota(manager):  # noqa: F811
    repo = PluginSettingsRepository(manager)
    quota = ResourceQuota('extensions', 1)

    async def create(scope, name):
        await repo.create_legacy(
            scope,
            quota,
            plugin_author='author',
            plugin_name=name,
            **legacy_installation_identity('author', name),
            config={'workspace': scope},
        )

    # A duplicate concurrent creation is idempotent at the finite quota.
    await asyncio.gather(create('workspace-a', 'same'), create('workspace-a', 'same'))
    await create('workspace-b', 'same')
    with pytest.raises(ResourceQuotaExceeded):
        await create('workspace-b', 'second')
    async with manager.tenant_scope('workspace-a'):
        row = await repo.get('workspace-a', 'author', 'same')
        projected = settings_payload(row)
        assert projected['plugin_config'] == {'workspace': 'workspace-a'}
        assert len(projected['artifact_digest']) == 64
        await repo.update('workspace-a', 'author', 'same', config={'updated': True})
        assert settings_payload(await repo.get('workspace-a', 'author', 'same'))['plugin_config'] == {'updated': True}
        await repo.delete('workspace-a', 'author', 'same')
        assert await repo.get('workspace-a', 'author', 'same') is None
    async with manager.tenant_scope('workspace-b'):
        assert settings_payload(await repo.get('workspace-b', 'author', 'same'))['plugin_config'] == {
            'workspace': 'workspace-b'
        }
    await create('workspace-a', 'replacement')
