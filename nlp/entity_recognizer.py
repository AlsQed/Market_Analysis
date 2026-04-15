"""
Entity recognition and industry mapping.
Uses spaCy NER to extract organisations, then maps to tickers / sectors.
"""
import spacy
import finnhub
import yfinance as yf
import logging
from functools import lru_cache
from config import SPACY_MODEL, FINNHUB_API_KEY

_nlp = None
log = logging.getLogger(__name__)


def _get_nlp():
    global _nlp
    if _nlp is None:
        _nlp = spacy.load(SPACY_MODEL)
    return _nlp


def extract_entities(text: str) -> list[str]:
    """Return deduplicated ORG entity names found in *text*."""
    doc = _get_nlp()(text)
    orgs = []
    seen = set()
    for ent in doc.ents:
        if ent.label_ == "ORG" and ent.text not in seen:
            orgs.append(ent.text)
            seen.add(ent.text)
    return orgs


@lru_cache(maxsize=512)
def map_entity_to_ticker(entity_name: str) -> str | None:
    """Use Finnhub symbol lookup to resolve a company name to a US ticker."""
    if not entity_name or len(entity_name.strip()) < 2:
        return None

    client = finnhub.Client(api_key=FINNHUB_API_KEY)
    try:
        result = client.symbol_lookup(entity_name)
    except Exception as e:
        log.warning("symbol_lookup failed for entity '%s': %s", entity_name, e)
        return None

    for match in result.get("result", []):
        sym = match.get("symbol", "")
        # Prefer US equity (no dot in symbol)
        if "." not in sym and match.get("type") == "Common Stock":
            return sym
    # Fallback: return first result if available
    if result.get("result"):
        return result["result"][0].get("symbol")
    return None


@lru_cache(maxsize=512)
def get_sector(ticker: str) -> dict:
    """Return sector and industry for a given ticker via yfinance."""
    try:
        info = yf.Ticker(ticker).info
        return {
            "sector": info.get("sector", "Unknown"),
            "industry": info.get("industry", "Unknown"),
        }
    except Exception:
        return {"sector": "Unknown", "industry": "Unknown"}


def enrich_news(news_item: dict) -> dict:
    """
    Given a news dict with 'headline' / 'summary' / 'related_tickers',
    add 'entities', 'tickers', 'sectors', 'industries' fields.
    """
    text = f"{news_item.get('headline', '')} {news_item.get('summary', '')}"
    entities = extract_entities(text)

    tickers = list(news_item.get("related_tickers", []))
    for ent in entities:
        t = map_entity_to_ticker(ent)
        if t and t not in tickers:
            tickers.append(t)

    sectors = set()
    industries = set()
    for t in tickers:
        info = get_sector(t)
        if info["sector"] != "Unknown":
            sectors.add(info["sector"])
        if info["industry"] != "Unknown":
            industries.add(info["industry"])

    news_item["entities"] = entities
    news_item["tickers"] = tickers
    news_item["sectors"] = sorted(sectors)
    news_item["industries"] = sorted(industries)
    return news_item


if __name__ == "__main__":
    sample = {"headline": "Apple and Microsoft announce AI partnership",
              "summary": "Tech giants Apple Inc and Microsoft Corp unveiled a joint AI venture.",
              "related_tickers": []}
    print(enrich_news(sample))
