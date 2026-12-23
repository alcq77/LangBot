"""Tenant-scoped admission routing receipts. Ambiguous steering is not replayed."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
import uuid

import sqlalchemy as sa

from ...entity.persistence.pipeline_route import PipelineRouteReceipt
from ...persistence.dialect import upsert_insert
from .envelope import QueueEnvelope


class RouteStatus(StrEnum):
    ROUTING = 'routing'
    FORWARD = 'forward'
    STEERED = 'steered'
    UNKNOWN = 'unknown'


class RouteConflict(ValueError):
    """An existing identity is attached to a different immutable payload."""


class RouteOwnershipLost(RuntimeError):
    """A different owner has fenced this delivery."""


@dataclass(frozen=True)
class RouteClaim:
    owner: str | None
    status: RouteStatus

    @property
    def acquired(self) -> bool:
        return self.owner is not None


class RouteLedger:
    def __init__(self, persistence):
        self.persistence = persistence

    def _identity(self, envelope: QueueEnvelope) -> dict:
        scope = envelope.scope
        return dict(
            workspace_uuid=scope.workspace_uuid,
            instance_uuid=scope.instance_uuid,
            placement_generation=scope.placement_generation,
            query_uuid=scope.query_uuid,
        )

    async def claim(self, envelope: QueueEnvelope) -> RouteClaim:
        table = PipelineRouteReceipt.__table__
        identity = self._identity(envelope)
        owner = str(uuid.uuid4())
        digest = envelope.digest
        async with self.persistence.tenant_write_uow(envelope.scope.workspace_uuid, operation='pipeline_route') as uow:
            statement = (
                upsert_insert(uow, table)
                .values(**identity, payload_digest=digest, owner=owner, status=RouteStatus.ROUTING)
                .on_conflict_do_nothing(index_elements=list(identity))
                .returning(table.c.owner)
            )
            inserted = (await uow.execute(statement)).scalar_one_or_none()
            if inserted is not None:
                return RouteClaim(owner, RouteStatus.ROUTING)
            predicates = [table.c[key] == value for key, value in identity.items()]
            row = (await uow.execute(sa.select(table).where(*predicates))).mappings().one()
            if row['payload_digest'] != digest:
                raise RouteConflict('Queue query identity reused with different payload')
            status = RouteStatus(row['status'])
            if status is RouteStatus.ROUTING:
                # The prior owner may have issued irreversible external effects.
                # Fence its receipt, never automatically execute the request again.
                result = await uow.execute(
                    sa.update(table)
                    .where(*predicates, table.c.owner == row['owner'], table.c.status == RouteStatus.ROUTING)
                    .values(status=RouteStatus.UNKNOWN, reason='interrupted_routing', updated_at=sa.func.now())
                    .returning(table.c.status)
                )
                terminal = result.scalar_one_or_none()
                if terminal is None:
                    terminal = (await uow.execute(sa.select(table.c.status).where(*predicates))).scalar_one()
                status = RouteStatus(terminal)
            return RouteClaim(None, status)

    async def finish(self, envelope: QueueEnvelope, owner: str, status: RouteStatus, *, reason: str | None = None):
        if status is RouteStatus.ROUTING:
            raise ValueError('A finished route must have a terminal status')
        table = PipelineRouteReceipt.__table__
        predicates = [table.c[key] == value for key, value in self._identity(envelope).items()]
        async with self.persistence.tenant_write_uow(envelope.scope.workspace_uuid, operation='pipeline_route') as uow:
            result = await uow.execute(
                sa.update(table)
                .where(
                    *predicates,
                    table.c.owner == owner,
                    table.c.payload_digest == envelope.digest,
                    table.c.status == RouteStatus.ROUTING,
                )
                .values(status=status, reason=reason, updated_at=sa.func.now())
                .returning(table.c.status)
            )
            if result.scalar_one_or_none() is None:
                raise RouteOwnershipLost('Route is no longer owned by this admission')
