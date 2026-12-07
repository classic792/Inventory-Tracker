import os
from pathlib import Path

from dotenv import load_dotenv


def get_database_url() -> str:
    load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)
    url = os.environ.get("DATABASE_URL")
    return url or "sqlite:///./inventory.db"


def get_jwt_secret() -> str:
    return os.environ.get("JWT_SECRET_KEY", "development-only-change-me")


def get_jwt_algorithm() -> str:
    return os.environ.get("JWT_ALGORITHM", "HS256")


def get_access_token_expire_minutes() -> int:
    return int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
