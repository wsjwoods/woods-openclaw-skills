---
name: market-lantern
description: Query real-time Chinese stock, Hong Kong stock, US index/future, and fund quotes plus recent K-line or net-value history. Use when the user asks to input 股票/基金代码或名称, 查询实时估值、实时行情、涨跌幅、基金净值、股票 K 线、基金历史净值、行情摘要, or wants a lightweight market lookup similar to the leek-fund VS Code extension.
---

# Market Lantern

## Quick Start

Use `scripts/market_query.py` for deterministic quote and history retrieval:

```bash
python3 scripts/market_query.py 600036 001632 --range 3m
```

For names or fuzzy input, pass the text directly:

```bash
python3 scripts/market_query.py 招商银行 诺安成长 --range 1m
```

The script prints JSON. Summarize the important fields for the user instead of dumping raw JSON unless they ask for it.

## Workflow

1. Run the script with every user-supplied code/name.
2. If the script returns several candidates for a name, choose the top candidate when confidence is obvious; otherwise show candidates and ask the user which one.
3. Report data source and timestamp because financial quotes are time-sensitive.
4. Include recent K-line/net-value summary when available: latest close, range high/low, period return, sample recent bars.
5. For stock K-line chart requests, use `history.chart_urls.daily/weekly/monthly` when present; embed or link the image URL if the user asks for a chart.
6. Say clearly when an interface has no data, is delayed, or fails.

## Input Rules

- Fund codes are usually six digits and are queried from 天天基金实时估值 first.
- A-share stock codes can be bare six digits. Normalize `600/601/603/605/688/900` to `sh`, `000/001/002/003/300/301/200` to `sz`, and `8/4/43/83/87/88` to `bj` when possible.
- Hong Kong stocks use `hk00700` style. Bare five-digit HK codes are ambiguous; prefer using fuzzy search unless the user includes `hk`.
- Sina-compatible symbols such as `sh000001`, `sz399001`, `usr_ixic`, `nf_IF0`, and `hf_OIL` can be passed directly.
- For name search, use the script's built-in Tencent stock search and Eastmoney fund code search.

## References

Read `references/apis.md` only when changing query behavior, debugging source failures, or adding another market/source.
