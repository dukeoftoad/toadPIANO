import os
from pathlib import Path

APP_NAME = "Piano Learning Intelligence API"
APP_VERSION = "1.0.0"  # Complete Phases 0–11 implementation

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "piano_intelligence.db"


def get_db_path() -> Path:
    env_path = os.getenv("PIANO_DB_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH
