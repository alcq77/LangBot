"""Independent admission routing receipts for the durable pipeline queue."""

import sqlalchemy as sa

from .base import Base


class PipelineRouteReceipt(Base):
    """Distinct from execution receipts: an ingress delivery can forward safely."""

    __tablename__ = 'pipeline_route_receipts'
    workspace_uuid = sa.Column(sa.String(36), primary_key=True)
    instance_uuid = sa.Column(sa.String(255), primary_key=True)
    placement_generation = sa.Column(sa.Integer, primary_key=True)
    query_uuid = sa.Column(sa.String(255), primary_key=True)
    payload_digest = sa.Column(sa.String(64), nullable=False)
    owner = sa.Column(sa.String(36), nullable=False)
    status = sa.Column(sa.String(20), nullable=False)
    reason = sa.Column(sa.String(100), nullable=True)
    created_at = sa.Column(sa.DateTime, nullable=False, server_default=sa.func.now())
    updated_at = sa.Column(sa.DateTime, nullable=False, server_default=sa.func.now())
    __table_args__ = (
        sa.CheckConstraint(
            "status IN ('routing','forward','steered','unknown')",
            name='ck_pipeline_route_receipt_status',
        ),
    )
