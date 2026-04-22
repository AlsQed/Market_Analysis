# Portfolio Sentiment Analysis

本项目已改造为本地运行的持仓情绪分析流程：

持仓列表输入 -> 持仓新闻检索 -> 新闻情绪分析 -> 结果输出

主链路不再执行邮件通知、行业聚合或价格关联。

## 项目结构

```
collectors/          数据采集（Finnhub）
nlp/                 NLP 流水线（FinBERT + spaCy NER）
main.py              持仓情绪主流程入口
config.py            配置（读取环境变量）
data/                输出 JSON 目录

# 已物理下线，仅保留占位包或已删除
analysis/            （占位）
notifier/            （占位）
api/                 （已删除）
```

## 功能概览

1. 从文件或命令行读取持仓 ticker
2. 拉取持仓相关 Finnhub 新闻
3. 对新闻执行实体增强（可选）
4. 使用 FinBERT 计算情绪标签与置信度
5. 输出持仓维度与组合维度情绪结果

## 环境准备

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

## 环境变量

在 `.env` 中至少配置：

```
FINNHUB_API_KEY=your_finnhub_api_key
```

可选配置：

```
# 默认持仓文件
HOLDINGS_FILE=holdings.csv

# 新闻抓取控制
NEWS_DAYS_BACK=3
MAX_NEWS_COUNT=80

# FinBERT 模型控制（本地优先）
FINBERT_MODEL=ProsusAI/finbert
FINBERT_LOCAL_MODEL_DIR=/absolute/path/to/local/finbert
FINBERT_LOCAL_ONLY=false

# 实体增强控制
ENABLE_ENTITY_TICKER_MAPPING=false
```

说明：
- `FINBERT_LOCAL_MODEL_DIR` 存在时，优先从本地目录加载模型。
- `FINBERT_LOCAL_ONLY=true` 时，若本地目录不存在会直接报错。
- 默认关闭实体映射，减少额外 API 请求与限流风险。

## 持仓文件格式

支持 CSV / JSON。

CSV 示例：

```csv
ticker,weight
AAPL,0.4
MSFT,0.35
NVDA,0.25
```

JSON 示例：

```json
[
  {"ticker": "AAPL", "weight": 0.4},
  {"ticker": "MSFT", "weight": 0.35},
  {"ticker": "NVDA", "weight": 0.25}
]
```

## 运行

```bash
# 使用持仓文件运行
python main.py --run-now --holdings-file holdings.csv

# 直接传入 ticker 列表
python main.py --run-now --tickers NVDA,AAPL,MSFT

# 指定日期
python main.py --run-now --date 2026-04-22 --holdings-file holdings.csv
```

## 输出

结果写入：

- `data/news/news_YYYY-MM-DD.json`（新闻级结果）
- `data/portfolio/portfolio_YYYY-MM-DD.json`（持仓与组合情绪汇总）

`portfolio_*.json` 包含：

- `summary`：组合情绪分、标签、新闻覆盖情况
- `holdings`：归一化后的持仓权重
- `tickers`：每个 ticker 的情绪分布、均值、置信度、Top headlines

## API

已物理下线。下游消费请直接读取 `data/` 下的 JSON 文件。


已弃用（返回 410）：

- `GET /sector/latest`
- `GET /sector/<sector_name>`

## 说明

- 首次运行 FinBERT 可能较慢（模型下载或缓存初始化）。
- 建议 Python 3.10+。
