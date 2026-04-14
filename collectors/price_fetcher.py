"""
Stock price fetcher via yfinance.
"""
import yfinance as yf


def fetch_prices(tickers: list[str], period: str = "5d") -> dict:
    """
    Return a dict mapping each ticker to a list of daily price records.
    Each record: {"date", "close", "change_pct", "volume"}.
    """
    result = {}
    for ticker in tickers:
        tk = yf.Ticker(ticker)
        hist = tk.history(period=period)
        if hist.empty:
            result[ticker] = []
            continue
        records = []
        prev_close = None
        for date, row in hist.iterrows():
            close = round(float(row["Close"]), 2)
            change_pct = round((close / prev_close - 1) * 100, 2) if prev_close else 0.0
            records.append({
                "date": date.strftime("%Y-%m-%d"),
                "close": close,
                "change_pct": change_pct,
                "volume": int(row["Volume"]),
            })
            prev_close = close
        result[ticker] = records
    return result


if __name__ == "__main__":
    prices = fetch_prices(["AAPL", "NVDA"], period="5d")
    for t, recs in prices.items():
        print(t, recs[-1] if recs else "no data")
