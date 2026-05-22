#!/usr/bin/env python3
"""Query real-time stock/fund quotes and recent history for Market Lantern."""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any


UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"


def fetch_text(url: str, encoding: str = "utf-8", timeout: int = 12, headers: dict[str, str] | None = None) -> str:
    req_headers = {"User-Agent": UA, **(headers or {})}
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    return data.decode(encoding, errors="replace")


def fetch_json(url: str, timeout: int = 12, headers: dict[str, str] | None = None) -> Any:
    return json.loads(fetch_text(url, timeout=timeout, headers=headers))


def pct(a: float | None, b: float | None) -> float | None:
    if a is None or b in (None, 0):
        return None
    return round((a - b) / b * 100, 2)


def to_float(value: Any) -> float | None:
    try:
        if value in ("", "--", None):
            return None
        return float(str(value).replace(",", ""))
    except Exception:
        return None


def normalize_stock_symbol(value: str) -> str:
    raw = value.strip()
    lower = raw.lower()
    if re.match(r"^(sh|sz|bj|hk|usr_|nf_|hf_)", lower):
        return lower if not lower.startswith("hk") else "hk" + raw[2:].zfill(5).lower()
    if re.fullmatch(r"\d{6}", raw):
        if raw.startswith(("510", "511", "512", "513", "515", "516", "517", "518", "520", "560", "561", "562", "563", "588", "589", "600", "601", "603", "605", "688", "689", "900")):
            return "sh" + raw
        if raw.startswith(("000", "001", "002", "003", "300", "301", "200")):
            return "sz" + raw
        if raw.startswith(("4", "8")):
            return "bj" + raw
    return raw


def is_probable_fund_code(value: str) -> bool:
    return bool(re.fullmatch(r"\d{6}", value.strip()))


def query_fund_quote(code: str) -> dict[str, Any] | None:
    url = f"https://fundgz.1234567.com.cn/js/{code}.js?rt={int(time.time() * 1000)}"
    text = fetch_text(url, headers={"Referer": "https://fund.eastmoney.com/"})
    match = re.search(r"jsonpgz\((.*)\);?", text)
    if not match:
        return None
    data = json.loads(match.group(1))
    return {
        "kind": "fund",
        "code": data.get("fundcode") or code,
        "name": data.get("name"),
        "nav": to_float(data.get("dwjz")),
        "nav_date": data.get("jzrq"),
        "estimated_value": to_float(data.get("gsz")),
        "estimated_percent": to_float(data.get("gszzl")),
        "estimated_time": data.get("gztime"),
        "source": "天天基金 fundgz.1234567.com.cn",
    }


def query_fund_history(code: str, bars: int) -> dict[str, Any]:
    url = f"http://fund.eastmoney.com/f10/F10DataApi.aspx?type=lsjz&code={code}&page=1&per={bars}"
    text = fetch_text(url, headers={"Referer": "https://fund.eastmoney.com/"})
    rows = re.findall(r"<tr>(.*?)</tr>", text, flags=re.S | re.I)
    items: list[dict[str, Any]] = []
    for row in rows:
        cells = re.findall(r"<td.*?>(.*?)</td>", row, flags=re.S | re.I)
        clean = [re.sub(r"<.*?>", "", c).strip() for c in cells]
        clean = [html.unescape(c) for c in clean]
        if len(clean) >= 4 and re.match(r"\d{4}-\d{2}-\d{2}", clean[0]):
            items.append({
                "date": clean[0],
                "nav": to_float(clean[1]),
                "acc_nav": to_float(clean[2]),
                "daily_percent": to_float(clean[3].replace("%", "")),
            })
    return summarize_series("fund_nav", items, "nav", "东方财富 F10DataApi")


