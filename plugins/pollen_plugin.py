"""
Pollen plugin — shows today's peak pollen levels via Open-Meteo.

No API key required.

Available types: alder_pollen, birch_pollen, grass_pollen,
                 mugwort_pollen, olive_pollen, ragweed_pollen

Config:
  pollen:
    latitude:  38.6270
    longitude: -90.1994
    timezone:  America/Chicago   # IANA timezone; defaults to auto-detect
    types:                       # omit to show all non-zero types
      - grass_pollen
      - ragweed_pollen
"""

import datetime as dt
import requests

DIVIDER   = '=' * 60
API_URL   = 'https://air-quality-api.open-meteo.com/v1/air-quality'

_ALL_TYPES = (
    'alder_pollen',
    'birch_pollen',
    'grass_pollen',
    'mugwort_pollen',
    'olive_pollen',
    'ragweed_pollen',
)

_LABELS = {
    'alder_pollen':   'Alder',
    'birch_pollen':   'Birch',
    'grass_pollen':   'Grass',
    'mugwort_pollen': 'Mugwort',
    'olive_pollen':   'Olive',
    'ragweed_pollen': 'Ragweed',
}


def _level(grains):
    if grains < 1:   return 'None'
    if grains < 15:  return 'Low'
    if grains < 50:  return 'Moderate'
    if grains < 200: return 'High'
    return 'Very High'


def run(config):
    cfg = config.get('pollen', {})
    if not cfg:
        return None

    lat = cfg.get('latitude')
    lon = cfg.get('longitude')
    if lat is None or lon is None:
        print('  [pollen] latitude and longitude are required')
        return None

    timezone  = cfg.get('timezone', 'auto')
    requested = cfg.get('types') or list(_ALL_TYPES)
    # Filter to known types only
    selected  = [t for t in requested if t in _ALL_TYPES]
    if not selected:
        print(f'  [pollen] no valid pollen types configured')
        return None

    try:
        resp = requests.get(
            API_URL,
            params={
                'latitude':      lat,
                'longitude':     lon,
                'hourly':        ','.join(selected),
                'timezone':      timezone,
                'forecast_days': 1,
            },
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f'  [pollen] fetch failed: {e}')
        return None

    hourly     = data.get('hourly', {})
    times      = hourly.get('time', [])
    today_str  = dt.date.today().strftime('%Y-%m-%d')
    today_idx  = [i for i, t in enumerate(times) if t.startswith(today_str)]

    lines = []
    for ptype in selected:
        values       = hourly.get(ptype, [])
        today_values = [values[i] for i in today_idx if i < len(values) and values[i] is not None]
        peak         = max(today_values) if today_values else 0
        label        = _LABELS.get(ptype, ptype)
        lvl          = _level(peak)
        if peak > 0 or cfg.get('show_zero', False):
            lines.append(f'  {label:<10} {lvl}  ({peak:.0f} grains/m³)')

    if not lines:
        lines = ['  No significant pollen detected today.']

    return (
        f'\n{DIVIDER}\nPOLLEN\n{DIVIDER}\n'
        + '\n'.join(lines)
        + '\n'
    )
