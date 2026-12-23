"""Create tenant-owned resource quota serialization anchors."""

from alembic import op
import sqlalchemy as sa

revision = '0082_resource_admissions'
down_revision = '0081_pipeline_route_receipts'
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    if not sa.inspect(conn).has_table('workspace_resource_admissions'):
        op.create_table(
            'workspace_resource_admissions',
            sa.Column(
                'workspace_uuid', sa.String(36), sa.ForeignKey('workspaces.uuid', ondelete='CASCADE'), primary_key=True
            ),
            sa.Column('bucket', sa.String(32), primary_key=True),
            sa.CheckConstraint(
                "bucket IN ('bots','processors','pipelines','workflows','knowledge_bases','extensions')",
                name='ck_workspace_resource_admission_bucket',
            ),
        )
    if conn.dialect.name == 'postgresql':
        op.execute('ALTER TABLE workspace_resource_admissions ENABLE ROW LEVEL SECURITY')
        op.execute('ALTER TABLE workspace_resource_admissions FORCE ROW LEVEL SECURITY')
        op.execute('DROP POLICY IF EXISTS langbot_workspace_isolation ON workspace_resource_admissions')
        op.execute("""CREATE POLICY langbot_workspace_isolation ON workspace_resource_admissions
            USING (workspace_uuid::text = NULLIF(current_setting('langbot.workspace_uuid', true), ''))
            WITH CHECK (workspace_uuid::text = NULLIF(current_setting('langbot.workspace_uuid', true), ''))""")


def downgrade() -> None:
    # No counts/business data to export. Stop newer application writers before
    # downgrading; quota locks are transaction-bound and must not be in use.
    if sa.inspect(op.get_bind()).has_table('workspace_resource_admissions'):
        op.drop_table('workspace_resource_admissions')
