"""
Air quality plugin — shows AQI and dominant pollutant via OpenWeatherMap.

Requires a free API key: openweathermap.org → sign up → API keys.

Config:
  air_quality:
    latitude:  38.6270
    longitude: -90.1994
    api_key:   ${OWM_API_KEY}
    # show_components: false   # set true to list all measured pollutants
"""

import requests

DIVIDER = '=' * 60

_AQI_LABELS = {
    1: 'Good',
    2: 'Fair',
    3: 'Moderate',
    4: 'Poor',
    5: 'Very Poor',
}

_COMPONENT_LABELS = {
    'co':    'CO',
    'no':    'NO',
    'no2':   'NO₂',
    'o3':    'O₃',
    'so2':   'SO₂',
    'pm2_5': 'PM2.5',
    'pm10':  'PM10',
    'nh3':   'NH₃',
}

# Rough dominance order — higher weight = more likely to be the "main" pollutant
_DOMINANCE = ['pm2_5', 'pm10', 'o3', 'no2', 'so2', 'co', 'no', 'nh3']


def _dominant(components):
    """Return the label of the component with the highest relative impact."""
    present = {k: v for k, v in components.items() if v and v > 0}
    if not present:
        return None
    for key in _DOMINANCE:
        if key in present:
            return _COMPONENT_LABELS.get(key, key)
    return _COMPONENT_LABELS.get(max(present, key=present.get), None)


def run(config):
    cfg = config.get('air_quality', {})
    if not cfg:
        return None

    lat     = cfg.get('latitude')
    lon     = cfg.get('longitude')
    api_key = cfg.get('api_key')

    if lat is None or lon is None:
        print('  [air_quality] latitude and longitude are required')
        return None
    if not api_key:
        print('  [air_quality] api_key required (free at openweathermap.org)')
        return None

    try:
        resp = requests.get(
            'http://api.openweathermap.org/data/2.5/air_pollution',
            params={'lat': lat, 'lon': lon, 'appid': api_key},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f'  [air_quality] fetch failed: {e}')
        return None

    try:
        item       = data['list'][0]
        aqi        = item['main']['aqi']
        components = item.get('components', {})
    except (KeyError, IndexError) as e:
        print(f'  [air_quality] unexpected response: {e}')
        return None

    aqi_label = _AQI_LABELS.get(aqi, f'AQI {aqi}')
    dominant  = _dominant(components)
    dom_str   = f', main: {dominant}' if dominant else ''

    lines = [f'AQI: {aqi_label}{dom_str}']

    if cfg.get('show_components'):
        for key, label in _COMPONENT_LABELS.items():
            val = components.get(key)
            if val is not None:
                lines.append(f'  {label}: {val} µg/m³')

    return (
        f'\n{DIVIDER}\nAIR QUALITY\n{DIVIDER}\n'
        + '\n'.join(lines)
        + '\n'
    )
