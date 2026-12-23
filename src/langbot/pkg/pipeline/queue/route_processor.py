"""Durable admission before the ordered execution topic.

The route decision is durable before forwarding. A lost publish ACK can cause a
duplicate execution record, but the independent execution ledger deduplicates it.
Steering side effects are never retried when their outcome is ambiguous.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from .envelope import QueueEnvelope
from .ledger import DeliveryStatus
from .route_ledger import RouteConflict, RouteLedger, RouteStatus


class DurableAdmissionRouter:
    def __init__(
        self,
        ledger: RouteLedger,
        rebuild: Callable[[QueueEnvelope], Awaitable[object]],
        steer: Callable[[object], Awaitable[bool]],
        forward: Callable[[QueueEnvelope], Awaitable[None]],
        complete: Callable[[object, DeliveryStatus], Awaitable[None]],
    ):
        self.ledger = ledger
        self.rebuild = rebuild
        self.steer = steer
        self.forward = forward
        self.complete = complete

    async def __call__(self, envelope: QueueEnvelope) -> str | None:
        # Source/placement failures before claim are safe pre-dispatch failures.
        query = await self.rebuild(envelope)
        try:
            claim = await self.ledger.claim(envelope)
        except RouteConflict:
            await self.complete(query, DeliveryStatus.UNKNOWN)
            return 'route_payload_conflict'

        if not claim.acquired:
            if claim.status is RouteStatus.FORWARD:
                # The prior forward may or may not have reached Kafka; immutable
                # duplicate execution records are safe thanks to the execution ledger.
                await self.forward(envelope)
                return None
            if claim.status is RouteStatus.STEERED:
                await self.complete(query, DeliveryStatus.SUCCEEDED)
                return None
            await self.complete(query, DeliveryStatus.UNKNOWN)
            return 'interrupted_route'

        assert claim.owner is not None
        try:
            steered = await self.steer(query)
        except asyncio.CancelledError:
            try:
                await self.ledger.finish(envelope, claim.owner, RouteStatus.UNKNOWN, reason='routing_cancelled')
                await self.complete(query, DeliveryStatus.UNKNOWN)
            finally:
                raise
        except Exception:
            await self.ledger.finish(envelope, claim.owner, RouteStatus.UNKNOWN, reason='routing_exception')
            await self.complete(query, DeliveryStatus.UNKNOWN)
            return 'routing_exception'

        if steered:
            await self.ledger.finish(envelope, claim.owner, RouteStatus.STEERED)
            await self.complete(query, DeliveryStatus.SUCCEEDED)
        else:
            await self.ledger.finish(envelope, claim.owner, RouteStatus.FORWARD)
            # Offset remains uncommitted if this send fails. Retry reads FORWARD.
            await self.forward(envelope)
        return None
