"""Provision a dedicated durable queue for a test Core instance, never a production instance."""

import asyncio
import hashlib
import os
from pathlib import Path
import subprocess
import sys


_ADMIN_PYTHON = (
    Path(__file__).resolve().parents[3] / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
)


_QUEUE_KEYS = (
    'LANGBOT_KAFKA_PIPELINE_TOPIC',
    'LANGBOT_KAFKA_ADMISSION_TOPIC',
    'LANGBOT_KAFKA_DLQ_TOPIC',
    'LANGBOT_KAFKA_GROUP_ID',
)


def prepare_test_kafka(env: dict[str, str], work_dir: Path) -> None:
    """Provision stable topics per test Core directory; restarts keep their queue.

    Only CI's explicitly disposable broker opts in. Explicit caller topic
    overrides remain intact (for tests intentionally sharing a broker).
    """
    if env.get('LANGBOT_TEST_KAFKA_ISOLATE') != '1':
        return
    address = env.get('LANGBOT_TEST_KAFKA_BOOTSTRAP_SERVERS')
    if not address or env.get('LANGBOT_KAFKA_BOOTSTRAP_SERVERS') != address:
        raise RuntimeError('Test Kafka isolation requires a configured disposable broker')
    host, separator, port = address.rpartition(':')
    if not separator or host not in ('127.0.0.1', 'localhost') or not port.isdigit():
        raise RuntimeError('Test Kafka isolation requires a loopback broker')
    scope = hashlib.sha256(str(work_dir.resolve()).encode()).hexdigest()[:24]
    prefix = f'langbot.test.{scope}'
    for key, value in zip(_QUEUE_KEYS, (prefix, f'{prefix}.admission', f'{prefix}.dlq', prefix), strict=True):
        env.setdefault(key, value)
    subprocess.run(
        [str(_ADMIN_PYTHON) if _ADMIN_PYTHON.is_file() else sys.executable, str(Path(__file__).resolve())],
        env=env,
        check=True,
        timeout=60,
    )


async def _create_topics() -> None:
    from aiokafka.admin import AIOKafkaAdminClient, NewTopic

    address = os.environ['LANGBOT_TEST_KAFKA_BOOTSTRAP_SERVERS']
    names = [os.environ[key] for key in _QUEUE_KEYS[:3]]
    admin = AIOKafkaAdminClient(bootstrap_servers=address, request_timeout_ms=10000)
    await admin.start()
    try:
        existing = set(await admin.list_topics())
        # Load gates use the same partition topology as deployment; small
        # isolated functional fixtures retain three partitions by default.
        partitions = int(os.getenv('LANGBOT_TEST_KAFKA_PARTITIONS', '3'))
        if not 1 <= partitions <= 32:
            raise ValueError('Invalid disposable Kafka partition count')
        missing = [
            NewTopic(topic, min(4, partitions) if topic == names[2] else partitions, 1)
            for topic in names
            if topic not in existing
        ]
        if missing:
            await admin.create_topics(missing)
        async with asyncio.timeout(30):
            while not set(names) <= set(await admin.list_topics()):
                await asyncio.sleep(0.1)
    finally:
        await admin.close()


if __name__ == '__main__':
    asyncio.run(_create_topics())
