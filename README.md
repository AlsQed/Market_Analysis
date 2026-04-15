# Market Sentiment Analysis

金融新闻情绪分析系统（无 SEC EDGAR 版本）。
系统从 Finnhub 获取新闻，进行实体识别和 FinBERT 情绪分析，按行业聚合并与价格数据关联，最后可通过邮件发送告警。

## 项目结构

```
collectors/          数据采集（Finnhub + yfinance）
nlp/                 NLP 流水线（FinBERT + spaCy NER）
analysis/            行业聚合 + 情绪与价格关联
notifier/            告警规则 + 邮件通知（可扩展）
api/server.py        Flask REST API
main.py              主流程入口
config.py            配置（读取环境变量）
data/                输出 JSON 目录
```

## 功能概览

1. 获取市场新闻（通用新闻或按 ticker）
2. 提取实体并补充 ticker / 行业信息
3. 使用 FinBERT 计算情绪标签与置信度
4. 计算行业情绪分和市场总体情绪
5. 获取历史价格并生成情绪-价格关联
6. 落盘 JSON 结果，供 API 查询
7. 根据规则触发告警并发送邮件

## 环境准备

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

## 环境变量

在 `.env` 中至少配置以下变量：

```
FINNHUB_API_KEY=your_finnhub_api_key
SMTP_HOST=smtp.gmail.com
SMTP_PORT=465
SMTP_USER=your_email@gmail.com
SMTP_PASSWORD=your_app_password
NOTIFY_RECIPIENTS=recipient1@example.com,recipient2@example.com
```

说明：
- 只要 `FINNHUB_API_KEY` 正确，主流程就能运行。
- 若 `SMTP_USER` 或 `NOTIFY_RECIPIENTS` 为空，邮件发送会自动跳过。
- 程序会在启动时自动读取项目根目录 `.env`，无需手动导入环境变量。

如需在终端手动导入（可选）：

```powershell
Get-Content .env | ForEach-Object {
	if ($_ -match '^\s*#' -or $_ -match '^\s*$') { return }
	$name, $value = $_ -split '=', 2
	[Environment]::SetEnvironmentVariable($name.Trim(), $value.Trim(), 'Process')
}
```

## 运行流程

```bash
# 运行一次（通用市场新闻）
python main.py --run-now

# 按股票运行
python main.py --run-now --tickers NVDA,AAPL,MSFT

# 指定日期
python main.py --run-now --date 2026-04-14 --tickers AAPL
```

输出文件会写入：
- `data/news/news_YYYY-MM-DD.json`
- `data/sector/sector_YYYY-MM-DD.json`
- `data/price/price_YYYY-MM-DD.json`
- `data/correlation/correlation_YYYY-MM-DD.json`

## API

启动服务：

```bash
python api/server.py
```

接口：

| Endpoint | Description |
|---|---|
| `GET /sentiment/latest` | 最新新闻级情绪结果 |
| `GET /sentiment/<date>` | 指定日期新闻结果 |
| `GET /sector/latest` | 最新行业聚合结果 |
| `GET /sector/<name>` | 指定行业历史情绪 |
| `GET /ticker/<ticker>` | 指定 ticker 的情绪与价格关联 |

## 告警规则

当前告警触发条件：
- 行业情绪相对前次结果变化超过阈值
- 单条新闻出现高置信度非中性情绪

邮件渠道可扩展：继承 `notifier.base.NotifierBase` 并通过 `notifier.register_channel()` 注册。

## 说明

- 首次运行 FinBERT 可能较慢（需要下载模型）。
- 建议 Python 3.10+。
