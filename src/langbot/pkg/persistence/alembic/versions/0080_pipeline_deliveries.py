"""Add tenant-scoped durable pipeline delivery receipts."""

from alembic import op
import sqlalchemy as sa

revision = '0080_pipeline_deliveries'
down_revision = '0079_knowledge_retain_originals'
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    if not sa.inspect(conn).has_table('pipeline_deliveries'):
        op.create_table(
            'pipeline_deliveries',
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
                "status IN ('running','succeeded','failed','cancelled','unknown')", name='ck_pipeline_delivery_status'
            ),
        )
    if conn.dialect.name == 'postgresql':
        op.execute('ALTER TABLE pipeline_deliveries ENABLE ROW LEVEL SECURITY')
        op.execute('ALTER TABLE pipeline_deliveries FORCE ROW LEVEL SECURITY')
        op.execute('DROP POLICY IF EXISTS langbot_workspace_isolation ON pipeline_deliveries')
        op.execute("""CREATE POLICY langbot_workspace_isolation ON pipeline_deliveries
            USING (workspace_uuid::text = NULLIF(current_setting('langbot.workspace_uuid', true), ''))
            WITH CHECK (workspace_uuid::text = NULLIF(current_setting('langbot.workspace_uuid', true), ''))""")


def downgrade() -> None:
    conn = op.get_bind()
    if not sa.inspect(conn).has_table('pipeline_deliveries'):
        return
    if conn.dialect.name == 'postgresql':
        op.execute('SET LOCAL row_security = off')
    if conn.execute(sa.text('SELECT 1 FROM pipeline_deliveries LIMIT 1')).first():
        raise RuntimeError('Export and remove pipeline delivery receipts before downgrade')
    op.drop_table('pipeline_deliveries')
