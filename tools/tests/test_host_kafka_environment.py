"""Host fixtures retain only an explicitly isolated test Kafka configuration."""

import pytest

from tools.base.env import host_environment


def test_host_environment_keeps_disposable_loopback_kafka_only(tmp_path, monkeypatch):
    monkeypatch.setenv('LANGBOT_TEST_KAFKA_ISOLATE', '1')
    monkeypatch.setenv('LANGBOT_TEST_KAFKA_BOOTSTRAP_SERVERS', '127.0.0.1:19092')
    monkeypatch.setenv('LANGBOT_KAFKA_BOOTSTRAP_SERVERS', '127.0.0.1:19092')
    monkeypatch.setenv('LANGBOT_KAFKA_GROUP_ID', 'production-group')
    monkeypatch.setenv('LANGBOT_KAFKA_SASL_PASSWORD', 'not-a-real-secret')
    env = host_environment(tmp_path, tmp_path)
    assert env['LANGBOT_TEST_KAFKA_ISOLATE'] == '1'
    assert env['LANGBOT_TEST_KAFKA_BOOTSTRAP_SERVERS'] == '127.0.0.1:19092'
    assert env['LANGBOT_KAFKA_BOOTSTRAP_SERVERS'] == '127.0.0.1:19092'
    assert 'LANGBOT_KAFKA_GROUP_ID' not in env
    assert 'LANGBOT_KAFKA_SASL_PASSWORD' not in env


@pytest.mark.parametrize('address', ['example.invalid:19092', '127.0.0.1:99999', 'localhost:', ''])
def test_host_environment_rejects_nonloopback_or_invalid_disposable_broker(tmp_path, monkeypatch, address):
    monkeypatch.setenv('LANGBOT_TEST_KAFKA_ISOLATE', '1')
    monkeypatch.setenv('LANGBOT_TEST_KAFKA_BOOTSTRAP_SERVERS', address)
    monkeypatch.setenv('LANGBOT_KAFKA_BOOTSTRAP_SERVERS', address)
    with pytest.raises(ValueError, match='disposable loopback broker'):
        host_environment(tmp_path, tmp_path)


def test_host_environment_does_not_inherit_non_test_kafka(tmp_path, monkeypatch):
    monkeypatch.delenv('LANGBOT_TEST_KAFKA_ISOLATE', raising=False)
    monkeypatch.setenv('LANGBOT_KAFKA_BOOTSTRAP_SERVERS', 'example.invalid:9092')
    assert 'LANGBOT_KAFKA_BOOTSTRAP_SERVERS' not in host_environment(tmp_path, tmp_path)
