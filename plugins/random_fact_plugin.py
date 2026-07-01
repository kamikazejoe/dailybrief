"""
Random fact plugin — fetches a random fact from uselessfacts.jsph.pl.

No API key required.  Add 'random_fact_plugin' to the plugins list and
add an empty 'random_fact:' block to config to enable.

Config:
  random_fact: {}   # no options needed
"""

import requests

DIVIDER = '=' * 60
API_URL = 'https://uselessfacts.jsph.pl/api/v2/facts/random'


def run(config):
    cfg = config.get('random_fact')
    if cfg is None:
        return None

    try:
        resp = requests.get(API_URL, params={'language': 'en'}, timeout=10)
        resp.raise_for_status()
        fact = resp.json().get('text', '').strip()
    except Exception as e:
        print(f'  [random_fact] fetch failed: {e}')
        return None

    if not fact:
        return None

    return f'\n{DIVIDER}\nRANDOM FACT\n{DIVIDER}\n{fact}\n'
