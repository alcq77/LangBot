from types import SimpleNamespace

import pytest
from aiocqhttp import Event
from telegram import Bot, Update

from langbot.libs.slack_api.slackevent import SlackEvent
from langbot.libs.qq_official_api.qqofficialevent import QQOfficialEvent
from langbot.libs.wecom_api.wecomevent import WecomEvent
from langbot.libs.wecom_customer_service_api.wecomcsevent import WecomCSEvent
from langbot.libs.wecom_ai_bot_api.wecombotevent import WecomBotEvent
from langbot.libs.official_account_api.oaevent import OAEvent
from langbot.pkg.pipeline.queue.envelope import QueueEnvelope, UnsupportedQueueSource
from langbot.pkg.pipeline.queue.source import decode_json_source
from langbot.pkg.platform.sources.telegram import TelegramAdapter
from tests.unit_tests.pipeline.test_queue_envelope import make_query


@pytest.mark.parametrize(
    'raw,attribute,expected',
    [
        (SlackEvent({'event': {'channel': 'C1', 'user': 'U1', 'ts': '123'}}), 'channel_id', 'C1'),
        (QQOfficialEvent({'d_id': 'q1'}), 'd_id', 'q1'),
        (WecomEvent({'FromUserName': 'w1'}), 'user_id', 'w1'),
        (WecomCSEvent({'external_userid': 'c1'}), 'user_id', 'c1'),
        (WecomBotEvent({'from': {'userid': 'b1'}}), 'userid', 'b1'),
        (Event({'message_id': 123}), 'message_id', 123),
        (OAEvent({'FromUserName': 'o1'}), 'user_id', 'o1'),
    ],
)
@pytest.mark.asyncio
async def test_sdk_json_source_type_and_attributes_survive_envelope(raw, attribute, expected):
    query = await make_query()
    query.message_event.source_platform_object = raw
    envelope = QueueEnvelope.from_query(query)
    decoded = QueueEnvelope.decode(envelope.encode(), envelope.partition_key)
    reconstructed = decoded.rebuild(None, query_id=2).message_event.source_platform_object
    assert type(reconstructed) is type(raw)
    assert getattr(reconstructed, attribute) == expected
    assert dict(reconstructed) == dict(raw)


def test_wrong_adapter_and_unknown_codec_rejected():
    with pytest.raises(UnsupportedQueueSource):
        decode_json_source('slack-event-v1', {}, SimpleNamespace())
    with pytest.raises(UnsupportedQueueSource):
        decode_json_source('not-a-known-codec', {})


@pytest.mark.asyncio
async def test_telegram_sdk_update_roundtrip_without_network():
    bot = Bot('123:fake-token-for-local-test')
    adapter = TelegramAdapter.model_construct(bot=bot)
    update = Update.de_json(
        {
            'update_id': 55,
            'message': {
                'message_id': 8,
                'date': 1700000000,
                'chat': {'id': 10, 'type': 'private'},
                'from': {'id': 10, 'is_bot': False, 'first_name': 'Local'},
                'text': 'hello',
            },
        },
        bot,
    )
    query = await make_query()
    query.message_event.source_platform_object = update
    envelope = QueueEnvelope.from_query(query, encode_source=adapter.encode_queue_source)
    rebuilt = QueueEnvelope.decode(envelope.encode(), envelope.partition_key).rebuild(
        adapter,
        query_id=3,
        decode_source=adapter.decode_queue_source,
    )
    event = rebuilt.message_event.source_platform_object
    assert isinstance(event, Update)
    assert event.message.message_id == 8
    assert event.message.chat_id == 10
    assert event.message.get_bot() is bot


@pytest.mark.asyncio
async def test_dingtalk_sdk_message_roundtrip():
    from dingtalk_stream.chatbot import ChatbotMessage
    from langbot.libs.dingtalk_api.dingtalkevent import DingTalkEvent
    from langbot.pkg.platform.sources.dingtalk import DingTalkAdapter

    incoming = ChatbotMessage.from_dict(
        {
            'msgId': 'msg-1',
            'senderId': 'user-1',
            'senderStaffId': 'staff-1',
            'conversationId': 'conversation-1',
            'conversationType': '2',
            'msgtype': 'text',
            'text': {'content': 'hello'},
        }
    )
    adapter = DingTalkAdapter.model_construct()
    query = await make_query()
    query.message_event.source_platform_object = DingTalkEvent({'IncomingMessage': incoming, 'Type': 'text'})
    envelope = QueueEnvelope.from_query(query, encode_source=adapter.encode_queue_source)
    rebuilt = QueueEnvelope.decode(envelope.encode(), envelope.partition_key).rebuild(
        adapter,
        query_id=9,
        decode_source=adapter.decode_queue_source,
    )
    raw = rebuilt.message_event.source_platform_object
    assert isinstance(raw, DingTalkEvent)
    assert isinstance(raw.incoming_message, ChatbotMessage)
    assert raw.incoming_message.to_dict() == incoming.to_dict()
    assert raw.incoming_message.conversation_id == 'conversation-1'


