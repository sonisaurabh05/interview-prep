"""Tests run against a temporary database and upload folder, never the real ones."""
import io
import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="interview-prep-tests-"))
os.environ.update(
    ENVIRONMENT="test",
    JWT_SECRET_KEY="test-secret-that-is-longer-than-32-characters",
    # Set TEST_DATABASE_URL to an EMPTY PostgreSQL database to run the same tests there.
    DATABASE_URL=os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{_TMP / 'test.db'}",
    UPLOAD_DIR=str(_TMP / "uploads"),
    CORS_ORIGINS="http://localhost:5173",
    RATE_LIMIT_ENABLED="false",
    # Blank values also stop a real key in backend/.env from being used.
    AI_PROVIDER="none", GEMINI_API_KEY="", OPENAI_API_KEY="", ANTHROPIC_API_KEY="", AI_BASE_URL="", AI_MODEL="",
    AI_FREE_TIER_ONLY="true", AI_REASONING="low", AI_MAX_RETRIES="1", AI_TIMEOUT_SECONDS="45", AI_MAX_OUTPUT_TOKENS="4096",
    AI_MAX_INPUT_CHARS="24000", AI_DAILY_CALLS_PER_USER="100", AI_DAILY_BUDGET_USD="1",
    LOG_LEVEL="ERROR",
)

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.services.ai import client as ai_client
from app.services.ai import providers
from tests.fake_ai import FakeGemini

BACKEND = Path(__file__).resolve().parents[1]
UPLOADS = _TMP / "uploads"
PASSWORD = "correct-horse-9"

RESUME_LINES = [
    "Asha Example", "asha@example.com | +91 98765 43210",
    "Experience",
    "• Built a React and JavaScript dashboard used by 1,200+ customers",
    "• Developed REST API services in Node.js and Express, reduced latency by 40%",
    "• Led migration of HTML and CSS to Tailwind, improved load time by 25%",
    "• Automated deployments and delivered 12 releases for the platform team",
    "• Implemented React components and wrote JavaScript unit tests",
    "Education", "B.Tech in Computer Science",
    "Skills", "JavaScript, React, Node.js, HTML, CSS, SQL",
    "Projects", "Portfolio site built with React",
] + ["Worked with designers and engineers to plan, build and support features for users."] * 15


@pytest.fixture(scope="session", autouse=True)
def _database():
    command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """No test may reach a real AI provider."""
    def refuse(request):
        raise AssertionError(f"A test tried to call {request.url}")
    monkeypatch.setattr(providers, "transport", httpx.MockTransport(refuse))
    monkeypatch.setattr(ai_client, "RETRY_PAUSE_SECONDS", 0)
    ai_client._paused.clear()


@pytest.fixture
def ai(monkeypatch):
    """Switches AI on, with Gemini's side of the conversation played by a script."""
    settings = get_settings()
    monkeypatch.setattr(settings, "ai_provider", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr("test-key-123"))
    fake = FakeGemini()
    monkeypatch.setattr(providers, "transport", httpx.MockTransport(fake))
    return fake


@pytest.fixture
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def new_user(client):
    """Returns a function that registers a user and gives back their auth headers."""
    counter = iter(range(1000))

    def make(name="Asha Example"):
        email = f"user{next(counter)}-{os.urandom(4).hex()}@example.com"
        body = client.post("/api/v1/auth/signup", json={"full_name": name, "email": email, "password": PASSWORD}).json()
        return {"headers": {"Authorization": f"Bearer {body['access_token']}"}, "email": email, **body}

    return make


@pytest.fixture
def user(new_user):
    return new_user()


@pytest.fixture
def auth(user):
    return user["headers"]


@pytest.fixture(scope="session")
def resume_docx() -> bytes:
    from docx import Document

    doc = Document()
    for line in RESUME_LINES:
        doc.add_paragraph(line)
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


@pytest.fixture(scope="session")
def resume_pdf() -> bytes:
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    page = canvas.Canvas(buffer)
    for i, line in enumerate(RESUME_LINES):
        page.drawString(50, 800 - i * 18, line)
    page.save()
    return buffer.getvalue()
