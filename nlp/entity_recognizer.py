"""
Entity recognition and ticker enrichment.
Uses spaCy NER to extract organisations, then maps to tickers.
"""
import spacy
import finnhub
import logging
import time
from functools import lru_cache
from config import (
    SPACY_MODEL,
    FINNHUB_API_KEY,
    ENABLE_ENTITY_TICKER_MAPPING,
)

_nlp = None
log = logging.getLogger(__name__)
_SYMBOL_LOOKUP_DISABLED_UNTIL = 0.0
_SYMBOL_LOOKUP_BACKOFF_SECONDS = 15 * 60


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


def _normalize_lookup_query(entity_name: str) -> str | None:
    """Trim noisy ORG phrases so Finnhub symbol lookup is less likely to reject them."""
    query = " ".join(entity_name.split())
    if len(query) < 2:
        return None

    # Long NER chunks often include whole clauses; keep a compact company-like prefix.
    words = query.split()
    if len(words) > 5:
        query = " ".join(words[:5])
    if len(query) > 36:
        query = query[:36].rstrip()
    return query


@lru_cache(maxsize=512)
def map_entity_to_ticker(entity_name: str) -> str | None:
    """Use Finnhub symbol lookup to resolve a company name to a US ticker."""
    global _SYMBOL_LOOKUP_DISABLED_UNTIL

    query = _normalize_lookup_query(entity_name)
    if not query:
        return None

    if time.time() < _SYMBOL_LOOKUP_DISABLED_UNTIL:
        return None

    client = finnhub.Client(api_key=FINNHUB_API_KEY)
    try:
        result = client.symbol_lookup(query)
    except Exception as e:
        message = str(e)
        if "status_code: 429" in message or "API limit reached" in message:
            _SYMBOL_LOOKUP_DISABLED_UNTIL = time.time() + _SYMBOL_LOOKUP_BACKOFF_SECONDS
            log.warning("symbol_lookup rate-limited; skip lookups for %d minutes.",
                        _SYMBOL_LOOKUP_BACKOFF_SECONDS // 60)
            return None

        if "status_code: 422" in message and "q too long" in message.lower():
            log.debug("symbol_lookup skipped long query '%s'", query)
            return None

        log.warning("symbol_lookup failed for entity '%s' (query='%s'): %s",
                    entity_name, query, e)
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


def enrich_news(
    news_item: dict,
    enable_entity_mapping: bool | None = None,
) -> dict:
    """
    Given a news dict with 'headline' / 'summary' / 'related_tickers',
    add 'entities', 'tickers', 'sectors', 'industries' fields.
    """
    if enable_entity_mapping is None:
        enable_entity_mapping = ENABLE_ENTITY_TICKER_MAPPING

    text = f"{news_item.get('headline', '')} {news_item.get('summary', '')}"
    entities = extract_entities(text)

    tickers = [t.upper() for t in news_item.get("related_tickers", []) if t]
    if enable_entity_mapping:
        for ent in entities:
            t = map_entity_to_ticker(ent)
            if t and t not in tickers:
                tickers.append(t)

    news_item["entities"] = entities
    news_item["tickers"] = tickers
    news_item["sectors"] = []
    news_item["industries"] = []
    return news_item


if __name__ == "__main__":
    sample = {"headline": "Apple and Microsoft announce AI partnership",
              "summary": "Tech giants Apple Inc and Microsoft Corp unveiled a joint AI venture.",
              "related_tickers": []}
    print(enrich_news(sample))
