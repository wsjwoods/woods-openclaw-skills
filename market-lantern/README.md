# Market Lantern

Query real-time Chinese stock, Hong Kong stock, US index/future, and fund quotes with recent K-line or net-value history.

## Usage

```bash
python3 scripts/market_query.py 600036 001632 --range 3m
python3 scripts/market_query.py 招商银行 诺安成长 --range 1m
```

The script prints JSON so agents can summarize current quote, source, timestamp, recent high/low, period return, and sample bars.

## Supported Inputs

- A-share codes such as `600036`, `000001`, `300750`
- Hong Kong symbols such as `hk00700`
- Sina-compatible symbols such as `sh000001`, `usr_ixic`, `nf_IF0`, `hf_OIL`
- Fund codes such as `001632`
- Chinese names for stock or fund fuzzy search

## Data Sources

Market Lantern uses public market endpoints from Sina, Tencent, Eastmoney, and Tiantian Fund. Interfaces may be delayed or temporarily unavailable; always report the source and timestamp when presenting results.

## Dependencies

- Python 3.10+
- Python standard library only
