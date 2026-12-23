"""Align durable receipt identity widths with Core's existing identifier formats."""

from alembic import op
import sqlalchemy as sa

revision = '0083_pipeline_receipt_width'
down_revision = '0082_resource_admissions'
branch_labels = None
depends_on = None

_TABLES = ('pipeline_deliveries', 'pipeline_route_receipts')
_COLUMNS = ('instance_uuid', 'query_uuid')


def _resize(old: int, new: int) -> None:
    for table in _TABLES:
        with op.batch_alter_table(table) as batch:
            for column in _COLUMNS:
                batch.alter_column(column, existing_type=sa.String(old), type_=sa.String(new), existing_nullable=False)


def upgrade() -> None:
    # Core's default instance id is 'instance_' + UUID; debug query ids likewise
    # contain prefixes and more than one UUID. Keep workspace keys unchanged so
    # the existing forced-RLS policy and tenant identity remain intact.
    _resize(36, 255)


def downgrade() -> None:
    conn = op.get_bind()
    for table in _TABLES:
        for column in _COLUMNS:
            if conn.execute(sa.text(f'SELECT 1 FROM {table} WHERE length({column}) > 36 LIMIT 1')).first():
                raise RuntimeError('Export and remove extended receipt identifiers before downgrade')
    _resize(255, 36)
