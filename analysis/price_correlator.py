"""
Correlate sentiment scores with actual stock price movements.
"""


def correlate(analyzed_news: list[dict], price_data: dict) -> list[dict]:
    """
    For each ticker that appears in *analyzed_news*, compute an average sentiment
    score and pair it with price data from *price_data*.

    Parameters
    ----------
    analyzed_news : list of news dicts (must have 'tickers', 'sentiment')
    price_data    : dict  ticker -> list of {"date", "close", "change_pct", "volume"}

    Returns
    -------
    list of correlation dicts, one per ticker.
    """
    # Gather sentiment per ticker
    ticker_sent: dict[str, list] = {}
    ticker_sector: dict[str, str] = {}
    for item in analyzed_news:
        sent = item.get("sentiment", {})
        label_val = {"positive": 1.0, "neutral": 0.0, "negative": -1.0}.get(
            sent.get("label", "neutral"), 0.0
        )
        conf = sent.get("score", 0.0)
        for t in item.get("tickers", []):
            ticker_sent.setdefault(t, []).append(label_val * conf)
            if t not in ticker_sector:
                sectors = item.get("sectors", [])
                ticker_sector[t] = sectors[0] if sectors else "Unknown"

    results = []
    for ticker, scores in ticker_sent.items():
        avg_sent = round(sum(scores) / len(scores), 4) if scores else 0.0
        prices = price_data.get(ticker, [])

        price_info = {}
        forward_return = {}
        if prices:
            latest = prices[-1]
            price_info = {
                "close": latest["close"],
                "change_pct": latest["change_pct"],
                "volume": latest["volume"],
            }
            # Forward returns: T+1, T+3, T+5 (if enough history)
            # These are relative to the *earliest* price in the window
            if len(prices) >= 2:
                base = prices[0]["close"]
                for offset, label in [(1, "T+1"), (3, "T+3"), (min(4, len(prices) - 1), "T+5")]:
                    if offset < len(prices) and base:
                        forward_return[label] = round(
                            (prices[offset]["close"] / base - 1) * 100, 2
                        )

        results.append({
            "ticker": ticker,
            "sector": ticker_sector.get(ticker, "Unknown"),
            "sentiment_score": avg_sent,
            "news_count": len(scores),
            "price": price_info,
            "forward_return": forward_return,
        })

    return sorted(results, key=lambda x: abs(x["sentiment_score"]), reverse=True)
