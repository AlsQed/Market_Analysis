
"""
Flask API server.

Endpoints:
  GET /sentiment/latest        Latest news-level analysis
  GET /sentiment/<date>        News analysis for a specific date
  GET /sector/latest           Latest sector aggregation
  GET /sector/<sector_name>    Historical sentiment for a sector
  GET /ticker/<ticker>         Sentiment + price correlation for a ticker
"""
import os
import json
import re
from flask import Flask, jsonify
from glob import glob

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")

app = Flask(__name__)


def _latest_file(subdir: str, prefix: str):
    files = glob(os.path.join(DATA_DIR, subdir, f"{prefix}_*.json"))
    if not files:
        return None
    files.sort(reverse=True)
    return files[0]


def _load(path):
    with open(path, encoding="utf-8") as fp:
        return json.load(fp)


# ---- News-level sentiment ----

@app.route("/sentiment/latest", methods=["GET"])
def get_latest():
    f = _latest_file("news", "news")
    if not f:
        return jsonify({"error": "No data found"}), 404
    return jsonify(_load(f))


@app.route("/sentiment/<date>", methods=["GET"])
def get_by_date(date):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        return jsonify({"error": "Invalid date format, use YYYY-MM-DD"}), 400
    f = os.path.join(DATA_DIR, "news", f"news_{date}.json")
    if not os.path.exists(f):
        return jsonify({"error": "No data for this date"}), 404
    return jsonify(_load(f))


# ---- Sector aggregation ----

@app.route("/sector/latest", methods=["GET"])
def sector_latest():
    f = _latest_file("sector", "sector")
    if not f:
        return jsonify({"error": "No sector data found"}), 404
    return jsonify(_load(f))


@app.route("/sector/<sector_name>", methods=["GET"])
def sector_history(sector_name):
    """Return historical sentiment for a given sector across all stored dates."""
    files = sorted(glob(os.path.join(DATA_DIR, "sector", "sector_*.json")))
    history = []
    for f in files:
        data = _load(f)
        for s in data.get("sectors", []):
            if s["sector"].lower() == sector_name.lower():
                history.append({"date": data.get("date", ""), **s})
    if not history:
        return jsonify({"error": f"No data for sector '{sector_name}'"}), 404
    return jsonify(history)


# ---- Ticker correlation ----

@app.route("/ticker/<ticker>", methods=["GET"])
def ticker_detail(ticker):
    """Return the latest correlation data for a specific ticker."""
    f = _latest_file("correlation", "correlation")
    if not f:
        return jsonify({"error": "No correlation data found"}), 404
    data = _load(f)
    for entry in data:
        if entry.get("ticker", "").upper() == ticker.upper():
            return jsonify(entry)
    return jsonify({"error": f"No data for ticker '{ticker}'"}), 404


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