def query_sina_quote(symbol: str) -> dict[str, Any] | None:
    url = f"https://hq.sinajs.cn/list={urllib.parse.quote(symbol)}"
    text = fetch_text(url, "gb18030", headers={"Referer": "https://finance.sina.com.cn/"})
    match = re.search(r'var hq_str_([^=]+)="(.*)";', text)
    if not match:
        return None
    code, payload = match.group(1), match.group(2)
    fields = payload.split(",")
    if len(fields) <= 1 or not fields[0]:
        return None
    if re.match(r"^(sh|sz|bj)", code):
        open_, yclose, price_, high, low = map(to_float, fields[1:6])
        if price_ in (None, 0):
            price_ = to_float(fields[6]) or yclose
        return {
            "kind": "stock",
            "code": code,
            "name": fields[0],
            "open": open_,
            "yestclose": yclose,
            "price": price_,
            "high": high,
            "low": low,
            "volume": to_float(fields[8]),
            "amount": to_float(fields[9]),
            "percent": pct(price_, yclose),
            "time": f"{fields[30]} {fields[31]}" if len(fields) > 31 else None,
            "source": "新浪财经 hq.sinajs.cn",
        }
    return {
        "kind": "stock",
        "code": code,
        "name": fields[0],
        "raw_fields": fields[:40],
        "source": "新浪财经 hq.sinajs.cn",
    }


def eastmoney_secid(symbol: str) -> str | None:
    lower = symbol.lower()
    if lower.startswith("sh"):
        return "1." + lower[2:]
    if lower.startswith(("sz", "bj")):
        return "0." + lower[2:]
    return None


def stock_chart_urls(symbol: str) -> dict[str, str]:
    lower = symbol.lower()
    if lower.startswith(("sh", "sz", "bj")):
        return {
            "daily": f"https://image.sinajs.cn/newchart/daily/n/{lower}.gif",
            "weekly": f"https://image.sinajs.cn/newchart/weekly/n/{lower}.gif",
            "monthly": f"https://image.sinajs.cn/newchart/monthly/n/{lower}.gif",
        }
    return {}


def query_stock_kline(symbol: str, bars: int) -> dict[str, Any]:
    secid = eastmoney_secid(symbol)
    if not secid:
        return {"kind": "stock_kline", "items": [], "source": "Eastmoney push2his", "chart_urls": stock_chart_urls(symbol), "error": "unsupported symbol for K-line"}
    params = {
        "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
        "klt": "101",
        "fqt": "0",
        "secid": secid,
        "beg": "0",
        "end": "20500101",
        "lmt": str(bars),
    }
    url = "https://push2his.eastmoney.com/api/qt/stock/kline/get?" + urllib.parse.urlencode(params)
    try:
        data = fetch_json(url, headers={"Referer": "https://quote.eastmoney.com/"})
        klines = data.get("data", {}).get("klines", []) if isinstance(data, dict) else []
    except Exception:
        tencent_result = query_tencent_stock_kline(symbol, bars)
        if tencent_result.get("items"):
            return tencent_result
        return query_sohu_stock_kline(symbol, bars)
    items: list[dict[str, Any]] = []
    for line in klines:
        row = next(csv.reader([line]))
        if len(row) >= 6:
            items.append({
                "date": row[0],
                "open": to_float(row[1]),
                "close": to_float(row[2]),
                "high": to_float(row[3]),
                "low": to_float(row[4]),
                "volume": to_float(row[5]),
            })
    result = summarize_series("stock_kline", items, "close", "东方财富 push2his")
    result["chart_urls"] = stock_chart_urls(symbol)
    return result


