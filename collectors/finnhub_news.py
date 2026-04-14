"""
Finnhub news collector.
Fetches company news and general market news via the Finnhub REST API.
"""
import finnhub
from datetime import datetime, timedelta
from config import FINNHUB_API_KEY


def _client():
    return finnhub.Client(api_key=FINNHUB_API_KEY)


def fetch_news(tickers=None, category="general", days_back=3, max_count=50):
    """
    Return a list of news dicts.

    If *tickers* is provided, fetch company-specific news for each ticker.
    Otherwise fetch general market news for *category* (general / forex / crypto / merger).
    """
    client = _client()
    today = datetime.now().strftime("%Y-%m-%d")
    from_date = (datetime.now() - timedelta(days=days_back)).strftime("%Y-%m-%d")
    raw_items = []

    if tickers:
        for ticker in tickers:
            items = client.company_news(ticker, _from=from_date, to=today)
            for item in items:
                item["_ticker"] = ticker
            raw_items.extend(items)
    else:
        raw_items = client.general_news(category, min_id=0)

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
