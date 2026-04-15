"""
Finnhub news collector.
Fetches company news and general market news via the Finnhub REST API.
"""
import finnhub
import logging
import time
from datetime import datetime, timedelta
from config import FINNHUB_API_KEY

log = logging.getLogger(__name__)


def _client():
    return finnhub.Client(api_key=FINNHUB_API_KEY)


def _request_with_retry(callable_obj, *args, retries=3, delay_seconds=2, **kwargs):
    """Retry transient API failures a few times before surfacing the error."""
    last_error = None
    for attempt in range(1, retries + 1):
        try:
            return callable_obj(*args, **kwargs)
        except Exception as e:
            last_error = e
            if attempt == retries:
                break
            log.warning("Finnhub request failed (attempt %d/%d): %s", attempt, retries, e)
            time.sleep(delay_seconds)
    raise last_error


def fetch_news(tickers=None, category="general", days_back=3, max_count=50):
    """
    Return a list of news dicts.

    If *tickers* is provided, fetch company-specific news for each ticker.
    Otherwise fetch general market news for *category* (general / forex / crypto / merger).
    """
    if not FINNHUB_API_KEY:
        log.error("FINNHUB_API_KEY is empty. Set it in environment or .env.")
        return []

    client = _client()
    today = datetime.now().strftime("%Y-%m-%d")
    from_date = (datetime.now() - timedelta(days=days_back)).strftime("%Y-%m-%d")
    raw_items = []

    if tickers:
        for ticker in tickers:
            try:
                items = _request_with_retry(client.company_news, ticker, _from=from_date, to=today)
            except Exception as e:
                log.error("Failed to fetch Finnhub company news for %s: %s", ticker, e)
                continue
            for item in items:
                item["_ticker"] = ticker
            raw_items.extend(items)
    else:
        try:
            raw_items = _request_with_retry(client.general_news, category, min_id=0)
        except Exception as e:
            log.error("Failed to fetch Finnhub general news: %s", e)
            return []

    news_data = []
    seen_ids = set()
    for item in raw_items:
        nid = item.get("id")
        if nid in seen_ids:
            continue
        seen_ids.add(nid)

        related = item.get("related", "")
        related_tickers = [t.strip() for t in related.split(",") if t.strip()] if related else []
        if not related_tickers and "_ticker" in item:
            related_tickers = [item["_ticker"]]

        news_data.append({
            "id": str(nid),
            "source": "finnhub",
            "headline": item.get("headline", ""),
            "summary": item.get("summary", ""),
            "url": item.get("url", ""),
            "published": datetime.fromtimestamp(item.get("datetime", 0)).isoformat(),
            "related_tickers": related_tickers,
        })
        if len(news_data) >= max_count:
            break

    return news_data


if __name__ == "__main__":
    for n in fetch_news(tickers=["AAPL"], max_count=3):
        print(n["headline"])
