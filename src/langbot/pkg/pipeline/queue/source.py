"""Explicit codecs for repository-owned JSON event wrappers.

No arbitrary imports, pickling, client objects or arbitrary class reconstruction.
"""

from __future__ import annotations

import importlib


class UnsupportedQueueSource(ValueError):
    """No lossless source encoding is available for this adapter event."""


# Fixed registry: wire names never select an arbitrary Python class.
_JSON_WRAPPERS = {
    'slack-event-v1': ('langbot.libs.slack_api.slackevent', 'SlackEvent', 'slack'),
    'qq-official-event-v1': ('langbot.libs.qq_official_api.qqofficialevent', 'QQOfficialEvent', 'qqofficial'),
    'wecom-event-v1': ('langbot.libs.wecom_api.wecomevent', 'WecomEvent', 'wecom'),
    'wecom-cs-event-v1': ('langbot.libs.wecom_customer_service_api.wecomcsevent', 'WecomCSEvent', 'wecomcs'),
    'wecom-bot-event-v1': ('langbot.libs.wecom_ai_bot_api.wecombotevent', 'WecomBotEvent', 'wecombot'),
    'onebot-event-v1': ('aiocqhttp.event', 'Event', 'aiocqhttp'),
    'oa-event-v1': ('langbot.libs.official_account_api.oaevent', 'OAEvent', 'officialaccount'),
}


def encode_json_source(raw, adapter=None):
    if raw is None or type(raw) is dict:
        return 'json-v1', raw
    for codec, (module, class_name, adapter_module) in _JSON_WRAPPERS.items():
        if type(raw).__module__ != module or type(raw).__name__ != class_name:
            continue
        expected = getattr(importlib.import_module(module), class_name)
        if type(raw) is not expected:
            break
        if adapter is not None and not _matches_adapter(adapter, adapter_module):
            raise UnsupportedQueueSource('Source event does not match adapter')
        return codec, dict(raw)
    raise UnsupportedQueueSource(f'No source codec for {type(raw).__name__}')


def decode_json_source(codec, raw, adapter=None):
    if codec == 'json-v1':
        return raw
    if codec not in _JSON_WRAPPERS or type(raw) is not dict:
        raise UnsupportedQueueSource('Unknown JSON source codec')
    module, class_name, adapter_module = _JSON_WRAPPERS[codec]
    if adapter is not None and not _matches_adapter(adapter, adapter_module):
        raise UnsupportedQueueSource('Source event does not match adapter')
    return getattr(importlib.import_module(module), class_name)(raw)


def _matches_adapter(adapter, name: str) -> bool:
    return adapter.__class__.__module__ in {
        f'langbot.pkg.platform.sources.{name}',
        f'langbot.pkg.platform.adapters.{name}.adapter',
    }


# Omni/EBA and legacy adapter variants coexist under distinct public manifest IDs.
# Their SDK events and bot clients are identical for these five codecs.
_OMNI_CODECS = {
    'langbot.pkg.platform.adapters.telegram.adapter': ('telegram', 'TelegramAdapter'),
    'langbot.pkg.platform.adapters.discord.adapter': ('discord', 'DiscordAdapter'),
    'langbot.pkg.platform.adapters.dingtalk.adapter': ('dingtalk', 'DingTalkAdapter'),
    'langbot.pkg.platform.adapters.lark.adapter': ('lark', 'LarkAdapter'),
    'langbot.pkg.platform.adapters.line.adapter': ('line', 'LINEAdapter'),
}


def adapter_source_codec(adapter, *, decode: bool = False):
    method_name = 'decode_queue_source' if decode else 'encode_queue_source'
    method = getattr(adapter, method_name, None)
    if callable(method):
        return method
    target = _OMNI_CODECS.get(adapter.__class__.__module__)
    if target is None:
        return None
    module, class_name = target
    cls = getattr(importlib.import_module(f'langbot.pkg.platform.sources.{module}'), class_name)
    codec = getattr(cls, method_name)

    def invoke(*args):
        # Apply only explicitly selected, type-specific codec functions to the shared SDK adapter.
        return codec(adapter, *args)

    return invoke
