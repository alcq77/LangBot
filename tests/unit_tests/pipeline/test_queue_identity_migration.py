"""SQLite migration keeps receipts and constraints while accepting Core's prefixed IDs."""

import importlib

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def test_receipt_identity_migration_preserves_legacy_rows_and_rejects_lossy_downgrade():
    migrations = [
        importlib.import_module(f'langbot.pkg.persistence.alembic.versions.{name}')
        for name in ('0080_pipeline_deliveries', '0081_pipeline_route_receipts', '0083_pipeline_receipt_identity_width')
    ]
    with sa.create_engine('sqlite://').begin() as conn, Operations.context(MigrationContext.configure(conn)):
        for migration in migrations[:2]:
            migration.upgrade()
        for name, status in [('pipeline_deliveries', 'succeeded'), ('pipeline_route_receipts', 'forward')]:
            conn.execute(
                sa.text(
                    f'INSERT INTO {name} (workspace_uuid, instance_uuid, placement_generation, query_uuid, '
                    'payload_digest, owner, status) VALUES (:w, :i, 1, :q, :d, :o, :s)'
                ),
                dict(w='workspace', i='instance', q='legacy', d='0' * 64, o='owner', s=status),
            )
        migrations[2].upgrade()
        for name, status in [('pipeline_deliveries', 'succeeded'), ('pipeline_route_receipts', 'forward')]:
            assert conn.execute(sa.text(f'SELECT query_uuid FROM {name}')).scalar_one() == 'legacy'
            columns = {item['name']: item for item in sa.inspect(conn).get_columns(name)}
            assert columns['instance_uuid']['type'].length == columns['query_uuid']['type'].length == 255
            assert columns['workspace_uuid']['type'].length == 36
            conn.execute(
                sa.text(
                    f'INSERT INTO {name} (workspace_uuid, instance_uuid, placement_generation, query_uuid, '
                    'payload_digest, owner, status) VALUES (:w, :i, 1, :q, :d, :o, :s)'
                ),
                dict(w='workspace', i='instance_' + 'a' * 36, q='debug:' + 'b' * 73, d='1' * 64, o='owner', s=status),
            )
        with pytest.raises(RuntimeError, match='extended receipt identifiers'):
            migrations[2].downgrade()
