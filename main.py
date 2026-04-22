
"""
Main entry point:
1. Load holdings list
2. Collect holdings news (Finnhub)
3. Optional entity enrichment
4. FinBERT sentiment analysis
5. Aggregate per-ticker and portfolio sentiment
6. Store results as JSON
"""
import argparse
import csv
import os
import json
import logging
from datetime import datetime

from config import (
    DATA_DIR,
    DEFAULT_HOLDINGS_FILE,
    NEWS_DAYS_BACK,
    MAX_NEWS_PER_TICKER,
    ENABLE_ENTITY_TICKER_MAPPING,
    ROUND_ROBIN_GROUPS,
    CORE_TOP_N,
)
from collectors.finnhub_news import fetch_news
from collectors import state_store
from nlp.entity_recognizer import enrich_news
from nlp.finbert_analyzer import FinBertAnalyzer

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

# Ensure data sub-directories exist
for sub in ("news", "portfolio"):
    os.makedirs(os.path.join(DATA_DIR, sub), exist_ok=True)


def _save_json(subdir: str, name: str, date_str: str, data):
    path = os.path.join(DATA_DIR, subdir, f"{name}_{date_str}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    log.info("Saved %s", path)


def _safe_float(value, default=1.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def _normalize_holdings(holdings: list[dict]) -> list[dict]:
    merged: dict[str, float] = {}
    for item in holdings:
        ticker = str(item.get("ticker", "")).strip().upper()
        if not ticker:
            continue
        weight = _safe_float(item.get("weight", 1.0), 1.0)
        if weight < 0:
            continue
        merged[ticker] = merged.get(ticker, 0.0) + weight

    if not merged:
        return []

    total = sum(merged.values())
    if total <= 0:
        equal = 1.0 / len(merged)
        return [{"ticker": t, "weight": round(equal, 6)} for t in merged]

    return [{"ticker": t, "weight": round(w / total, 6)} for t, w in merged.items()]


def _load_holdings_from_json(file_path: str) -> list[dict]:
    with open(file_path, encoding="utf-8") as fp:
        data = json.load(fp)

    if isinstance(data, dict):
        data = data.get("holdings", [])
    if not isinstance(data, list):
        raise ValueError("Holdings JSON must be a list or {'holdings': [...]}.")

    loaded = []
    for item in data:
        if isinstance(item, str):
            loaded.append({"ticker": item, "weight": 1.0})
        elif isinstance(item, dict):
            loaded.append({
                "ticker": item.get("ticker") or item.get("symbol") or "",
                "weight": item.get("weight", 1.0),
            })
    return loaded


def _load_holdings_from_text_or_csv(file_path: str) -> list[dict]:
    with open(file_path, encoding="utf-8") as fp:
        lines = [line.strip() for line in fp if line.strip() and not line.strip().startswith("#")]

    if not lines:
        return []

    header = lines[0].lower()
    loaded = []
    if "ticker" in header or "symbol" in header:
        reader = csv.DictReader(lines)
        for row in reader:
            loaded.append({
                "ticker": row.get("ticker") or row.get("symbol") or "",
                "weight": row.get("weight", 1.0),
            })
        return loaded

    for line in lines:
        parts = [p.strip() for p in line.split(",")]
        if not parts:
            continue
        loaded.append({
            "ticker": parts[0],
            "weight": parts[1] if len(parts) > 1 else 1.0,
        })
    return loaded


def load_holdings(holdings_file: str | None = None, tickers: list[str] | None = None) -> list[dict]:
    if tickers:
        return _normalize_holdings([{"ticker": t, "weight": 1.0} for t in tickers])

    file_path = holdings_file or DEFAULT_HOLDINGS_FILE
    if not os.path.exists(file_path):
        raise FileNotFoundError(
            f"Holdings file not found: {file_path}. "
            "Provide --holdings-file or --tickers."
        )

    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".json":
        loaded = _load_holdings_from_json(file_path)
    else:
        loaded = _load_holdings_from_text_or_csv(file_path)

    holdings = _normalize_holdings(loaded)
    if not holdings:
        raise ValueError("No valid holdings found in input.")
    return holdings


def _sentiment_score(sentiment: dict) -> float:
    direction = {"positive": 1.0, "neutral": 0.0, "negative": -1.0}
    label = sentiment.get("label", "neutral")
    conf = _safe_float(sentiment.get("score", 0.0), 0.0)
    return direction.get(label, 0.0) * conf


def _sentiment_label(score: float) -> str:
    if score > 0.05:
        return "positive"
    if score < -0.05:
        return "negative"
    return "neutral"


def _build_ticker_result(ticker: str, weight: float, items: list[dict]) -> dict:
    distribution = {"positive": 0, "neutral": 0, "negative": 0}
    top_positive = ("", -1.0)
    top_negative = ("", -1.0)
    confidence_list = []
    scores = []
    condensed_news = []

    for item in sorted(items, key=lambda x: x.get("published", ""), reverse=True):
        sent = item.get("sentiment", {"label": "neutral", "score": 0.0})
        label = sent.get("label", "neutral")
        conf = _safe_float(sent.get("score", 0.0), 0.0)

        if label not in distribution:
            distribution[label] = 0
        distribution[label] += 1
        confidence_list.append(conf)
        scores.append(_sentiment_score(sent))

        if label == "positive" and conf > top_positive[1]:
            top_positive = (item.get("headline", ""), conf)
        if label == "negative" and conf > top_negative[1]:
            top_negative = (item.get("headline", ""), conf)

        condensed_news.append({
            "id": item.get("id"),
            "headline": item.get("headline", ""),
            "summary": item.get("summary", ""),
            "url": item.get("url", ""),
            "published": item.get("published", ""),
            "sentiment": sent,
        })

    avg_score = round(sum(scores) / len(scores), 4) if scores else 0.0
    avg_confidence = round(sum(confidence_list) / len(confidence_list), 4) if confidence_list else 0.0

    return {
        "ticker": ticker,
        "weight": weight,
        "news_count": len(items),
        "avg_sentiment_score": avg_score,
        "sentiment_label": _sentiment_label(avg_score),
        "avg_confidence": avg_confidence,
        "sentiment_distribution": distribution,
        "top_headlines": {
            "positive": top_positive[0],
            "negative": top_negative[0],
        },
        "news": condensed_news,
    }


def _build_portfolio_result(date_str: str, holdings: list[dict], news_list: list[dict]) -> dict:
    grouped_news = {h["ticker"]: [] for h in holdings}

    for item in news_list:
        item_tickers = [t.upper() for t in item.get("tickers", []) if t]
        if not item_tickers:
            item_tickers = [t.upper() for t in item.get("related_tickers", []) if t]
        item_tickers = set(item_tickers)

        for ticker in grouped_news:
            if ticker in item_tickers:
                grouped_news[ticker].append(item)

    ticker_results = []
    for holding in holdings:
        ticker_results.append(
            _build_ticker_result(
                ticker=holding["ticker"],
                weight=holding["weight"],
                items=grouped_news.get(holding["ticker"], []),
            )
        )

    overall_score = round(
        sum(item["weight"] * item["avg_sentiment_score"] for item in ticker_results), 4
    )
    total_news = sum(item["news_count"] for item in ticker_results)
    covered_tickers = sum(1 for item in ticker_results if item["news_count"] > 0)

    return {
        "date": date_str,
        "generated_at": datetime.now().isoformat(),
        "pipeline": "holdings -> news -> sentiment -> output",
        "summary": {
            "overall_sentiment_score": overall_score,
            "overall_sentiment_label": _sentiment_label(overall_score),
            "total_news_count": total_news,
            "total_tickers": len(ticker_results),
            "covered_tickers": covered_tickers,
        },
        "holdings": holdings,
        "tickers": ticker_results,
    }


def _select_tickers(holdings: list[dict], mode: str, group: str | None) -> list[str]:
    """
    full        → 所有 holding
    incremental → core (按 weight 前 CORE_TOP_N) + normal 中轮到的一组
    --group i/n 可手动覆盖轮州选择（20 手介入 / 调试用）
    """
    sorted_h = sorted(holdings, key=lambda h: h["weight"], reverse=True)
    all_tickers = [h["ticker"] for h in sorted_h]
    if mode == "full" or len(all_tickers) <= CORE_TOP_N:
        return all_tickers

    core = all_tickers[:CORE_TOP_N]
    normal = all_tickers[CORE_TOP_N:]
    groups = max(1, ROUND_ROBIN_GROUPS)

    if group:
        try:
            i, n = (int(x) for x in group.split("/"))
            i = max(0, i - 1)
            n = max(1, n)
        except ValueError:
            i, n = 0, groups
        chunks = state_store.split_groups(normal, n)
        cursor = i % len(chunks)
        # 手动指定时不推进持久化 cursor
        return core + chunks[cursor]

    chunks = state_store.split_groups(normal, groups)
    rr = state_store.load_round_robin()
    cursor = rr["cursor"] % len(chunks) if chunks else 0
    selected = core + (chunks[cursor] if chunks else [])
    state_store.save_round_robin((cursor + 1) % len(chunks), len(chunks))
    return selected


def _merge_news(date_str: str, new_items: list[dict]) -> list[dict]:
    """当日 news_<date>.json 追加合并，按 id 去重，后者覆盖前者。"""
    path = os.path.join(DATA_DIR, "news", f"news_{date_str}.json")
    existing: list[dict] = []
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as fp:
                existing = json.load(fp)
            if not isinstance(existing, list):
                existing = []
        except (json.JSONDecodeError, OSError):
            existing = []
    by_id: dict[str, dict] = {str(it.get("id")): it for it in existing if it.get("id")}
    for it in new_items:
        nid = str(it.get("id"))
        if nid:
            by_id[nid] = it
    return list(by_id.values())


def run(date_str=None, tickers=None, holdings_file=None, mode="full", group=None):
    if date_str is None:
        date_str = datetime.now().strftime("%Y-%m-%d")
    if tickers is None:
        tickers = []

    holdings = load_holdings(holdings_file=holdings_file, tickers=tickers)

    selected = _select_tickers(holdings, mode=mode, group=group)
    log.info(
        "Mode=%s group=%s selected %d/%d tickers: %s",
        mode, group or "-", len(selected), len(holdings), ",".join(selected),
    )

    # --- Step 1: Collect data (增量) ---
    last_run = state_store.load_last_run()
    seen_news = state_store.load_seen_news()
    since = {t: last_run[t] for t in selected if t in last_run} if mode == "incremental" else {}

    new_items, fetched_until = fetch_news(
        tickers=selected,
        since=since,
        days_back=NEWS_DAYS_BACK,
        max_per_ticker=MAX_NEWS_PER_TICKER,
        seen_ids=set(seen_news.keys()),
    )
    log.info("Finnhub news: %d new items (selected=%d tickers)", len(new_items), len(selected))

    # --- Step 2: NER + ticker enrichment ---
    log.info("Running news enrichment (entity mapping=%s)...", ENABLE_ENTITY_TICKER_MAPPING)
    for item in new_items:
        enrich_news(
            item,
            enable_entity_mapping=ENABLE_ENTITY_TICKER_MAPPING,
        )

    # --- Step 3: FinBERT sentiment ---
    if new_items:
        log.info("Running FinBERT sentiment analysis on %d items...", len(new_items))
        finbert = FinBertAnalyzer()
        for item in new_items:
            text = f"{item.get('headline', '')} {item.get('summary', '')}"
            if item.get("body_chunks"):
                full_text = " ".join(item["body_chunks"])
                item["sentiment"] = finbert.analyze_long_text(full_text)
            else:
                item["sentiment"] = finbert.analyze(text)
            item.pop("body_chunks", None)
    else:
        log.info("No new news items; skip FinBERT.")

    # --- Step 4: 合并当日 news 文件 + 重算组合联动 ---
    merged_news = _merge_news(date_str, new_items)
    portfolio_result = _build_portfolio_result(date_str, holdings, merged_news)

    # --- Step 5: Save 结果 + 状态 ---
    _save_json("news", "news", date_str, merged_news)
    _save_json("portfolio", "portfolio", date_str, portfolio_result)

    last_run.update(fetched_until)
    state_store.save_last_run(last_run)
    state_store.mark_seen(seen_news, (it["id"] for it in new_items))
    state_store.save_seen_news(seen_news)

    log.info(
        "SUMMARY date=%s mode=%s holdings=%d selected=%d new=%d total_today=%d covered=%d",
        date_str, mode, len(holdings), len(selected), len(new_items),
        len(merged_news), portfolio_result["summary"]["covered_tickers"],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Portfolio Sentiment Analysis")
    parser.add_argument("--run-now", action="store_true", help="Run immediately")
    parser.add_argument("--date", type=str, help="Date override (YYYY-MM-DD)")
    parser.add_argument("--tickers", type=str, default="",
                        help="Comma-separated ticker list (e.g. NVDA,AAPL)")
    parser.add_argument(
        "--holdings-file",
        type=str,
        default="",
        help="Holdings file path (CSV/JSON). Ignored when --tickers is provided.",
    )
    parser.add_argument(
        "--mode",
        choices=["full", "incremental"],
        default="full",
        help="full=所有 holding全量拉取；incremental=core+轮询一组、仅拉上次以后的新闻",
    )
    parser.add_argument(
        "--group",
        type=str,
        default="",
        help="手动指定 normal 轮询分组，格式 i/N（如 2/4）；不传则使用持久cursor。",
    )
    args = parser.parse_args()

    if args.run_now or args.date:
        ticker_list = [t.strip() for t in args.tickers.split(",") if t.strip()] if args.tickers else None
        run(
            args.date,
            ticker_list,
            args.holdings_file or None,
            mode=args.mode,
            group=args.group or None,
        )
    else:
        print(
            "Usage: python main.py --run-now "
            "[--tickers NVDA,AAPL] "
            "[--holdings-file holdings.csv] "
            "[--date YYYY-MM-DD] "
            "[--mode full|incremental] "
            "[--group i/N]"
        )