def query_tencent_stock_kline(symbol: str, bars: int) -> dict[str, Any]:
    lower = symbol.lower()
    if lower.startswith("hk"):
        tencent_symbol = "hk" + lower[2:].zfill(5)
    elif lower.startswith(("sh", "sz")):
        tencent_symbol = lower
    else:
        return {"kind": "stock_kline", "items": [], "source": "腾讯财经 fqkline", "error": "unsupported symbol for Tencent K-line"}
    end = datetime.now()
    start = end - timedelta(days=max(20, bars * 2))
    param = f"{tencent_symbol},day,{start.strftime('%Y-%m-%d')},{end.strftime('%Y-%m-%d')},{bars},qfq"
    url = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=" + urllib.parse.quote(param)
    try:
        data = fetch_json(url, headers={"Referer": "https://gu.qq.com/"})
    except Exception as exc:
        return {"kind": "stock_kline", "items": [], "source": "腾讯财经 fqkline", "error": str(exc)}
    symbol_data = data.get("data", {}).get(tencent_symbol, {}) if isinstance(data, dict) else {}
    day = symbol_data.get("qfqday") or symbol_data.get("day") or []
    items = []
    for row in day:
        if len(row) >= 6:
            items.append({
                "date": row[0],
                "open": to_float(row[1]),
                "close": to_float(row[2]),
                "high": to_float(row[3]),
                "low": to_float(row[4]),
                "volume": to_float(row[5]),
            })
    result = summarize_series("stock_kline", items, "close", "腾讯财经 fqkline")
    result["chart_urls"] = stock_chart_urls(symbol)
    return result


def query_sohu_stock_kline(symbol: str, bars: int) -> dict[str, Any]:
    lower = symbol.lower()
    if not lower.startswith(("sh", "sz")):
        return {"kind": "stock_kline", "items": [], "source": "搜狐财经 hisHq", "chart_urls": stock_chart_urls(symbol), "error": "unsupported symbol for Sohu K-line"}
    code = "cn_" + lower[2:]
    end = datetime.now()
    start = end - timedelta(days=max(20, bars * 2))
    params = {
        "code": code,
        "start": start.strftime("%Y%m%d"),
        "end": end.strftime("%Y%m%d"),
        "stat": "1",
        "order": "A",
        "period": "d",
        "callback": "historySearchHandler",
        "rt": "jsonp",
    }
    url = "http://q.stock.sohu.com/hisHq?" + urllib.parse.urlencode(params)
    try:
        text = fetch_text(url, headers={"Referer": "http://q.stock.sohu.com/"})
    except Exception as exc:
        return {"kind": "stock_kline", "items": [], "source": "搜狐财经 hisHq", "chart_urls": stock_chart_urls(symbol), "error": str(exc)}
    match = re.search(r"historySearchHandler\((.*)\)\s*;?", text, flags=re.S)
    if not match:
        return {"kind": "stock_kline", "items": [], "source": "搜狐财经 hisHq", "chart_urls": stock_chart_urls(symbol), "error": "empty response"}
    data = json.loads(match.group(1))
    hq = data[0].get("hq", []) if isinstance(data, list) and data else []
    items = []
    for row in hq[-bars:]:
        if len(row) >= 7:
            items.append({
                "date": row[0],
                "open": to_float(row[1]),
                "close": to_float(row[2]),
                "low": to_float(row[5]),
                "high": to_float(row[6]),
                "volume": to_float(row[7]) if len(row) > 7 else None,
            })
    result = summarize_series("stock_kline", items, "close", "搜狐财经 hisHq")
    result["chart_urls"] = stock_chart_urls(symbol)
    return result


def summarize_series(kind: str, items: list[dict[str, Any]], value_key: str, source: str) -> dict[str, Any]:
    items = sorted(items, key=lambda x: x.get("date") or "")
    values = [x[value_key] for x in items if x.get(value_key) is not None]
    summary: dict[str, Any] = {"kind": kind, "items": items[-10:], "count": len(items), "source": source}
    if values:
        summary.update({
            "latest": values[-1],
            "first": values[0],
            "high": max(values),
            "low": min(values),
            "period_percent": pct(values[-1], values[0]),
            "start_date": items[0].get("date"),
            "end_date": items[-1].get("date"),
        })
    return summary


def search_funds(keyword: str, limit: int = 5) -> list[dict[str, str]]:
    url = "https://fund.eastmoney.com/js/fundcode_search.js"
    text = fetch_text(url, headers={"Referer": "https://fund.eastmoney.com/"})
    matches = re.findall(r'\["([^"]+)","([^"]*)","([^"]+)","([^"]+)","([^"]*)"\]', text)
    out = []
    low = keyword.lower()
    for code, pinyin, name, kind, spell in matches:
        if low in code.lower() or low in name.lower() or low in pinyin.lower() or low in spell.lower():
            out.append({"kind": "fund", "code": code, "name": name, "fund_type": kind})
            if len(out) >= limit:
                break
    return out


