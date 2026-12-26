"""Add interviews, and record how each resume analysis was produced. Nothing is removed."""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Every row that exists now was scored at random by the old code, so label it "simulated".
    op.add_column("analyses", sa.Column("method", sa.String(20), nullable=False, server_default="simulated"))
    op.add_column("analyses", sa.Column("checks_json", sa.Text))
    op.create_index("ix_analyses_user_id", "analyses", ["user_id"])

    op.create_table(
        "interview_sessions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(100), nullable=False),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("difficulty", sa.String(10), nullable=False),
        sa.Column("experience_level", sa.String(10), nullable=False),
        sa.Column("tech_stack_json", sa.Text, nullable=False),
        sa.Column("status", sa.String(15), nullable=False),
        sa.Column("evaluator", sa.String(20), nullable=False),
        sa.Column("overall_score", sa.Float),
        sa.Column("dimension_scores_json", sa.Text),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("completed_at", sa.DateTime),
    )
    op.create_index("ix_interview_sessions_user_id", "interview_sessions", ["user_id"])
    op.create_table(
        "interview_questions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("session_id", sa.Integer, sa.ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("question_key", sa.String(60), nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("topic", sa.String(60), nullable=False),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("difficulty", sa.String(10), nullable=False),
        sa.Column("concepts_json", sa.Text, nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("answer_text", sa.Text),
        sa.Column("duration_seconds", sa.Integer),
        sa.Column("audio_file", sa.String(80)),
        sa.Column("audio_mime", sa.String(40)),
        sa.Column("score", sa.Float),
        sa.Column("evaluation_json", sa.Text),
        sa.Column("answered_at", sa.DateTime),
        sa.UniqueConstraint("session_id", "position"),
    )
    op.create_index("ix_interview_questions_session_id", "interview_questions", ["session_id"])


def downgrade() -> None:
    op.drop_table("interview_questions")
    op.drop_table("interview_sessions")
    op.drop_index("ix_analyses_user_id", "analyses")
    op.drop_column("analyses", "checks_json")
    op.drop_column("analyses", "method")
