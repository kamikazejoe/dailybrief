"""
Quote of the day plugin — selects a quote from a local text file.

One quote per line.  Selection is deterministic by default (same quote all day,
cycles through the file over time) or random if you prefer.

Config:
  quote_of_the_day:
    file: ~/quotes.txt
    selection: daily   # daily (deterministic, rotates) | random
"""

import datetime as dt
import os
import random

DIVIDER = '=' * 60


def run(config):
    cfg = config.get('quote_of_the_day', {})
    if not cfg:
        return None

    file_path = cfg.get('file')
    if not file_path:
        print('  [quote_of_the_day] "file" path is required')
        return None

    path = os.path.expanduser(file_path)

    try:
        with open(path) as fh:
            quotes = [q.strip() for q in fh if q.strip()]
    except FileNotFoundError:
        print(f'  [quote_of_the_day] file not found: {path}')
        return None
    except Exception as e:
        print(f'  [quote_of_the_day] read failed: {e}')
        return None

    if not quotes:
        print(f'  [quote_of_the_day] file is empty: {path}')
        return None

    selection = cfg.get('selection', 'daily')
    if selection == 'random':
        quote = random.choice(quotes)
    else:
        # Rotate through the list: same quote all day, advances each day
        idx   = dt.date.today().toordinal() % len(quotes)
        quote = quotes[idx]

    return (
        f'\n{DIVIDER}\nQUOTE OF THE DAY\n{DIVIDER}\n{quote}\n'
    )
