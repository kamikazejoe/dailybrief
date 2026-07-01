"""
Moon phase plugin — fetches ASCII moon art from wttr.in.

No configuration required.  Add 'moon_plugin' to the plugins list to enable.

Mutually exclusive with the moon_phase field in astronomy_plugin; if you use
this plugin you may want to remove 'moon_phase' from astronomy.show.
"""

import requests


def run(config):
    try:
        resp = requests.get('https://wttr.in/Moon?T', timeout=15)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f'  [moon] fetch failed: {e}')
        return None

    return f'\nMoon Phase\n----------\n\n```\n{resp.text.rstrip()}\n```\n'
