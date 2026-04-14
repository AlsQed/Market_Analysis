# Market Sentiment Analysis

Multi-source financial news sentiment analysis system. Collects news from Finnhub and SEC EDGAR, runs NER entity extraction and FinBERT sentiment analysis, aggregates sentiment by sector, correlates with stock prices via yfinance, and sends email alerts.

## Project Structure

```
collectors/          Data collection (Finnhub, SEC EDGAR, yfinance)
nlp/                 NLP pipeline (FinBERT sentiment, spaCy NER)
analysis/            Sector aggregation + price correlation
notifier/            Alert rules + email notification (extensible)
api/server.py        Flask REST API
main.py              Main entry point
config.py            Configuration (reads from environment variables)
data/                Output JSON storage
```

## Setup

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

## Environment Variables

Create a `.env` file or export the following:

```
FINNHUB_API_KEY=your_finnhub_api_key
SEC_EDGAR_USER_AGENT=YourApp admin@example.com
SMTP_HOST=smtp.gmail.com
SMTP_PORT=465
SMTP_USER=your_email@gmail.com
SMTP_PASSWORD=your_app_password
NOTIFY_RECIPIENTS=recipient1@example.com,recipient2@example.com
```

## Usage

```bash
# General market news
python main.py --run-now

# Specific tickers
python main.py --run-now --tickers NVDA,AAPL,MSFT

# Specific date
python main.py --run-now --date 2026-04-14 --tickers AAPL
```

## API

Start the server:
```bash
python api/server.py
```

| Endpoint | Description |
|---|---|
| `GET /sentiment/latest` | Latest news-level analysis |
| `GET /sentiment/<date>` | News analysis for a specific date |
| `GET /sector/latest` | Latest sector aggregation |
| `GET /sector/<name>` | Historical sentiment for a sector |
| `GET /ticker/<ticker>` | Sentiment + price for a ticker |

## Alerts

Alerts are triggered automatically when:
- A sector's sentiment shifts by more than the configured threshold
- A high-confidence FinBERT signal is detected on a major stock
- A new SEC 8-K filing is detected

Alerts are sent via email. To add more channels (Slack, Telegram, etc.), subclass `notifier.base.NotifierBase` and register via `notifier.register_channel()`.
- 默认chromedriver需在PATH或config.py指定路径
- 结果文件存储于data/sentiment_YYYY-MM-DD.json
- 若首次运行FinBERT较慢为正常现象（需下载模型）

## 贡献&扩展
- 可自定义情感词典，优化分析逻辑
- 可扩展更多数据源、分析方法

## 依赖
- Python 3.8+
- Selenium, jieba, transformers, Flask, torch