@pytest.mark.asyncio
async def test_discord_sdk_message_reference_recovery_and_wrong_identity_rejected():
    import discord
    from unittest.mock import AsyncMock
    from langbot.pkg.platform.sources.discord import DiscordAdapter

    client = discord.Client(intents=discord.Intents.none())
    channel = SimpleNamespace(id=20, guild=None, fetch_message=AsyncMock())
    message = discord.Message(
        state=client._connection,
        channel=channel,
        data={
            'id': '10',
            'type': 0,
            'content': 'hello',
            'author': {'id': '30', 'username': 'local', 'discriminator': '0', 'avatar': None},
        },
    )
    channel.fetch_message.return_value = message
    # Remote message fetch is simulated; the actual SDK Message and codec are real.
    adapter = DiscordAdapter.model_construct(bot=SimpleNamespace(get_channel=lambda _id: channel))
    query = await make_query()
    query.message_event.source_platform_object = message
    envelope = QueueEnvelope.from_query(query, encode_source=adapter.encode_queue_source)
    decoded = QueueEnvelope.decode(envelope.encode(), envelope.partition_key)
    raw = await adapter.decode_queue_source(decoded.source_codec, decoded.source)
    assert isinstance(raw, discord.Message)
    assert raw is message
    assert raw.channel.id == 20
    channel.fetch_message.assert_awaited_once_with(10)
    with pytest.raises(UnsupportedQueueSource, match='identity'):
        await adapter.decode_queue_source(decoded.source_codec, {**decoded.source, 'author_id': '99'})
    await client.close()


@pytest.mark.asyncio
async def test_lark_sdk_message_source_roundtrip():
    from lark_oapi.api.im.v1 import P2ImMessageReceiveV1
    from langbot.pkg.platform.sources.lark import LarkAdapter

    source = P2ImMessageReceiveV1(
        {
            'header': {'tenant_key': 'tenant-test', 'event_id': 'event1'},
            'event': {
                'message': {'message_id': 'msg1', 'chat_id': 'chat1', 'content': '{}'},
                'sender': {'sender_id': {'open_id': 'user1'}},
            },
        }
    )
    adapter = LarkAdapter.model_construct()
    query = await make_query()
    query.message_event.source_platform_object = source
    envelope = QueueEnvelope.from_query(query, encode_source=adapter.encode_queue_source)
    restored = (
        QueueEnvelope.decode(envelope.encode(), envelope.partition_key)
        .rebuild(
            adapter,
            query_id=1,
            decode_source=adapter.decode_queue_source,
        )
        .message_event.source_platform_object
    )
    assert isinstance(restored, P2ImMessageReceiveV1)
    assert restored.header.tenant_key == 'tenant-test'
    assert restored.event.message.message_id == 'msg1'
    assert restored.event.message.chat_id == 'chat1'


@pytest.mark.asyncio
async def test_line_sdk_message_source_roundtrip():
    from linebot.v3.webhooks import MessageEvent
    from langbot.pkg.platform.sources.line import LINEAdapter

    source = MessageEvent.from_dict(
        {
            'type': 'message',
            'timestamp': 123,
            'mode': 'active',
            'source': {'type': 'user', 'userId': 'U1'},
            'webhookEventId': 'id',
            'deliveryContext': {'isRedelivery': False},
            'replyToken': 'synthetic-test-token',
            'message': {'id': '1', 'type': 'text', 'text': 'a', 'quoteToken': 'synthetic-quote'},
        }
    )
    adapter = LINEAdapter.model_construct()
    query = await make_query()
    query.message_event.source_platform_object = source
    envelope = QueueEnvelope.from_query(query, encode_source=adapter.encode_queue_source)
    restored = (
        QueueEnvelope.decode(envelope.encode(), envelope.partition_key)
        .rebuild(
            adapter,
            query_id=1,
            decode_source=adapter.decode_queue_source,
        )
        .message_event.source_platform_object
    )
    assert isinstance(restored, MessageEvent)
    assert restored.source.user_id == 'U1'
    assert restored.message.id == '1'
    assert restored.reply_token == 'synthetic-test-token'


