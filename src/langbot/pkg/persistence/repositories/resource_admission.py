"""Atomic, tenant-scoped resource quota admission.

The persisted row is a locking anchor, not a counter: actual resource tables
remain the source of truth after creation, rollback, deletion and restore.
"""

from contextlib import asynccontextmanager
from dataclasses import dataclass

import sqlalchemy as sa

from ...entity.persistence.bot import Bot
from ...entity.persistence.mcp import MCPServer
from ...entity.persistence.plugin import PluginSetting
from ...entity.persistence.pipeline import LegacyPipeline
from ...entity.persistence.rag import KnowledgeBase
from ...entity.persistence.resource_admission import WorkspaceResourceAdmission
from ...entity.persistence.workflow import Workflow
from ..dialect import upsert_insert

_BUCKET_TABLES = {
    'bots': (Bot.__table__,),
    'processors': (LegacyPipeline.__table__, Workflow.__table__),
    'pipelines': (LegacyPipeline.__table__,),
    'workflows': (Workflow.__table__,),
    'knowledge_bases': (KnowledgeBase.__table__,),
    'extensions': (MCPServer.__table__, PluginSetting.__table__),
}


@dataclass(frozen=True)
class ResourceQuota:
    bucket: str
    limit: int

    def __post_init__(self):
        if self.bucket not in _BUCKET_TABLES:
            raise ValueError('Unsupported resource quota bucket')
        if not isinstance(self.limit, int) or isinstance(self.limit, bool):
            raise ValueError('Resource limit must be an integer')


class ResourceQuotaExceeded(ValueError):
    def __init__(self, quota: ResourceQuota):
        self.quota = quota
        name = quota.bucket.replace('_', ' ')
        super().__init__(f'Maximum number of {name} ({quota.limit}) reached')


async def count_resources(uow, workspace_uuid: str, bucket: str) -> int:
    """Count owned rows without loading or serializing any resource payload."""
    total = 0
    for table in _BUCKET_TABLES[bucket]:
        statement = sa.select(sa.func.count()).select_from(table).where(table.c.workspace_uuid == workspace_uuid)
        if table is PluginSetting.__table__:
            # A tombstoned installation is inactive and restoration consumes an
            # extension slot again. Count matches the restore owner's policy.
            statement = statement.where(table.c.tombstoned_at.is_(None))
        total += (await uow.execute(statement)).scalar_one()
    return total


async def lock_resource_bucket(persistence, uow, workspace_uuid: str, quota: ResourceQuota):
    """Lock a finite bucket before reading/updating any admission state."""
    if quota.limit < 0:
        return
    anchor = WorkspaceResourceAdmission.__table__
    await uow.execute(
        upsert_insert(persistence, anchor)
        .values(workspace_uuid=workspace_uuid, bucket=quota.bucket)
        .on_conflict_do_nothing(index_elements=[anchor.c.workspace_uuid, anchor.c.bucket])
    )
    (
        await uow.execute(
            sa.select(anchor.c.workspace_uuid)
            .where(anchor.c.workspace_uuid == workspace_uuid, anchor.c.bucket == quota.bucket)
            .with_for_update()
        )
    ).scalar_one()


async def require_capacity(uow, workspace_uuid: str, quota: ResourceQuota, *, additional: int = 1):
    if additional < 0:
        raise ValueError('Additional quota consumption cannot be negative')
    if (
        quota.limit >= 0
        and additional
        and await count_resources(uow, workspace_uuid, quota.bucket) + additional > quota.limit
    ):
        raise ResourceQuotaExceeded(quota)


@asynccontextmanager
async def admit_resource(persistence, workspace_uuid: str, quota: ResourceQuota):
    """Own a short transaction covering the final count and resource insert.

    PostgreSQL serializes competing admissions for this Workspace/bucket using
    a row lock, not a global application lock. SQLite acquires the writer via
    UPSERT *before* counting, so competing connections cannot perform an
    unprotected read-check-write. Callers must not perform external I/O here.
    """
    if quota.limit < 0:
        yield
        return
    async with persistence.tenant_write_uow(workspace_uuid, operation='resource.admission') as uow:
        await lock_resource_bucket(persistence, uow, workspace_uuid, quota)
        await require_capacity(uow, workspace_uuid, quota)
        yield
