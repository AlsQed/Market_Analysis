"""
SEC EDGAR filing collector.
Downloads recent filings via the EDGAR Full-Text Search API and extracts plain text.
"""
import re
import requests
from html.parser import HTMLParser
from config import SEC_EDGAR_USER_AGENT


_EFTS_URL = "https://efts.sec.gov/LATEST/search-index"
_SEARCH_URL = "https://efts.sec.gov/LATEST/search-index"
_FULL_TEXT_SEARCH = "https://efts.sec.gov/LATEST/search-index"


class _HTMLStripper(HTMLParser):
    """Minimal HTML-to-text converter."""
    def __init__(self):
        super().__init__()
        self._parts = []

    def handle_data(self, data):
        self._parts.append(data)

    def get_text(self):
        return " ".join(self._parts)


def _strip_html(html: str) -> str:
    s = _HTMLStripper()
    s.feed(html)
    return re.sub(r"\s+", " ", s.get_text()).strip()


def _headers():
    return {"User-Agent": SEC_EDGAR_USER_AGENT, "Accept-Encoding": "gzip, deflate"}


def _search_filings(ticker: str, filing_types: list[str], max_count: int):
    """Use EDGAR full-text search API to find recent filings."""
    url = "https://efts.sec.gov/LATEST/search-index"
    params = {
        "q": f"\"{ticker}\"",
        "dateRange": "custom",
        "forms": ",".join(filing_types),
        "startdt": "",
        "enddt": "",
    }
    # Fall back to the company search endpoint which is simpler / more reliable.
    company_url = f"https://data.sec.gov/submissions/CIK{_resolve_cik(ticker)}.json"
    resp = requests.get(company_url, headers=_headers(), timeout=15)
    if resp.status_code != 200:
        return []
    data = resp.json()
    recent = data.get("filings", {}).get("recent", {})
    if not recent:
        return []

    forms = recent.get("form", [])
    accessions = recent.get("accessionNumber", [])
    dates = recent.get("filingDate", [])
    documents = recent.get("primaryDocument", [])

    results = []
    for i, form in enumerate(forms):
        if form not in filing_types:
            continue
        results.append({
            "form": form,
            "accession": accessions[i].replace("-", ""),
            "accession_fmt": accessions[i],
            "date": dates[i],
            "doc": documents[i],
            "cik": data.get("cik", ""),
        })
        if len(results) >= max_count:
            break
    return results


def _resolve_cik(ticker: str) -> str:
    """Resolve ticker symbol to zero-padded CIK."""
    url = "https://www.sec.gov/cgi-bin/browse-edgar"
    params = {"action": "getcompany", "company": ticker, "CIK": ticker,
              "type": "", "dateb": "", "owner": "include", "count": "1", "search_text": "",
              "output": "atom"}
    # Use the tickers JSON for a more reliable lookup.
    resp = requests.get("https://www.sec.gov/files/company_tickers.json",
                        headers=_headers(), timeout=10)
    if resp.status_code != 200:
        return ""
    for entry in resp.json().values():
        if entry.get("ticker", "").upper() == ticker.upper():
            return str(entry["cik_str"]).zfill(10)
    return ""


def _fetch_document_text(cik: str, accession: str, doc: str) -> str:
    """Download a single filing document and return cleaned text."""
    url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{doc}"
    resp = requests.get(url, headers=_headers(), timeout=20)
    if resp.status_code != 200:
        return ""
    return _strip_html(resp.text)


def chunk_text(text: str, max_tokens: int = 450) -> list[str]:
    """Split text into chunks of roughly *max_tokens* words."""
    words = text.split()
    chunks = []
    for i in range(0, len(words), max_tokens):
        chunks.append(" ".join(words[i:i + max_tokens]))
    return chunks


def fetch_filings(tickers: list[str], filing_types: list[str] | None = None,
                  max_count: int = 10) -> list[dict]:
    """
    Return a list of filing dicts with cleaned body text (chunked for FinBERT).
    """
    if filing_types is None:
        filing_types = ["8-K", "10-K", "10-Q"]

    results = []
    for ticker in tickers:
        filings = _search_filings(ticker, filing_types, max_count)
        for f in filings:
            body = _fetch_document_text(f["cik"], f["accession"], f["doc"])
            chunks = chunk_text(body) if body else []
            results.append({
                "id": f"sec_{f['accession_fmt']}",
                "source": "sec_edgar",
                "headline": f"{ticker} {f['form']} filing ({f['date']})",
                "summary": chunks[0] if chunks else "",
                "body_chunks": chunks,
                "url": f"https://www.sec.gov/Archives/edgar/data/{f['cik']}/{f['accession']}/{f['doc']}",
                "published": f["date"],
                "related_tickers": [ticker],
                "filing_type": f["form"],
            })
    return results


if __name__ == "__main__":
    for f in fetch_filings(["AAPL"], filing_types=["8-K"], max_count=2):
        print(f["headline"], "chunks:", len(f.get("body_chunks", [])))
