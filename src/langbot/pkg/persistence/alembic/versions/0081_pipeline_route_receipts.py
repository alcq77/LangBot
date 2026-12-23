"""Add tenant-scoped durable pipeline admission routing receipts."""

from alembic import op
import sqlalchemy as sa

revision = '0081_pipeline_route_receipts'
down_revision = '0080_pipeline_deliveries'
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    if not sa.inspect(conn).has_table('pipeline_route_receipts'):
        op.create_table(
            'pipeline_route_receipts',
            sa.Column('workspace_uuid', sa.String(36), primary_key=True),
            sa.Column('instance_uuid', sa.String(36), primary_key=True),
            sa.Column('placement_generation', sa.Integer, primary_key=True),
            sa.Column('query_uuid', sa.String(36), primary_key=True),
            sa.Column('payload_digest', sa.String(64), nullable=False),
            sa.Column('owner', sa.String(36), nullable=False),
            sa.Column('status', sa.String(20), nullable=False),
            sa.Column('reason', sa.String(100), nullable=True),
            sa.Column('created_at', sa.DateTime, nullable=False, server_default=sa.func.now()),
            sa.Column('updated_at', sa.DateTime, nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint(
                "status IN ('routing','forward','steered','unknown')", name='ck_pipeline_route_receipt_status'
            ),
        )
    if conn.dialect.name == 'postgresql':
        op.execute('ALTER TABLE pipeline_route_receipts ENABLE ROW LEVEL SECURITY')
        op.execute('ALTER TABLE pipeline_route_receipts FORCE ROW LEVEL SECURITY')
        op.execute('DROP POLICY IF EXISTS langbot_workspace_isolation ON pipeline_route_receipts')
        op.execute("""CREATE POLICY langbot_workspace_isolation ON pipeline_route_receipts
            USING (workspace_uuid::text = NULLIF(current_setting('langbot.workspace_uuid', true), ''))
            WITH CHECK (workspace_uuid::text = NULLIF(current_setting('langbot.workspace_uuid', true), ''))""")


def downgrade() -> None:
    conn = op.get_bind()
    if not sa.inspect(conn).has_table('pipeline_route_receipts'):
        return
    if conn.dialect.name == 'postgresql':
        op.execute('SET LOCAL row_security = off')
    if conn.execute(sa.text('SELECT 1 FROM pipeline_route_receipts LIMIT 1')).first():
        raise RuntimeError('Export and remove pipeline route receipts before downgrade')
    op.drop_table('pipeline_route_receipts')
