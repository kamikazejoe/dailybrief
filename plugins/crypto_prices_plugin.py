"""
Crypto prices plugin — shows current price and 24h change via CoinGecko.

No API key required.

Config:
  crypto_prices:
    currency: usd          # any CoinGecko supported vs_currency
    coins:
      - id: bitcoin        # CoinGecko coin ID (find at coingecko.com)
        symbol: BTC        # display label
      - id: ethereum
        symbol: ETH
      - id: solana
        symbol: SOL
"""

import requests

DIVIDER  = '=' * 60
BASE_URL = 'https://api.coingecko.com/api/v3/simple/price'


def run(config):
    cfg = config.get('crypto_prices', {})
    if not cfg:
        return None

    coins    = cfg.get('coins', [])
    currency = cfg.get('currency', 'usd').lower()

    if not coins:
        print('  [crypto_prices] no coins configured')
        return None

    ids      = [c['id'] for c in coins if c.get('id')]
    id_map   = {c['id']: c.get('symbol', c['id'].upper()) for c in coins}

    try:
        resp = requests.get(
            BASE_URL,
            params={
                'ids':               ','.join(ids),
                'vs_currencies':     currency,
                'include_24hr_change': 'true',
            },
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f'  [crypto_prices] fetch failed: {e}')
        return None

    lines = []
    for coin_id in ids:
        quote = data.get(coin_id)
        if not quote:
            continue
        symbol  = id_map.get(coin_id, coin_id.upper())
        price   = quote.get(currency)
        chg     = quote.get(f'{currency}_24h_change')

        if price is None:
            continue

        price_str = f'{price:,.2f}' if price < 10_000 else f'{price:,.0f}'
        if chg is not None:
            arrow = '▲' if chg > 0 else '▼' if chg < 0 else '–'
            chg_str = f'  {arrow} {abs(chg):.2f}%'
        else:
            chg_str = ''
        lines.append(f'  {symbol:<6} {currency.upper()} {price_str}{chg_str}')

    if not lines:
        return None

    return (
        f'\n{DIVIDER}\nCRYPTO PRICES\n{DIVIDER}\n'
        + '\n'.join(lines)
        + '\n'
    )
