"""Versioned, bounded Kafka contract for reconstructing admitted queries."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import typing

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator
from langbot_plugin.api.entities.builtin.pipeline.query import Query
from langbot_plugin.api.entities.builtin.platform import events, message
from langbot_plugin.api.entities.builtin.provider.session import LauncherTypes

from ...api.context import ExecutionContext, PrincipalContext, PrincipalType
from ..pool import get_query_execution_context
from .source import UnsupportedQueueSource as UnsupportedQueueSource
from .source import encode_json_source, decode_json_source

MAX_ENVELOPE_BYTES = 768 * 1024


class QueuePrincipal(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)
    principal_type: PrincipalType
    account_uuid: str | None = None
    actor_account_uuid: str | None = None
    api_key_uuid: str | None = None
    support_session_id: str | None = None
    processor_kind: str | None = None
    processor_uuid: str | None = None
    run_id: str | None = None
    trigger_actor: str | None = None
    installation_uuid: str | None = None


class QueueScope(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True, strict=True)
    instance_uuid: str = Field(min_length=1, max_length=255)
    workspace_uuid: str = Field(min_length=1, max_length=255)
    placement_generation: int = Field(gt=0)
    bot_uuid: str = Field(min_length=1, max_length=255)
    query_uuid: str = Field(min_length=1, max_length=255)
    pipeline_uuid: str | None = None
    trigger_principal: QueuePrincipal | None = None
    entitlement_revision: int = Field(ge=0, default=0)

    @classmethod
    def from_context(cls, ctx: ExecutionContext) -> QueueScope:
        return cls.model_validate(dataclasses.asdict(ctx))

    def context(self) -> ExecutionContext:
        values = self.model_dump(exclude={'trigger_principal'})
        principal = self.trigger_principal
        return ExecutionContext(
            **values,
            trigger_principal=PrincipalContext(**principal.model_dump()) if principal else None,
        )


class QueueEnvelope(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True, strict=True)
    version: typing.Literal[1] = 1
    scope: QueueScope
    launcher_type: typing.Literal['person', 'group']
    launcher_id: int | str
    sender_id: int | str
    event: dict[str, JsonValue]
    chain: list[JsonValue]
    variables: dict[str, JsonValue]
    source_codec: str = Field(min_length=1, max_length=100)
    source: JsonValue
    live_only: bool = False
    message_received_dispatched: bool = False
    workflow_admitted: bool = False

    @model_validator(mode='after')
    def validate_event_scope(self) -> QueueEnvelope:
        expected = 'FriendMessage' if self.launcher_type == 'person' else 'GroupMessage'
        if self.event.get('type') != expected:
            raise ValueError('Event and launcher type differ')
        for key in ('instance_uuid', 'workspace_uuid', 'placement_generation'):
            value = self.event.get(key)
            if value is not None and value != getattr(self.scope, key):
                raise ValueError('Event and envelope execution scope differ')
        return self

    @property
    def partition_key(self) -> bytes:
        # A group is serialized conservatively even if a route selects per-member sessions.
        identity = (
            self.scope.instance_uuid,
            self.scope.workspace_uuid,
            self.scope.placement_generation,
            self.scope.bot_uuid,
            self.launcher_type,
            str(self.launcher_id),
        )
        return json.dumps(identity, ensure_ascii=False, separators=(',', ':')).encode('utf-8')

    def encode(self) -> bytes:
        value = json.dumps(
            self.model_dump(mode='json'), sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False
        ).encode('utf-8')
        if len(value) > MAX_ENVELOPE_BYTES:
            raise ValueError('Queue envelope exceeds maximum size')
        return value

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.encode()).hexdigest()

    @classmethod
    def decode(cls, payload: bytes, key: bytes) -> QueueEnvelope:
        if len(payload) > MAX_ENVELOPE_BYTES:
            raise ValueError('Queue envelope exceeds maximum size')
        envelope = cls.model_validate_json(payload)
        if envelope.partition_key != key:
            raise ValueError('Queue partition key does not match execution scope')
        return envelope

    @classmethod
    def from_query(cls, query: Query, *, encode_source=None) -> QueueEnvelope:
        raw = query.message_event.source_platform_object
        if encode_source is not None:
            codec, source = encode_source(raw)
        else:
            codec, source = encode_json_source(raw, query.adapter)
        envelope = cls(
            scope=QueueScope.from_context(get_query_execution_context(query)),
            launcher_type=query.launcher_type.value,
            launcher_id=query.launcher_id,
            sender_id=query.sender_id,
            event=query.message_event.model_dump(),
            chain=query.message_chain.model_dump(),
            variables=query.variables or {},
            source_codec=codec,
            source=source,
            live_only=bool(getattr(query, '_answer_collected', False) or getattr(query, '_workflow_admitted', False)),
            message_received_dispatched=bool(getattr(query, '_message_received_dispatched', False)),
            workflow_admitted=bool(getattr(query, '_workflow_admitted', False)),
        )
        envelope.encode()
        return envelope

    def rebuild(self, adapter, *, query_id: int, decode_source=None) -> Query:
        if decode_source is not None:
            raw = decode_source(self.source_codec, self.source)
        else:
            raw = decode_json_source(self.source_codec, self.source, adapter)
        event_type = events.FriendMessage if self.launcher_type == 'person' else events.GroupMessage
        event = event_type.model_validate({**self.event, 'source_platform_object': raw})
        ctx = self.scope.context()
        query = Query(
            instance_uuid=ctx.instance_uuid,
            workspace_uuid=ctx.workspace_uuid,
            placement_generation=ctx.placement_generation,
            bot_uuid=ctx.bot_uuid,
            pipeline_uuid=ctx.pipeline_uuid,
            query_uuid=ctx.query_uuid,
            query_id=query_id,
            launcher_type=LauncherTypes(self.launcher_type),
            launcher_id=self.launcher_id,
            sender_id=self.sender_id,
            message_event=event,
            message_chain=message.MessageChain.model_validate(self.chain),
            adapter=adapter,
            variables=dict(self.variables),
            resp_messages=[],
            resp_message_chain=[],
        )
        for key in ('instance_uuid', 'workspace_uuid', 'placement_generation', 'query_uuid'):
            object.__setattr__(query, key, getattr(ctx, key))
        object.__setattr__(query, '_execution_context', ctx)
        object.__setattr__(query, '_message_received_dispatched', self.message_received_dispatched)
        object.__setattr__(query, '_workflow_admitted', self.workflow_admitted)
        return query
