# Market Lantern Data Sources

This skill follows a lightweight public-market-data source strategy inspired by the `leek-fund` VS Code extension.

## Real-time sources

- Funds: `https://fundgz.1234567.com.cn/js/{fundCode}.js?rt={timestamp}`
  - JSONP wrapper: `jsonpgz({...});`
  - Useful fields: `fundcode`, `name`, `dwjz`, `jzrq`, `gsz`, `gszzl`, `gztime`.
- A-shares, US indices, futures: `https://hq.sinajs.cn/list={symbols}`
  - Response encoding: GB18030/GBK.
  - A-share fields match `src/explorer/stockService.ts`: name, open, yestclose, price, high, low, volume, amount, date, time.
- Hong Kong quote fallback/search: Tencent smartbox and quote APIs.
  - Search: `https://proxy.finance.qq.com/ifzqgtimg/appstock/smartbox/search/get?q={keyword}`
  - Quote: `https://qt.gtimg.cn/q=r_{symbol}&fmt=json`

## History/K-line sources

- Stock chart image fallback: Sina static charts.
  - Daily: `https://image.sinajs.cn/newchart/daily/n/{symbol}.gif`
  - Weekly: `https://image.sinajs.cn/newchart/weekly/n/{symbol}.gif`
  - Monthly: `https://image.sinajs.cn/newchart/monthly/n/{symbol}.gif`
- A-share K-line: Eastmoney `push2his.eastmoney.com/api/qt/stock/kline/get`.
  - `secid`: `1.xxxxxx` for Shanghai, `0.xxxxxx` for Shenzhen/BJ fallback.
  - Daily line `klt=101`, non-adjusted `fqt=0`.
- A-share/HK K-line fallback: Tencent `https://web.ifzq.gtimg.cn/appstock/app/fqkline/get`.
  - Param format: `{symbol},day,{start},{end},{bars},qfq`.
  - A-share symbols use `sh600036`/`sz000001`; HK symbols use `hk00700`.
- A-share K-line fallback: Sohu `http://q.stock.sohu.com/hisHq`.
  - Code format: `cn_600036`.
  - The response is JSONP with `historySearchHandler(...)`.
- Fund net value history: Eastmoney F10:
  - `http://fund.eastmoney.com/f10/F10DataApi.aspx?type=lsjz&code={fundCode}&page=1&per={bars}`
  - Parse rows from HTML table.

## Output expectations

Always present financial data as informational, not investment advice. Mention source failures and timestamps. For real-time market data, stale or delayed fields are normal.
