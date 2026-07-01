"""
Stock ticker plugin — shows current price and daily change via Finnhub.

Requires a free API key: finnhub.io → sign up → Dashboard → API Keys.
Free tier: 60 API calls/minute — more than enough for a daily brief.

Config:
  stock_ticker:
    api_key: ${FINNHUB_API_KEY}
    symbols:
      - AAPL
      - MSFT
      - GOOG
"""

import requests

DIVIDER  = '=' * 60
BASE_URL = 'https://finnhub.io/api/v1/quote'


def _fetch(symbol, api_key):
    try:
        resp = requests.get(
            BASE_URL,
            params={'symbol': symbol, 'token': api_key},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        return {
            'symbol':     symbol,
            'price':      data.get('c'),     # current price
            'change_pct': data.get('dp'),    # percent change
        }
    except Exception as e:
        print(f'  [stock_ticker] {symbol} failed: {e}')
        return None


def _fmt(q):
    price   = q['price']
    chg_pct = q['change_pct']

    price_str = f'{price:,.2f}'
    if chg_pct is not None:
        arrow = '▲' if chg_pct > 0 else '▼' if chg_pct < 0 else '–'
        chg   = f'  {arrow} {abs(chg_pct):.2f}%'
    else:
        chg = ''
    return f'  {q["symbol"]:<6} {price_str}{chg}'


def run(config):
    cfg = config.get('stock_ticker', {})
    if not cfg:
        return None

    api_key = cfg.get('api_key')
    if not api_key:
        print('  [stock_ticker] api_key required (free at finnhub.io)')
        return None

    symbols = [str(s).upper() for s in cfg.get('symbols', [])]
    if not symbols:
        print('  [stock_ticker] no symbols configured')
        return None

    lines = []
    for symbol in symbols:
        q = _fetch(symbol, api_key)
        if q and q['price']:
            lines.append(_fmt(q))

    if not lines:
        return None

    return (
        f'\n{DIVIDER}\nSTOCK PRICES\n{DIVIDER}\n'
        + '\n'.join(lines)
        + '\n'
    )
