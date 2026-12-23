"""Transaction-local serialization anchors for Workspace resource admission."""

import sqlalchemy as sa

from .base import Base


class WorkspaceResourceAdmission(Base):
    """One row per Workspace and bounded quota bucket; not a usage counter."""

    __tablename__ = 'workspace_resource_admissions'
    workspace_uuid = sa.Column(sa.String(36), sa.ForeignKey('workspaces.uuid', ondelete='CASCADE'), primary_key=True)
    bucket = sa.Column(sa.String(32), primary_key=True)
    __table_args__ = (
        sa.CheckConstraint(
            "bucket IN ('bots','processors','pipelines','workflows','knowledge_bases','extensions')",
            name='ck_workspace_resource_admission_bucket',
        ),
    )
