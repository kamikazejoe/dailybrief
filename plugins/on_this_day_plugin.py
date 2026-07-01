"""
On This Day plugin — historical events from Wikipedia for today's date.

No API key required.

Config:
  on_this_day:
    max_items: 5
    type: events   # events | births | deaths | holidays
"""

import datetime as dt
import requests

DIVIDER = '=' * 60


def run(config):
    cfg = config.get('on_this_day', {})
    if not cfg and cfg != {}:
        return None
    # Allow empty dict — still runs with defaults
    if cfg is None:
        return None

    max_items   = cfg.get('max_items', 5)
    event_type  = cfg.get('type', 'events')
    today       = dt.date.today()

    url = (
        f'https://en.wikipedia.org/api/rest_v1/feed/onthisday'
        f'/{event_type}/{today.month}/{today.day}'
    )

    try:
        resp = requests.get(
            url,
            timeout=10,
            headers={'User-Agent': 'dailybrief/1.0 (personal daily briefing generator)'},
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f'  [on_this_day] fetch failed: {e}')
        return None

    items = data.get(event_type, [])
    if not items:
        return None

    lines = []
    for item in items[:max_items]:
        year = item.get('year', '?')
        text = item.get('text', '').strip()
        lines.append(f'  {year}: {text}')

    if not lines:
        return None

    return (
        f'\n{DIVIDER}\nON THIS DAY\n{DIVIDER}\n'
        + '\n'.join(lines)
        + '\n'
    )
