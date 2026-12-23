"""纯事件路由策略：SDK 事件契约、过滤条件、优先级及诊断。

不依赖 Application、数据库、Bot 实例、异步任务或平台连接。
RuntimeBot 继承兼容接口，HTTP 路由预览直接调用同一策略。
"""

from __future__ import annotations

import json
import re
import typing

import langbot_plugin.api.entities.builtin.platform.events as platform_events


# Route filter operators, as evaluated by ``RuntimeBot._match_event_filter``.
ROUTE_FILTER_OPERATORS = ('eq', 'neq', 'contains', 'not_contains', 'starts_with', 'regex')
# Fields ``RuntimeBot._augment_event_data`` adds for route filters, keyed to the
# event field they are computed from.
ROUTE_VIRTUAL_FIELDS = {
    'message_text': 'message_chain',
    'message_element_types': 'message_chain',
    'is_at_bot': 'message_chain',
    'chat_type': 'group',
}


def _eba_event_models() -> dict[str, type]:
    """Standard event type -> SDK event model, for every loaded EBA event.

    Not cached: adapter-specific events register when their adapter module loads.
    """
    models: dict[str, type] = {}
    pending = list(platform_events.EBAEvent.__subclasses__())
    while pending:
        model = pending.pop()
        pending.extend(model.__subclasses__())
        field = model.model_fields.get('type')
        default = getattr(field, 'default', None)
        if isinstance(default, str) and default:
            models.setdefault(default, model)
    return models


