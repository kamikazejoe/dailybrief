import requests


def run(config):
    cfg = config.get('weather', {})
    location = cfg.get('location')
    if not location:
        return None

    print(f'Fetching weather for {location}...')
    try:
        resp = requests.get(f'https://wttr.in/{location}?1FQT', timeout=10)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f'  Weather fetch failed: {e}')
        return None

    return f'\nWeather\n-------\n\n```\n{resp.text.rstrip()}\n```\n'
