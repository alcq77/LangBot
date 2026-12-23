import json

import pytest

from langbot.pkg.api.context import ExecutionContext, PrincipalContext, PrincipalType
from langbot.pkg.pipeline.pool import QueryPool, get_query_execution_context
from langbot.pkg.pipeline.queue.envelope import QueueEnvelope, UnsupportedQueueSource
from langbot_plugin.api.entities.builtin.provider.session import LauncherTypes
from tests.factories.message import friend_message_event, text_chain


async def make_query(workspace='workspace-a', launcher=123):
    chain = text_chain('消息')
    event = friend_message_event(chain, sender_id=launcher)
    event.source_platform_object = {'message_id': 'external-1'}
    return await QueryPool().add_query(
        bot_uuid='bot',
        launcher_type=LauncherTypes.PERSON,
        launcher_id=launcher,
        sender_id=launcher,
        message_event=event,
        message_chain=chain,
        adapter=None,
        variables={'route': 'a'},
        execution_context=ExecutionContext(
            'instance',
            workspace,
            1,
            trigger_principal=PrincipalContext(PrincipalType.SYSTEM),
        ),
    )


@pytest.mark.asyncio
async def test_envelope_roundtrip_rebuilds_query_and_identity():
    original = await make_query()
    envelope = QueueEnvelope.from_query(original)
    decoded = QueueEnvelope.decode(envelope.encode(), envelope.partition_key)
    rebuilt = decoded.rebuild(None, query_id=99)
    assert rebuilt.query_uuid == original.query_uuid
    assert get_query_execution_context(rebuilt) == get_query_execution_context(original)
    assert rebuilt.message_chain.model_dump() == original.message_chain.model_dump()
    assert rebuilt.message_event.source_platform_object == {'message_id': 'external-1'}
    assert rebuilt.variables == original.variables
    assert decoded.digest == envelope.digest


@pytest.mark.asyncio
async def test_partition_key_scoped_and_stable_across_requests():
    a = QueueEnvelope.from_query(await make_query())
    b = QueueEnvelope.from_query(await make_query())
    other = QueueEnvelope.from_query(await make_query('workspace-b'))
    assert a.partition_key == b.partition_key
    assert a.partition_key != other.partition_key
    assert a.digest != b.digest
    with pytest.raises(ValueError, match='partition key'):
        QueueEnvelope.decode(a.encode(), other.partition_key)


@pytest.mark.asyncio
async def test_conflicting_scope_version_and_unserializable_source_fail_closed():
    query = await make_query()
    envelope = QueueEnvelope.from_query(query)
    data = json.loads(envelope.encode())
    data['version'] = 2
    with pytest.raises(ValueError):
        QueueEnvelope.decode(json.dumps(data).encode(), envelope.partition_key)
    data['version'] = 1
    data['event']['workspace_uuid'] = 'wrong'
    with pytest.raises(ValueError):
        QueueEnvelope.decode(json.dumps(data).encode(), envelope.partition_key)
    query.message_event.source_platform_object = object()
    with pytest.raises(UnsupportedQueueSource):
        QueueEnvelope.from_query(query)
