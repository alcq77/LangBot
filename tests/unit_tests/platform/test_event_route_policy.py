"""独立的路由策略与 RuntimeBot 兼容性契约。"""

import subprocess
import sys

from langbot.pkg.platform.event_routing import EventRoutePolicy


def test_policy_import_does_not_load_application_or_platform_runtime():
    result = subprocess.run(
        [
            sys.executable,
            '-c',
            'import sys; from langbot.pkg.platform.event_routing import EventRoutePolicy; '
            'assert "langbot.pkg.core.app" not in sys.modules; '
            'assert "langbot.pkg.platform.botmgr" not in sys.modules',
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_policy_has_identical_priority_preview_and_runtime_contract():
    from langbot.pkg.platform.botmgr import RuntimeBot

    bindings = [
        {
            'id': 'wrong',
            'event_pattern': 'message.*',
            'target_type': 'pipeline',
            'priority': 80,
            'filters': [{'field': 'unknown_field', 'operator': 'eq', 'value': 'yes'}],
        },
        {
            'id': 'first',
            'event_pattern': 'message.received',
            'target_type': 'pipeline',
            'target_uuid': 'one',
            'priority': 10,
            'order': 1,
            'filters': [{'field': 'message_text', 'operator': 'contains', 'value': 'hello'}],
        },
        {
            'id': 'second',
            'event_pattern': '*',
            'target_type': 'agent',
            'target_uuid': 'two',
            'priority': 10,
            'order': 2,
        },
    ]
    event = {'message_chain': [{'type': 'Plain', 'text': 'hello'}], 'group': None}
    selected, steps = EventRoutePolicy._evaluate_eba_event_bindings(
        bindings, event, 'message.received', strict_fields=True
    )
    assert selected['id'] == 'first'
    assert [step['failure_code'] for step in steps] == ['unknown_filter_field', None, 'lower_priority']
    assert RuntimeBot._evaluate_eba_event_bindings(bindings, event, 'message.received', strict_fields=True) == (
        selected,
        steps,
    )
