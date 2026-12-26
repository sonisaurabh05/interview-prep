"""Create backend/.env with a random secret, if it does not exist yet."""
import secrets
from pathlib import Path

folder = Path(__file__).resolve().parent
env = folder / ".env"
if not env.exists():
    template = (folder / ".env.example").read_text(encoding="utf-8")
    env.write_text(template.replace("JWT_SECRET_KEY=\n", f"JWT_SECRET_KEY={secrets.token_hex(32)}\n"), encoding="utf-8")
    env.chmod(0o600)
    print("Created backend/.env with a new secret key")
