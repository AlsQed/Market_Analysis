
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

# --- Portfolio workflow ---
DEFAULT_HOLDINGS_FILE = os.environ.get(
    "HOLDINGS_FILE", os.path.join(BASE_DIR, "holdings.csv")
)
# 首次/全量抓取窗口：按天回看
NEWS_DAYS_BACK = int(os.environ.get("NEWS_DAYS_BACK", "3"))
# 单 ticker 单轮最大新闻条数（替换旧的全局 MAX_NEWS_COUNT）
MAX_NEWS_PER_TICKER = int(os.environ.get("MAX_NEWS_PER_TICKER", "30"))
# 增量抓取相对 last_run 的回溯安全边界（分钟），用于覆盖上游延迟
INCREMENTAL_SAFETY_MARGIN_MINUTES = int(
    os.environ.get("INCREMENTAL_SAFETY_MARGIN_MINUTES", "10")
)
# seen_news.json 中保留多少天内的 id（防止文件无限膨胀）
SEEN_NEWS_RETENTION_DAYS = int(os.environ.get("SEEN_NEWS_RETENTION_DAYS", "7"))

# 轮询调度：core 标的每轮必抓；normal 标的分 N 组轮转
ROUND_ROBIN_GROUPS = int(os.environ.get("ROUND_ROBIN_GROUPS", "4"))
# core 标的的判定：持仓权重前 N 名
CORE_TOP_N = int(os.environ.get("CORE_TOP_N", "10"))

# Finnhub 限速（免费档 60 req/min，留 5 余量）
FINNHUB_RATE_LIMIT_MAX_CALLS = int(os.environ.get("FINNHUB_RATE_LIMIT_MAX_CALLS", "55"))
FINNHUB_RATE_LIMIT_PERIOD_SECONDS = int(
    os.environ.get("FINNHUB_RATE_LIMIT_PERIOD_SECONDS", "60")
)

# 状态文件目录
STATE_DIR = os.path.join(DATA_DIR, "state")

# --- NLP models ---
FINBERT_MODEL = os.environ.get("FINBERT_MODEL", "ProsusAI/finbert")
FINBERT_LOCAL_MODEL_DIR = os.environ.get("FINBERT_LOCAL_MODEL_DIR", "")
FINBERT_LOCAL_ONLY = os.environ.get("FINBERT_LOCAL_ONLY", "false").strip().lower() in {
    "1", "true", "yes", "on"
}
SPACY_MODEL = os.environ.get("SPACY_MODEL", "en_core_web_sm")
ENABLE_ENTITY_TICKER_MAPPING = os.environ.get(
    "ENABLE_ENTITY_TICKER_MAPPING", "false"
).strip().lower() in {"1", "true", "yes", "on"}

