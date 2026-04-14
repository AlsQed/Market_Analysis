
"""
Main entry point:
1. Collect news (Finnhub) and filings (SEC EDGAR)
2. NER entity extraction + sector mapping
3. FinBERT sentiment analysis
4. Sector aggregation + market overall
5. Price fetching + sentiment-price correlation
6. Store results as JSON
7. Evaluate alert rules + email notification
"""
import argparse
import os
import json
import logging
from datetime import datetime

from config import DATA_DIR, NOTIFY_RECIPIENTS
from collectors.finnhub_news import fetch_news
from collectors.sec_edgar import fetch_filings
from collectors.price_fetcher import fetch_prices
from nlp.entity_recognizer import enrich_news
from nlp.finbert_analyzer import FinBertAnalyzer
from analysis.sector_aggregator import aggregate_by_sector, market_overall
from analysis.price_correlator import correlate
from notifier.alert_rules import evaluate_alerts
from notifier import get_notifier

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

# Ensure data sub-directories exist
for sub in ("news", "sector", "price", "correlation"):
    os.makedirs(os.path.join(DATA_DIR, sub), exist_ok=True)


def _load_prev_sector(date_str: str):
    """Try to load sector sentiment from the previous run for delta alerts."""
    path = os.path.join(DATA_DIR, "sector", f"sector_{date_str}.json")
    # We actually want the *previous* file, so scan sorted and pick the one before date_str
    from glob import glob
    files = sorted(glob(os.path.join(DATA_DIR, "sector", "sector_*.json")), reverse=True)
    for f in files:
        if not f.endswith(f"sector_{date_str}.json"):
            with open(f, encoding="utf-8") as fp:
                data = json.load(fp)
            return data.get("sectors", [])
    return None


def _build_alert_email(alerts: list[dict]) -> str:
    """Build an HTML email body from a list of alerts."""
    rows = ""
    for a in alerts:
        color = "#d32f2f" if a["severity"] == "high" else "#f57c00"
        rows += (f"<tr><td style='color:{color};font-weight:bold'>{a['type']}</td>"
                 f"<td>{a['severity']}</td>"
                 f"<td>{a['message']}</td></tr>")
    return (
        "<html><body>"
        "<h2>Market Sentiment Alert</h2>"
        "<table border='1' cellpadding='6' cellspacing='0'>"
        "<tr><th>Type</th><th>Severity</th><th>Message</th></tr>"
        f"{rows}</table></body></html>"
    )


def run(date_str=None, tickers=None):
    if date_str is None:
        date_str = datetime.now().strftime("%Y-%m-%d")
    if tickers is None:
        tickers = []

    # --- Step 1: Collect data ---
    log.info("Fetching Finnhub news (tickers=%s)...", tickers or "general")
    news_list = fetch_news(tickers=tickers or None, max_count=50)
    log.info("Finnhub news: %d items", len(news_list))

    if tickers:
        log.info("Fetching SEC EDGAR filings...")
        filings = fetch_filings(tickers, filing_types=["8-K"], max_count=10)
        log.info("SEC filings: %d items", len(filings))
        news_list.extend(filings)

    # --- Step 2: NER + sector mapping ---
    log.info("Running NER + sector mapping...")
    for item in news_list:
        enrich_news(item)

    # --- Step 3: FinBERT sentiment ---
    log.info("Running FinBERT sentiment analysis...")
    finbert = FinBertAnalyzer()
    for item in news_list:
        text = f"{item.get('headline', '')} {item.get('summary', '')}"
        if item.get("body_chunks"):
            full_text = " ".join(item["body_chunks"])
            item["sentiment"] = finbert.analyze_long_text(full_text)
        else:
            item["sentiment"] = finbert.analyze(text)

    # --- Step 4: Sector aggregation ---
    log.info("Aggregating by sector...")
    sector_results = aggregate_by_sector(news_list)
    market = market_overall(sector_results)

    # --- Step 5: Price fetching + correlation ---
    all_tickers = list({t for item in news_list for t in item.get("tickers", [])})
    price_data = {}
    correlation_data = []
    if all_tickers:
        log.info("Fetching prices for %d tickers...", len(all_tickers))
        price_data = fetch_prices(all_tickers, period="5d")
        correlation_data = correlate(news_list, price_data)

    # --- Step 6: Save results ---
    def _save(subdir, name, data):
        path = os.path.join(DATA_DIR, subdir, f"{name}_{date_str}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        log.info("Saved %s", path)

    # Strip body_chunks before saving (too large)
    for item in news_list:
        item.pop("body_chunks", None)

    _save("news", "news", news_list)
    _save("sector", "sector", {"date": date_str, "sectors": sector_results, "market": market})
    if price_data:
        _save("price", "price", price_data)
    if correlation_data:
        _save("correlation", "correlation", correlation_data)

    # --- Step 7: Alerts + notification ---
    prev_sector = _load_prev_sector(date_str)
    alerts = evaluate_alerts(sector_results, prev_sector, news_list)
    if alerts:
        log.info("Triggered %d alert(s), sending email...", len(alerts))
        notifier = get_notifier("email")
        subject = f"[Market Sentiment] {len(alerts)} alert(s) — {date_str}"
        body = _build_alert_email(alerts)
        notifier.send(subject, body, NOTIFY_RECIPIENTS)
    else:
        log.info("No alerts triggered.")

    log.info("Done. Processed %d news items across %d sectors.",
             len(news_list), len(sector_results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Market Sentiment Analysis")
    parser.add_argument("--run-now", action="store_true", help="Run immediately")
    parser.add_argument("--date", type=str, help="Date override (YYYY-MM-DD)")
    parser.add_argument("--tickers", type=str, default="",
                        help="Comma-separated ticker list (e.g. NVDA,AAPL)")
    args = parser.parse_args()

    if args.run_now or args.date:
        ticker_list = [t.strip() for t in args.tickers.split(",") if t.strip()] if args.tickers else None
        run(args.date, ticker_list)
    else:
        print("Usage: python main.py --run-now [--tickers NVDA,AAPL] [--date YYYY-MM-DD]")