def search_stocks(keyword: str, limit: int = 5) -> list[dict[str, str]]:
    url = "https://proxy.finance.qq.com/ifzqgtimg/appstock/smartbox/search/get?" + urllib.parse.urlencode({"q": keyword})
    data = fetch_json(url)
    rows = data.get("data", {}).get("stock", []) if isinstance(data, dict) else []
    out = []
    for row in rows[:limit]:
        if len(row) >= 3:
            market = str(row[0]).lower()
            code = str(row[1]).lower()
            if market in ("sh", "sz", "bj", "hk") and not code.startswith(market):
                code = market + code
            out.append({"kind": "stock", "code": code, "name": row[2], "market": market})
    return out


@dataclass
class QueryResult:
    input: str
    candidates: list[dict[str, Any]]
    selected: dict[str, Any] | None
    quote: dict[str, Any] | None
    history: dict[str, Any] | None
    errors: list[str]


def resolve_query(term: str) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    raw = term.strip()
    candidates: list[dict[str, Any]] = []
    if re.fullmatch(r"\d{6}", raw):
        stock_candidate = {"kind": "stock", "code": normalize_stock_symbol(raw), "name": raw}
        fund_candidate = {"kind": "fund", "code": raw, "name": raw}
        candidates.extend([stock_candidate, fund_candidate])
        if raw.startswith(("510", "511", "512", "513", "515", "516", "517", "518", "520", "560", "561", "562", "563", "588", "589", "600", "601", "603", "605", "688", "689", "900", "000", "002", "003", "300", "301", "200", "4", "8")):
            return candidates, stock_candidate
        return candidates, fund_candidate
    symbol = normalize_stock_symbol(raw)
    if symbol != raw or re.match(r"^(sh|sz|bj|hk|usr_|nf_|hf_)", symbol):
        selected = {"kind": "stock", "code": symbol, "name": raw}
        return [selected], selected
    try:
        candidates.extend(search_stocks(raw))
    except Exception as exc:
        candidates.append({"kind": "search_error", "source": "Tencent stock search", "error": str(exc)})
    try:
        candidates.extend(search_funds(raw))
    except Exception as exc:
        candidates.append({"kind": "search_error", "source": "Eastmoney fund search", "error": str(exc)})
    usable = [c for c in candidates if c.get("kind") in ("stock", "fund")]
    return candidates, usable[0] if usable else None


def query_one(term: str, bars: int) -> QueryResult:
    candidates, selected = resolve_query(term)
    quote = None
    history = None
    errors: list[str] = []
    if not selected:
        return QueryResult(term, candidates, None, None, None, ["no usable candidate"])
    try:
        if selected["kind"] == "fund":
            quote = query_fund_quote(selected["code"])
            history = query_fund_history(selected["code"], bars)
            if quote is None and is_probable_fund_code(term):
                selected = {"kind": "stock", "code": normalize_stock_symbol(term), "name": term}
        if selected["kind"] == "stock" and quote is None:
            quote = query_sina_quote(selected["code"])
            history = query_stock_kline(selected["code"], bars)
    except Exception as exc:
        errors.append(str(exc))
    return QueryResult(term, candidates, selected, quote, history, errors)


def main() -> int:
    parser = argparse.ArgumentParser(description="Query stock/fund quote and K-line/net-value history.")
    parser.add_argument("terms", nargs="+", help="Stock/fund codes or names")
    parser.add_argument("--bars", type=int, default=60, help="Number of recent history bars to request")
    parser.add_argument("--range", default="", help="Accepted for user ergonomics; maps 1w/1m/3m/6m/1y to bars")
    args = parser.parse_args()
    range_bars = {"1w": 7, "1m": 30, "3m": 90, "6m": 180, "1y": 250}
    bars = range_bars.get(args.range, args.bars)
    output = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "results": [query_one(term, bars).__dict__ for term in args.terms],
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
