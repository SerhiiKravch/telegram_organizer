"""Persist one resumable conversation draft per owner."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003_drafts"
down_revision = "0002_tasks"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conversation_drafts",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            unique=True,
        ),
        sa.Column("flow", sa.String(), nullable=False),
        sa.Column("step", sa.String(), nullable=False),
        sa.Column("validated_fields", JSONB(), nullable=False),
        sa.Column(
            "version", sa.BigInteger(), server_default=sa.text("0"), nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "flow IN ('create', 'edit', 'archive', 'complete')",
            name="ck_conversation_drafts_flow",
        ),
        sa.CheckConstraint("btrim(step) <> ''", name="ck_conversation_drafts_step"),
        sa.CheckConstraint(
            "jsonb_typeof(validated_fields) = 'object'",
            name="ck_conversation_drafts_fields",
        ),
        sa.CheckConstraint("version >= 0", name="ck_conversation_drafts_version"),
    )


def downgrade() -> None:
    op.drop_table("conversation_drafts")
