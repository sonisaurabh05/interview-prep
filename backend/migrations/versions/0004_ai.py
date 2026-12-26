"""Add AI interviews, resume assessments and usage records. Nothing is changed or removed."""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

COLUMNS = {
    "interview_sessions": [
        # Every interview that exists now came from the question bank and was scored by rules.
        lambda: sa.Column("mode", sa.String(10), nullable=False, server_default="bank"),
        lambda: sa.Column("planned_count", sa.Integer),
        lambda: sa.Column("topics_json", sa.Text),
        lambda: sa.Column("report_status", sa.String(10)),
        lambda: sa.Column("report_error", sa.String(200)),
        lambda: sa.Column("report_started_at", sa.DateTime),
        lambda: sa.Column("report_json", sa.Text),
    ],
    "interview_questions": [
        lambda: sa.Column("kind", sa.String(10), nullable=False, server_default="main"),
        lambda: sa.Column("evaluation_status", sa.String(10)),
        lambda: sa.Column("evaluation_error", sa.String(200)),
        lambda: sa.Column("evaluation_started_at", sa.DateTime),
    ],
    "analyses": [
        lambda: sa.Column("job_description", sa.Text),
        lambda: sa.Column("ai_status", sa.String(10)),
        lambda: sa.Column("ai_error", sa.String(200)),
        lambda: sa.Column("ai_started_at", sa.DateTime),
        lambda: sa.Column("ai_json", sa.Text),
    ],
}


def upgrade() -> None:
    for table, columns in COLUMNS.items():
        for column in columns:
            op.add_column(table, column())
    op.create_table(
        "ai_calls",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("operation", sa.String(30), nullable=False),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("model", sa.String(80), nullable=False),
        sa.Column("outcome", sa.String(30), nullable=False),
        sa.Column("input_tokens", sa.Integer, nullable=False),
        sa.Column("output_tokens", sa.Integer, nullable=False),
        sa.Column("estimated_cost_usd", sa.Float),
        sa.Column("duration_ms", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_ai_calls_user_id", "ai_calls", ["user_id"])
    op.create_index("ix_ai_calls_created_at", "ai_calls", ["created_at"])


def downgrade() -> None:
    op.drop_table("ai_calls")
    for table, columns in COLUMNS.items():
        for column in reversed(columns):
            op.drop_column(table, column().name)
