"""
Alert rule engine.
Evaluates sector sentiment and individual news to decide which alerts to fire.
"""
import os
import json
import time
from config import ALERT_THRESHOLDS, DATA_DIR

_COOLDOWN_FILE = os.path.join(DATA_DIR, ".alert_cooldowns.json")


def _load_cooldowns() -> dict:
    if os.path.exists(_COOLDOWN_FILE):
        with open(_COOLDOWN_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_cooldowns(data: dict):
    with open(_COOLDOWN_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f)


def _is_cooled_down(key: str, cooldowns: dict) -> bool:
    last = cooldowns.get(key, 0)
    hours = ALERT_THRESHOLDS.get("cooldown_hours", 6)
    return (time.time() - last) < hours * 3600


def evaluate_alerts(sector_sentiment: list[dict],
                    prev_sector_sentiment: list[dict] | None,
                    news_list: list[dict]) -> list[dict]:
    """
    Return a list of alert dicts: {"type", "severity", "message", "details"}.
    """
    alerts = []
    cooldowns = _load_cooldowns()
    shift_threshold = ALERT_THRESHOLDS.get("sector_sentiment_shift", 0.4)
    confidence_threshold = ALERT_THRESHOLDS.get("high_impact_confidence", 0.95)

    # --- Rule 1: Sector sentiment shift ---
    if prev_sector_sentiment:
        prev_map = {s["sector"]: s["sentiment_score"] for s in prev_sector_sentiment}
        for s in sector_sentiment:
            prev_score = prev_map.get(s["sector"])
            if prev_score is None:
                continue
            delta = s["sentiment_score"] - prev_score
            if abs(delta) >= shift_threshold:
                key = f"sector_shift_{s['sector']}"
                if not _is_cooled_down(key, cooldowns):
                    direction = "surged" if delta > 0 else "dropped"
                    alerts.append({
                        "type": "sector_shift",
                        "severity": "high",
                        "message": f"{s['sector']} sentiment {direction} by {delta:+.2f}",
                        "details": {"sector": s["sector"], "previous": prev_score,
                                    "current": s["sentiment_score"], "delta": round(delta, 4)},
                    })
                    cooldowns[key] = time.time()

    # --- Rule 2: High-impact individual news ---
    for item in news_list:
        sent = item.get("sentiment", {})
        conf = sent.get("score", 0.0)
        if conf >= confidence_threshold and sent.get("label") != "neutral":
            key = f"high_impact_{item.get('id', '')}"
            if not _is_cooled_down(key, cooldowns):
                alerts.append({
                    "type": "high_impact_news",
                    "severity": "medium",
                    "message": f"[{sent['label'].upper()}] {item.get('headline', '')}",
                    "details": {"id": item.get("id"), "confidence": conf,
                                "tickers": item.get("tickers", [])},
                })
                cooldowns[key] = time.time()

    # --- Rule 3: SEC 8-K filing ---
    for item in news_list:
        if item.get("source") == "sec_edgar" and item.get("filing_type") == "8-K":
            key = f"sec_8k_{item.get('id', '')}"
            if not _is_cooled_down(key, cooldowns):
                alerts.append({
                    "type": "sec_8k_filing",
                    "severity": "medium",
                    "message": f"SEC 8-K: {item.get('headline', '')}",
                    "details": {"id": item.get("id"),
                                "tickers": item.get("tickers", [])},
                })
                cooldowns[key] = time.time()

    _save_cooldowns(cooldowns)
    return alerts
