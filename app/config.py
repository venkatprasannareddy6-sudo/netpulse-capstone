import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def signing_secret() -> str:
    configured = os.environ.get("JWT_SECRET_KEY")
    if configured:
        if len(configured.encode()) < 32:
            raise ValueError("JWT_SECRET_KEY must contain at least 32 bytes")
        return configured
    path = ROOT / ".jwt_secret"
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        secret = path.read_text(encoding="utf-8").strip()
    else:
        secret = secrets.token_urlsafe(48)
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            file.write(secret)
    if len(secret.encode()) < 32:
        raise ValueError("Local JWT signing secret is missing or too short")
    return secret


JWT_SECRET_KEY = signing_secret()
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = 30
CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
