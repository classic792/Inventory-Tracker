import os
from pathlib import Path

from dotenv import load_dotenv


def get_database_url() -> str:
    load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("Set DATABASE_URL in the environment or backend/.env.")
    return url
