
# 配置文件
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

# --- Data sources ---
FINNHUB_API_KEY = os.environ.get("FINNHUB_API_KEY", "")
SEC_EDGAR_USER_AGENT = os.environ.get("SEC_EDGAR_USER_AGENT", "MarketSentiment admin@example.com")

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

