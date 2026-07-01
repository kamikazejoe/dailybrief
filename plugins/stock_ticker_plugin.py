"""
Stock ticker plugin — shows current price, daily change, and an optional
ASCII sparkline, all via Yahoo Finance's public (unofficial) chart endpoint.

No API key required.

Config:
  stock_ticker:
    show_chart: false      # optional: adds an ASCII sparkline per symbol
    chart_days: 7          # optional: lookback window for the chart (default 7)
    symbols:
      - AAPL
      - MSFT
      - GOOG
"""

import requests

from plugins._chart import sparkline

CHART_URL = 'https://query1.finance.yahoo.com/v8/finance/chart/{symbol}'
HEADERS   = {'User-Agent': 'Mozilla/5.0'}


def _fetch(symbol, days):
    try:
        resp = requests.get(
            CHART_URL.format(symbol=symbol),
            params={'range': f'{max(days, 5)}d', 'interval': '1d'},
            headers=HEADERS,
            timeout=10,
        )
        resp.raise_for_status()
        result = resp.json()['chart']['result'][0]
        closes = [c for c in result['indicators']['quote'][0]['close'] if c is not None]
        if len(closes) < 2:
            return None
        price      = result['meta'].get('regularMarketPrice', closes[-1])
        prev_close = closes[-2]
        return {
            'symbol':     symbol,
            'price':      price,
            'change_pct': (price - prev_close) / prev_close * 100,
            'closes':     closes,
        }
    except Exception as e:
        print(f'  [stock_ticker] {symbol} failed: {e}')
        return None


def _fmt(q):
    price   = q['price']
    chg_pct = q['change_pct']
    arrow   = '▲' if chg_pct > 0 else '▼' if chg_pct < 0 else '–'
    return f'- {q["symbol"]} {price:,.2f}  {arrow} {abs(chg_pct):.2f}%'


def run(config):
    cfg = config.get('stock_ticker', {})
    if not cfg:
        return None

    symbols    = [str(s).upper() for s in cfg.get('symbols', [])]
    show_chart = cfg.get('show_chart', False)
    chart_days = int(cfg.get('chart_days', 7))

    if not symbols:
        print('  [stock_ticker] no symbols configured')
        return None

    lines = []
    for symbol in symbols:
        q = _fetch(symbol, chart_days)
        if not q:
            continue
        lines.append(_fmt(q))

        if show_chart:
            chart = sparkline(q['closes'][-chart_days:])
            if chart:
                lines.append(f'  - `{chart}` ({chart_days}d)')

    if not lines:
        return None

    return (
        f'\nStock Prices\n------------\n\n'
        + '\n'.join(lines)
        + '\n'
    )
