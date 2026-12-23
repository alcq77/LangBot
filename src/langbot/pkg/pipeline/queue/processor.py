"""Bind the transport to durable business execution receipts."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from .envelope import QueueEnvelope
from .ledger import DeliveryConflict, DeliveryLedger, DeliveryStatus


class DurableQueueProcessor:
    def __init__(
        self,
        ledger: DeliveryLedger,
        rebuild: Callable[[QueueEnvelope], Awaitable[object]],
        execute: Callable[[object], Awaitable[DeliveryStatus]],
        complete: Callable[[object, DeliveryStatus], Awaitable[None]] | None = None,
    ):
        self.ledger = ledger
        self.rebuild = rebuild
        self.execute = execute
        self.complete = complete

    async def __call__(self, envelope: QueueEnvelope) -> str | None:
        # Rebuild/validate active placement before claiming irreversible work.
        query = await self.rebuild(envelope)
        try:
            claim = await self.ledger.claim(envelope)
        except DeliveryConflict:
            if self.complete:
                await self.complete(query, DeliveryStatus.UNKNOWN)
            return 'payload_conflict'
        if not claim.acquired:
            if self.complete:
                await self.complete(query, claim.status)
            return 'interrupted_execution' if claim.status is DeliveryStatus.UNKNOWN else None
        assert claim.owner is not None
        try:
            status = await self.execute(query)
            if status is DeliveryStatus.RUNNING:
                raise RuntimeError('Execution returned a nonterminal status')
        except asyncio.CancelledError:
            # Cancellation might have happened after an external effect. Persist unknown if possible.
            # Even if the database fails, the existing running receipt fences redelivery.
            try:
                await self.ledger.finish(envelope, claim.owner, DeliveryStatus.UNKNOWN, reason='cancelled_execution')
                if self.complete:
                    await self.complete(query, DeliveryStatus.UNKNOWN)
            finally:
                raise
        except Exception:
            await self.ledger.finish(envelope, claim.owner, DeliveryStatus.UNKNOWN, reason='execution_exception')
            if self.complete:
                await self.complete(query, DeliveryStatus.UNKNOWN)
            return 'execution_exception'
        await self.ledger.finish(envelope, claim.owner, status)
        if self.complete:
            await self.complete(query, status)
        if status is DeliveryStatus.UNKNOWN:
            return 'unknown_execution'
        return None
