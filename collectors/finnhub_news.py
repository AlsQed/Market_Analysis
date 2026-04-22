"""Finnhub news collector (incremental)."""
import logging
import time
from datetime import datetime, timedelta

import finnhub

from config import (
    FINNHUB_API_KEY,
    FINNHUB_RATE_LIMIT_MAX_CALLS,
    FINNHUB_RATE_LIMIT_PERIOD_SECONDS,
    INCREMENTAL_SAFETY_MARGIN_MINUTES,
)
from collectors.rate_limiter import RateLimiter

log = logging.getLogger(__name__)

_RATE_LIMITER = RateLimiter(
    max_calls=FINNHUB_RATE_LIMIT_MAX_CALLS,
    period_seconds=FINNHUB_RATE_LIMIT_PERIOD_SECONDS,
)


def get_rate_limiter():
    return _RATE_LIMITER


def _client():
    return finnhub.Client(api_key=FINNHUB_API_KEY)


def _request_with_retry(callable_obj, *args, retries=3, delay_seconds=2, **kwargs):
    last_error = None
    for attempt in range(1, retries + 1):
        try:
            _RATE_LIMITER.acquire()
            return callable_obj(*args, **kwargs)
        except Exception as e:
            last_error = e
            if attempt == retries:
                break
            log.warning("Finnhub request failed (%d/%d): %s", attempt, retries, e)
            time.sleep(delay_seconds)
    raise last_error


def fetch_news(tickers=None, since=None, days_back=3, max_per_ticker=30, seen_ids=None):
    if not FINNHUB_API_KEY:
        log.error("FINNHUB_API_KEY is empty.")
        return [], {}
    if not tickers:
        log.warning("No tickers provided; skip fetch.")
        return [], {}

    since = since or {}
    seen_ids = seen_ids or set()
    safety = timedelta(minutes=INCREMENTAL_SAFETY_MARGIN_MINUTES)
    now = datetime.utcnow()
    today_str = now.strftime("%Y-%m-%d")

    client = _client()
    out = []
    fetched_until = {}

    for ticker in tickers:
        last = since.get(ticker)
        if last:
            from_dt = last - safety
        else:
            from_dt = now - timedelta(days=days_back)
        min_ts = from_dt.timestamp()
        from_str = from_dt.strftime("%Y-%m-%d")

        try:
            items = _request_with_retry(
                client.company_news, ticker, _from=from_str, to=today_str
            )
        except Exception as e:
            log.error("fetch failed for %s: %s", ticker, e)
            continue

        kept = []
        for item in items:
            ts = item.get("datetime", 0)
            if ts < min_ts:
                continue
            nid = item.get("id")
            if nid is None:
                continue
            if str(nid) in seen_ids:
                continue
            kept.append(item)
        kept.sort(key=lambda x: x.get("datetime", 0), reverse=True)
        kept = kept[:max_per_ticker]

        for item in kept:
            related = item.get("related", "")
            related_tickers = (
                [t.strip() for t in related.split(",") if t.strip()] if related else []
            )
            if not related_tickers:
                related_tickers = [ticker]
            out.append({
                "id": str(item.get("id")),
                "source": "finnhub",
                "headline": item.get("headline", ""),
                "summary": item.get("summary", ""),
                "url": item.get("url", ""),
                "published": datetime.fromtimestamp(item.get("datetime", 0)).isoformat(),
                "related_tickers": related_tickers,
            })

        fetched_until[ticker] = now

    seen_run = set()
    deduped = []
    for item in out:
        if item["id"] in seen_run:
            continue
        seen_run.add(item["id"])
        deduped.append(item)

    return deduped, fetched_until