@pytest.mark.asyncio
async def test_matrix_sdk_message_and_reply_room_roundtrip():
    import nio
    from langbot.pkg.platform.sources.matrix import MatrixAdapter

    event = nio.RoomMessage.parse_event(
        {
            'type': 'm.room.message',
            'event_id': '$e',
            'sender': '@u:x',
            'origin_server_ts': 123,
            'content': {'msgtype': 'm.text', 'body': 'hello'},
        }
    )
    room = nio.MatrixRoom('!r:x', '@b:x')
    adapter = MatrixAdapter.model_construct()
    query = await make_query()
    query.message_event.source_platform_object = {'event': event, 'room': room}
    envelope = QueueEnvelope.from_query(query, encode_source=adapter.encode_queue_source)
    restored = (
        QueueEnvelope.decode(envelope.encode(), envelope.partition_key)
        .rebuild(
            adapter,
            query_id=1,
            decode_source=adapter.decode_queue_source,
        )
        .message_event.source_platform_object
    )
    assert isinstance(restored['event'], nio.RoomMessageText)
    assert restored['event'].event_id == '$e'
    assert isinstance(restored['room'], nio.MatrixRoom)
    assert restored['room'].room_id == '!r:x'


@pytest.mark.asyncio
async def test_openclaw_weixin_source_and_reply_context_roundtrip():
    from langbot.libs.openclaw_weixin_api.types import WeixinMessage, MessageItem, TextItem
    from langbot.pkg.platform.sources.openclaw_weixin import OpenClawWeixinAdapter

    source = WeixinMessage(
        message_id=123,
        from_user_id='user-test',
        context_token='synthetic-token',
        item_list=[MessageItem(type=1, text_item=TextItem(text='hello'))],
    )
    adapter = OpenClawWeixinAdapter.model_construct()
    query = await make_query()
    query.message_event.source_platform_object = source
    envelope = QueueEnvelope.from_query(query, encode_source=adapter.encode_queue_source)
    restored = (
        QueueEnvelope.decode(envelope.encode(), envelope.partition_key)
        .rebuild(
            adapter,
            query_id=1,
            decode_source=adapter.decode_queue_source,
        )
        .message_event.source_platform_object
    )
    assert restored == source
    assert adapter._context_tokens['user-test'] == 'synthetic-token'
    adapter._context_tokens['user-test'] = 'newer-synthetic-token'
    adapter.decode_queue_source(envelope.source_codec, envelope.source)
    assert adapter._context_tokens['user-test'] == 'newer-synthetic-token'


@pytest.mark.asyncio
async def test_real_omni_telegram_and_slack_adapters_use_explicit_codecs():
    from langbot.pkg.platform.adapters.telegram.adapter import TelegramAdapter as OmniTelegram
    from langbot.pkg.platform.adapters.slack.adapter import SlackAdapter as OmniSlack
    from langbot.pkg.pipeline.queue.source import adapter_source_codec

    bot = Bot('123:local-only-test')
    adapter = OmniTelegram.model_construct(bot=bot)
    query = await make_query()
    object.__setattr__(query, 'adapter', adapter)
    query.message_event.source_platform_object = Update.de_json({'update_id': 1}, bot)
    encoded = QueueEnvelope.from_query(query, encode_source=adapter_source_codec(adapter))
    rebuilt = QueueEnvelope.decode(encoded.encode(), encoded.partition_key).rebuild(
        adapter,
        query_id=1,
        decode_source=adapter_source_codec(adapter, decode=True),
    )
    assert isinstance(rebuilt.message_event.source_platform_object, Update)
    assert rebuilt.message_event.source_platform_object.update_id == 1

    slack = OmniSlack.model_construct()
    object.__setattr__(query, 'adapter', slack)
    query.message_event.source_platform_object = SlackEvent({'event': {'channel': 'C1', 'user': 'U1'}})
    envelope = QueueEnvelope.from_query(query)
    restored = QueueEnvelope.decode(envelope.encode(), envelope.partition_key).rebuild(slack, query_id=2)
    assert isinstance(restored.message_event.source_platform_object, SlackEvent)
    assert restored.message_event.source_platform_object.channel_id == 'C1'
