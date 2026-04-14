"""
Aggregate per-news sentiment scores into sector-level and market-level indices.
"""

# Source credibility weights
_SOURCE_WEIGHTS = {
    "sec_edgar": 1.5,
    "finnhub": 1.0,
}

_LABEL_VALUE = {"positive": 1.0, "neutral": 0.0, "negative": -1.0}


def aggregate_by_sector(analyzed_news: list[dict]) -> list[dict]:
    """
    Group analysed news by sector and compute a weighted sentiment score.

    Each item in *analyzed_news* must contain:
      - sentiment: {"label", "score"}
      - sectors: list[str]
      - source: str
      - headline: str
    """
    buckets: dict[str, list] = {}
    for item in analyzed_news:
        for sector in item.get("sectors", ["Unknown"]):
            buckets.setdefault(sector, []).append(item)

    results = []
    for sector, items in sorted(buckets.items()):
        weighted_sum = 0.0
        weight_total = 0.0
        best_pos = ("", -1.0)
        best_neg = ("", -1.0)

        for item in items:
            sent = item.get("sentiment", {})
            label = sent.get("label", "neutral")
            conf = sent.get("score", 0.0)
            src_w = _SOURCE_WEIGHTS.get(item.get("source", ""), 1.0)
            direction = _LABEL_VALUE.get(label, 0.0)

            weighted_sum += direction * conf * src_w
            weight_total += src_w

            if label == "positive" and conf > best_pos[1]:
                best_pos = (item.get("headline", ""), conf)
            if label == "negative" and conf > best_neg[1]:
                best_neg = (item.get("headline", ""), conf)

        score = round(weighted_sum / weight_total, 4) if weight_total else 0.0

        results.append({
            "sector": sector,
            "sentiment_score": score,
            "news_count": len(items),
            "top_positive": best_pos[0],
            "top_negative": best_neg[0],
        })

    return results


def market_overall(sector_results: list[dict]) -> dict:
    """Compute a news-count-weighted market-level sentiment score."""
    total_news = sum(s["news_count"] for s in sector_results)
    if total_news == 0:
        return {"overall_score": 0.0, "total_news": 0}
    weighted = sum(s["sentiment_score"] * s["news_count"] for s in sector_results)
    return {
        "overall_score": round(weighted / total_news, 4),
        "total_news": total_news,
    }
