import secrets
from pathlib import Path

from dotenv import load_dotenv
import os

load_dotenv()

JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 30
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not JWT_SECRET_KEY:
    JWT_SECRET_KEY = secrets.token_urlsafe(48)
    env_path = Path(__file__).resolve().parent.parent / ".env"
    existing = env_path.read_text(encoding="utf-8") if env_path.exists() else ""
    env_path.write_text(f'{existing.rstrip()}\nJWT_SECRET_KEY={JWT_SECRET_KEY}\n' if existing else f'JWT_SECRET_KEY={JWT_SECRET_KEY}\n', encoding="utf-8")

CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)
