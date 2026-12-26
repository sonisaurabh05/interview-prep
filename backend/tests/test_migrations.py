"""Migrations keep existing rows, can be undone, and match the models."""
import os
import sqlite3
import subprocess
import sys

import pytest

from tests.conftest import BACKEND


@pytest.fixture
def alembic(tmp_path):
    path = tmp_path / "old.db"

    def run(*args):
        env = {**os.environ, "DATABASE_URL": f"sqlite:///{path}"}
        done = subprocess.run([sys.executable, "-m", "alembic", *args], cwd=BACKEND, env=env, capture_output=True, text=True)
        assert done.returncode == 0, done.stderr
    return path, run


def rows(path, query):
    with sqlite3.connect(path) as db:
        return db.execute(query).fetchall()


def test_old_data_survives_up_and_down(alembic):
    path, run = alembic
    run("upgrade", "0001")
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO users (id, full_name, email, password_hash) VALUES (7, 'Old User', 'old@example.com', 'hash')")
        db.execute("INSERT INTO analyses (id, user_id, role, filename) VALUES (3, 7, 'Web Developer', 'cv.pdf')")
    run("upgrade", "head")
    assert rows(path, "SELECT id, full_name, email, password_hash, token_version FROM users") == [(7, "Old User", "old@example.com", "hash", 0)]
    assert rows(path, "SELECT id, user_id, filename, method FROM analyses") == [(3, 7, "cv.pdf", "simulated")]
    run("check")
    run("downgrade", "0001")
    assert rows(path, "SELECT id, email FROM users") == [(7, "old@example.com")]
    assert rows(path, "SELECT id, filename FROM analyses") == [(3, "cv.pdf")]


def test_ai_migration_labels_existing_interviews_as_question_bank(alembic):
    path, run = alembic
    run("upgrade", "0003")
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO users (id, full_name, email) VALUES (1, 'A', 'a@example.com')")
        db.execute("INSERT INTO interview_sessions (id, user_id, role, category, difficulty, experience_level, tech_stack_json, status, "
                   "evaluator, overall_score, created_at) VALUES (1, 1, 'R', 'hr', 'easy', 'mid', '[]', 'completed', 'rule_based', 55, '2026-01-01')")
    run("upgrade", "head")
    assert rows(path, "SELECT mode, overall_score, report_status FROM interview_sessions") == [("bank", 55.0, None)]
    run("downgrade", "0003")
    assert rows(path, "SELECT id, overall_score FROM interview_sessions") == [(1, 55.0)]
