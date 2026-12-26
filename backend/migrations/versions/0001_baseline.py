"""The schema the Flask application created. On its existing database this changes nothing."""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("users"):
        return
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255)),
        sa.Column("oauth_provider", sa.String(50)),
        sa.Column("oauth_id", sa.String(255)),
        sa.Column("target_role", sa.String(100)),
        sa.Column("avatar_initials", sa.String(4)),
        sa.Column("created_at", sa.DateTime),
        sa.Column("updated_at", sa.DateTime),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_table(
        "user_settings",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False, unique=True),
        sa.Column("dark_mode", sa.Boolean),
        sa.Column("email_notifications", sa.Boolean),
        sa.Column("compact_sidebar", sa.Boolean),
        sa.Column("updated_at", sa.DateTime),
    )
    op.create_table(
        "analyses",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("role", sa.String(100), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("file_path", sa.String(500)),
        *[sa.Column(n, sa.Float) for n in ("overall_score", "ats_score", "keyword_match", "formatting_score")],
        *[sa.Column(f"{n}_json", sa.Text) for n in
          ("skills", "technical_questions", "hr_questions", "tips", "plan", "plan_progress")],
        sa.Column("created_at", sa.DateTime),
        sa.Column("updated_at", sa.DateTime),
    )


def downgrade() -> None:
    # Deliberately empty: dropping these tables would delete every user.
    pass
