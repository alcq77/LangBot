"""Resolve resource limits at the Workspace service boundary."""

from ....cloud.entitlements import EntitlementSnapshot, EntitlementUnavailableError
from ....persistence.repositories.resource_admission import (
    ResourceQuota,
    ResourceQuotaExceeded,
    admit_resource,
    count_resources,
)

LIMIT_KEYS = {
    'max_bots': 'bots.max',
    'max_pipelines': 'pipelines.max',
    'max_extensions': 'plugins.max',
    'max_knowledge_bases': 'knowledge_bases.max',
}

MEMBER_LIMIT_KEY = 'members.max'


def member_limit(snapshot: EntitlementSnapshot) -> int:
    """Return the member seat limit, or -1 when the plan does not cap members.

    The Cloud control plane treats an absent or non-positive ``members.max``
    as unlimited, so Core mirrors that contract instead of the ``-1`` sentinel
    used by the other resource limits.
    """

    value = snapshot.limits.get(MEMBER_LIMIT_KEY)
    return value if value is not None and value > 0 else -1


def entitlement_limitation(snapshot: EntitlementSnapshot) -> dict[str, int]:
    """Project one entitlement snapshot into the WebUI ``limitation`` shape."""

    limitation = {config_key: snapshot.limit(limit_key) for config_key, limit_key in LIMIT_KEYS.items()}
    limitation['max_members'] = member_limit(snapshot)
    return limitation


async def workspace_limits(ap, workspace_uuid: str, *, minimum_revision: int = 0) -> dict[str, int]:
    if getattr(getattr(ap, 'deployment', None), 'mode', None) != 'cloud':
        return dict(ap.instance_config.data.get('system', {}).get('limitation', {}))
    resolver = getattr(ap, 'entitlement_resolver', None)
    if resolver is None:
        raise EntitlementUnavailableError('Workspace entitlement resolver is unavailable')
    snapshot = await resolver.resolve(workspace_uuid, minimum_revision=minimum_revision)
    return entitlement_limitation(snapshot)


async def resolve_resource_quota(ap, workspace_uuid: str, kind: str) -> ResourceQuota:
    """Resolve the plan before acquiring any DB quota reservation."""
    limitation = await workspace_limits(ap, workspace_uuid)
    if kind in ('pipeline', 'workflow'):
        if getattr(getattr(ap, 'deployment', None), 'mode', None) == 'cloud':
            quota = ResourceQuota('processors', limitation.get('max_pipelines', -1))
        else:
            bucket = 'pipelines' if kind == 'pipeline' else 'workflows'
            quota = ResourceQuota(bucket, limitation.get(f'max_{bucket}', -1))
    elif kind in ('bots', 'knowledge_bases', 'extensions'):
        quota = ResourceQuota(kind, limitation.get(f'max_{kind}', -1))
    else:
        raise ValueError('Unsupported resource admission kind')
    return quota


async def resource_admission(ap, workspace_uuid: str, kind: str):
    """The returned context must surround only final DB creation."""
    quota = await resolve_resource_quota(ap, workspace_uuid, kind)
    return admit_resource(ap.persistence_mgr, workspace_uuid, quota)


async def precheck_resource(ap, workspace_uuid: str, kind: str):
    """Cheap early denial before expensive plugin preparation.

    Not authoritative for admission: caller must still insert under the
    repository's final atomic resource_admission transaction.
    """
    quota = await resolve_resource_quota(ap, workspace_uuid, kind)
    if quota.limit < 0:
        return
    async with ap.persistence_mgr.tenant_uow(workspace_uuid) as uow:
        if await count_resources(uow, workspace_uuid, quota.bucket) >= quota.limit:
            raise ResourceQuotaExceeded(quota)
