
# 配置文件
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")


def _load_local_env() -> None:
    """Load key-value pairs from .env into process env if not already set."""
    env_path = os.path.join(BASE_DIR, ".env")
    if not os.path.exists(env_path):
        return

    with open(env_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


_load_local_env()

# --- Data sources ---
FINNHUB_API_KEY = os.environ.get("FINNHUB_API_KEY", "")

# --- NLP models ---
FINBERT_MODEL = "ProsusAI/finbert"
SPACY_MODEL = "en_core_web_sm"

# --- Email notification ---
SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "465"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
NOTIFY_RECIPIENTS = [
    r.strip() for r in os.environ.get("NOTIFY_RECIPIENTS", "").split(",") if r.strip()
]

# --- Alert thresholds ---
ALERT_THRESHOLDS = {
    "sector_sentiment_shift": 0.4,   # sector score swing between days
    "high_impact_confidence": 0.95,  # FinBERT confidence to trigger alert
    "cooldown_hours": 6,             # min hours between repeated alerts per sector
}

