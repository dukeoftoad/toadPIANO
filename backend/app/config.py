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


# ---------------------------------------------------------------------------
# Z.ai AI Tools gateway (ai-gateway/, the Node service wrapping z-ai-web-dev-sdk)
# The backend never holds Z.ai credentials itself; it calls the gateway.
# See docs/zai-integration.md (architecture) and docs/zai-token-qa.md (token Q/A).
# ---------------------------------------------------------------------------
ZAI_GATEWAY_URL = os.getenv("ZAI_GATEWAY_URL", "http://127.0.0.1:8090")
ZAI_GATEWAY_TOKEN = os.getenv("ZAI_GATEWAY_TOKEN", "")
ZAI_GATEWAY_TIMEOUT_S = float(os.getenv("ZAI_GATEWAY_TIMEOUT_S", "45"))


def get_zai_gateway_settings() -> tuple[str, str, float]:
    """(base_url, bearer_token, timeout_seconds) for the ai-gateway service.

    Read live from env so tests can point the backend at a stub gateway.
    """
    url = os.getenv("ZAI_GATEWAY_URL", "http://127.0.0.1:8090")
    token = os.getenv("ZAI_GATEWAY_TOKEN", "")
    timeout = float(os.getenv("ZAI_GATEWAY_TIMEOUT_S", "45"))
    return url.rstrip("/"), token, timeout