class EventRoutePolicy:
    """无运行时状态的事件路由规则。"""

    @staticmethod
    def _match_event_pattern(event_type: str, pattern: str) -> bool:
        if not event_type or not pattern:
            return False
        if pattern == '*':
            return True
        if pattern.endswith('.*'):
            return event_type.startswith(f'{pattern[:-2]}.')
        return event_type == pattern

    @classmethod
    def _is_message_event_type(cls, event_type: str) -> bool:
        return event_type == 'message.received'

    @classmethod
    def _agent_supports_event_type(
        cls,
        supported_patterns: list[str] | None,
        event_type: str,
    ) -> bool:
        patterns = supported_patterns if isinstance(supported_patterns, list) else ['*']
        return any(cls._match_event_pattern(event_type, pattern) for pattern in patterns)

    @staticmethod
    def _get_nested_value(data: dict[str, typing.Any], path: str) -> typing.Any:
        current: typing.Any = data
        for key in path.split('.'):
            if isinstance(current, dict):
                current = current.get(key)
            else:
                current = getattr(current, key, None)
            if current is None:
                return None
        return current

    @classmethod
    def _match_event_filter(
        cls,
        event_data: dict[str, typing.Any],
        event_filter: dict[str, typing.Any],
    ) -> bool:
        field = str(event_filter.get('field') or event_filter.get('path') or '').strip()
        if not field:
            return True

        operator = str(event_filter.get('operator') or 'eq')
        expected = event_filter.get('value')
        actual = cls._get_nested_value(event_data, field)

        if operator == 'eq':
            return actual == expected
        if operator == 'neq':
            return actual != expected
        if operator == 'contains':
            if isinstance(actual, (list, tuple, set)):
                return expected in actual
            return str(expected) in str(actual or '')
        if operator == 'not_contains':
            if isinstance(actual, (list, tuple, set)):
                return expected not in actual
            return str(expected) not in str(actual or '')
        if operator == 'starts_with':
            return str(actual or '').startswith(str(expected))
        if operator == 'regex':
            try:
                return bool(re.search(str(expected), str(actual or '')))
            except re.error:
                return False
        return False

    @classmethod
    def _augment_event_data(
        cls,
        event_data: dict[str, typing.Any],
        bot_account_id: str | None = None,
    ) -> dict[str, typing.Any]:
        """Inject virtual computed fields to simplify common filter patterns."""
        message_chain = event_data.get('message_chain')
        if isinstance(message_chain, list):
            text_parts = [
                comp.get('text', '') for comp in message_chain if isinstance(comp, dict) and comp.get('type') == 'Plain'
            ]
            event_data['message_text'] = ''.join(text_parts)
            event_data['message_element_types'] = [
                comp.get('type', '') for comp in message_chain if isinstance(comp, dict)
            ]
            if bot_account_id:
                event_data['is_at_bot'] = any(
                    isinstance(comp, dict)
                    and comp.get('type') == 'At'
                    and str(comp.get('target', '')) == str(bot_account_id)
                    for comp in message_chain
                )
        if 'group' in event_data:
            event_data['chat_type'] = 'group' if event_data.get('group') is not None else 'person'
        return event_data

    @classmethod
    def route_filter_fields(cls, event_pattern: str) -> list[str] | None:
        """Top-level fields a route filter can test for events matching ``event_pattern``.

        The single source of truth for route filter fields: the SDK event model
        fields plus the virtual fields added by ``_augment_event_data``. A pattern
        such as ``*`` or ``group.*`` gets the union of the events it matches.
        None means no standard event matches, so nothing can be checked.
        """
        fields: set[str] = set()
        matched = False
        for event_type, model in _eba_event_models().items():
            if not cls._match_event_pattern(event_type, str(event_pattern or '')):
                continue
            matched = True
            own = set(model.model_fields) - {'source_platform_object'}
            fields |= own
            fields |= {name for name, source in ROUTE_VIRTUAL_FIELDS.items() if source in own}
        return sorted(fields) if matched else None

    @classmethod
    def unknown_filter_fields(cls, binding: dict[str, typing.Any], event_type: str | None = None) -> list[str]:
        """Filter fields of ``binding`` that no matching event has; dotted paths are checked by their first part."""
        available = cls.route_filter_fields(event_type or binding.get('event_pattern') or '')
        filters = binding.get('filters')
        if available is None or not isinstance(filters, list):
            return []
        unknown: list[str] = []
        for event_filter in filters:
            if not isinstance(event_filter, dict):
                continue
            field = str(event_filter.get('field') or event_filter.get('path') or '').strip()
            head = field.split('.', 1)[0]
            if head and head not in available and head not in unknown:
                unknown.append(head)
        return unknown

    @classmethod
    def describe_unknown_filter_fields(cls, unknown: list[str], event_pattern: str) -> str:
        available = cls.route_filter_fields(event_pattern) or []
        return (
            f'Unknown route filter field(s) {", ".join(unknown)} for {event_pattern}. '
            f'Available fields: {", ".join(available)}'
        )

    @classmethod
    def _match_event_filters(
        cls,
        event: platform_events.EBAEvent,
        filters: typing.Any,
        bot_account_id: str | None = None,
    ) -> bool:
        if not filters:
            return True
        if not isinstance(filters, list):
            return False

        event_data = cls._augment_event_data(cls._safe_model_dump(event), bot_account_id=bot_account_id)
        return all(
            cls._match_event_filter(event_data, event_filter)
            for event_filter in filters
            if isinstance(event_filter, dict)
        )

    @staticmethod
    def _get_event_bindings_from_value(raw_bindings: typing.Any) -> list[dict[str, typing.Any]]:
        raw_bindings = raw_bindings or []
        if isinstance(raw_bindings, str):
            try:
                raw_bindings = json.loads(raw_bindings)
            except json.JSONDecodeError:
                raw_bindings = []
        if not isinstance(raw_bindings, list):
            return []
        return [binding for binding in raw_bindings if isinstance(binding, dict)]

    @classmethod
    def _evaluate_eba_event_bindings(
        cls,
        bindings: list[dict[str, typing.Any]],
        event: platform_events.EBAEvent,
        event_type: str,
        bot_account_id: str | None = None,
        *,
        strict_fields: bool = False,
    ) -> tuple[dict[str, typing.Any] | None, list[dict[str, typing.Any]]]:
        """Evaluate Bot event bindings with the same precedence used at runtime.

        ``strict_fields`` (route previews) fails a binding whose filters name a
        field the event cannot have, instead of evaluating it against a missing value.
        """
        matched: list[tuple[int, int, dict[str, typing.Any], dict[str, typing.Any]]] = []
        diagnostic_steps: list[dict[str, typing.Any]] = []

        for index, binding in enumerate(bindings):
            if binding.get('target_type') == 'event_processor':
                continue
            event_pattern = str(binding.get('event_pattern') or '')
            priority = int(binding.get('priority') or 0)
            order = int(binding.get('order', index))
            step = {
                'step': 'evaluate_binding',
                'binding_id': binding.get('id'),
                'event_pattern': event_pattern,
                'target_type': binding.get('target_type'),
                'target_uuid': binding.get('target_uuid') or '',
                'enabled': binding.get('enabled', True),
                'priority': priority,
                'order': order,
                'matched': False,
                'failure_code': None,
                'reason': '',
            }

            if not binding.get('enabled', True):
                step['failure_code'] = 'binding_disabled'
                step['reason'] = 'Binding is disabled'
                diagnostic_steps.append(step)
                continue

            if not cls._match_event_pattern(event_type, event_pattern):
                step['failure_code'] = 'event_pattern_mismatch'
                step['reason'] = 'Event type does not match binding event_pattern'
                diagnostic_steps.append(step)
                continue
            if binding.get('target_type') == 'pipeline' and not cls._is_message_event_type(event_type):
                step['failure_code'] = 'processor_incompatible'
                step['reason'] = 'Pipeline targets only support message.received'
                diagnostic_steps.append(step)
                continue

            unknown = cls.unknown_filter_fields(binding, event_type) if strict_fields else []
            if unknown:
                step['failure_code'] = 'unknown_filter_field'
                step['reason'] = cls.describe_unknown_filter_fields(unknown, event_type)
                step['unknown_fields'] = unknown
                diagnostic_steps.append(step)
                continue

            if not cls._match_event_filters(event, binding.get('filters'), bot_account_id=bot_account_id):
                step['failure_code'] = 'filters_mismatch'
                step['reason'] = 'Event data does not satisfy binding filters'
                diagnostic_steps.append(step)
                continue

            step['matched'] = True
            step['reason'] = 'Binding matched event pattern and filters'
            diagnostic_steps.append(step)
            matched.append((priority, -order, binding, step))

        if not matched:
            return None, diagnostic_steps

        matched.sort(key=lambda item: (item[0], item[1]), reverse=True)
        selected_binding = matched[0][2]
        selected_step = matched[0][3]
        selected_step['selected'] = True
        selected_step['reason'] = 'Selected by priority and order'
        for _, _, _, step in matched[1:]:
            step['selected'] = False
            step['failure_code'] = 'lower_priority'
            step['reason'] = 'Another matching binding has higher priority or earlier order'
        return selected_binding, diagnostic_steps

    @staticmethod
    def _safe_model_dump(model: typing.Any) -> dict[str, typing.Any]:
        if model is None:
            return {}
        if hasattr(model, 'model_dump'):
            try:
                # Native adapter objects are for replying, not event logging.
                # Exclude them before JSON serialization, since some (OAEvent,
                # for example) cannot be serialized by Pydantic.
                return model.model_dump(mode='json', exclude={'source_platform_object'})
            except TypeError:
                try:
                    return model.model_dump(exclude={'source_platform_object'})
                except Exception:
                    return {}
            except Exception:
                return {}
        if isinstance(model, dict):
            return model
        return {}
