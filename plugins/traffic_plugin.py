"""
Traffic plugin — commute travel times and nearby incidents via TomTom.

Free tier at developer.tomtom.com (2,500 requests/day across most APIs,
no credit card required). Create an API key under My Apps → Add API Key.

Origins/destinations/addresses are geocoded automatically via TomTom's
Search API, so plain street addresses work — "lat,lon" is also accepted
and skips the geocoding call.

Config:
  traffic:
    api_key: ${TOMTOM_API_KEY}
    routes:
      - name: Home to Work
        origin: 123 Main St, St. Louis, MO         # address or "lat,lon"
        destination: 456 Oak Ave, St. Louis, MO
    incidents:
      - name: Downtown
        address: Downtown St. Louis, MO   # or bbox: minLon,minLat,maxLon,maxLat
        radius_m: 5000                    # used with 'address', default 5000
        max_incidents: 5
"""

import math
import re

import requests

GEOCODE_URL   = 'https://api.tomtom.com/search/2/geocode'
ROUTING_URL   = 'https://api.tomtom.com/routing/1/calculateRoute'
INCIDENTS_URL = 'https://api.tomtom.com/traffic/services/5/incidentDetails'

_COORD_RE = re.compile(r'^\s*-?\d+(\.\d+)?\s*,\s*-?\d+(\.\d+)?\s*$')


def _geocode(address, api_key):
    url = f'{GEOCODE_URL}/{requests.utils.quote(address)}.json'
    try:
        resp = requests.get(url, params={'key': api_key, 'limit': 1}, timeout=10)
        resp.raise_for_status()
        results = resp.json().get('results', [])
        if not results:
            print(f'  [traffic] no geocoding match for "{address}"')
            return None
        pos = results[0]['position']
        return pos['lat'], pos['lon']
    except Exception as e:
        print(f'  [traffic] geocoding failed for "{address}": {e}')
        return None


def _resolve_point(value, api_key):
    """Accepts 'lat,lon' as-is, or geocodes a free-text address."""
    if _COORD_RE.match(value):
        lat_str, lon_str = value.split(',')
        return float(lat_str), float(lon_str)
    return _geocode(value, api_key)


def _bbox_from_point(lat, lon, radius_m):
    lat_offset = radius_m / 111_320
    lon_offset = radius_m / (111_320 * math.cos(math.radians(lat)))
    return f'{lon - lon_offset},{lat - lat_offset},{lon + lon_offset},{lat + lat_offset}'


def _route_summary(origin, destination, api_key):
    url = f'{ROUTING_URL}/{origin[0]},{origin[1]}:{destination[0]},{destination[1]}/json'
    try:
        resp = requests.get(
            url,
            params={'key': api_key, 'traffic': 'true'},
            timeout=10,
        )
        resp.raise_for_status()
        routes = resp.json().get('routes', [])
        return routes[0].get('summary') if routes else None
    except Exception as e:
        print(f'  [traffic] route fetch failed for {origin} -> {destination}: {e}')
        return None


def _fmt_route(name, summary):
    live_s   = summary.get('travelTimeInSeconds')
    normal_s = summary.get('noTrafficTravelTimeInSeconds')
    if live_s is None:
        return None

    live_min = round(live_s / 60)
    line = f'- {name}: {live_min} min'

    if normal_s:
        delay_min = round((live_s - normal_s) / 60)
        if delay_min >= 1:
            line += f' (+{delay_min} min vs. normal)'
        else:
            line += ' (normal traffic)'
    return line


def _incidents(bbox, api_key, max_incidents):
    try:
        resp = requests.get(
            INCIDENTS_URL,
            params={
                'key': api_key,
                'bbox': bbox,
                'fields': '{incidents{properties{iconCategory,events{description}}}}',
                'language': 'en-US',
            },
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json().get('incidents', [])[:max_incidents]
    except Exception as e:
        print(f'  [traffic] incidents fetch failed for bbox {bbox}: {e}')
        return []


def _fmt_incident(incident):
    events = (incident.get('properties') or {}).get('events', [])
    descriptions = [e.get('description') for e in events if e.get('description')]
    return f'- {"; ".join(descriptions)}' if descriptions else None


def run(config):
    cfg = config.get('traffic', {})
    if not cfg:
        return None

    api_key = cfg.get('api_key')
    if not api_key:
        print('  [traffic] api_key required (free at developer.tomtom.com)')
        return None

    blocks = []

    for route in cfg.get('routes', []):
        name        = route.get('name', '?')
        origin      = route.get('origin')
        destination = route.get('destination')
        if not origin or not destination:
            print(f'  [traffic] route "{name}" missing origin/destination — skipping')
            continue

        origin_point      = _resolve_point(origin, api_key)
        destination_point = _resolve_point(destination, api_key)
        if not origin_point or not destination_point:
            continue

        summary = _route_summary(origin_point, destination_point, api_key)
        if not summary:
            continue

        line = _fmt_route(name, summary)
        if line:
            blocks.append(line)

    incident_blocks = []
    for area in cfg.get('incidents', []):
        name    = area.get('name', '?')
        bbox    = area.get('bbox')
        address = area.get('address')

        if not bbox and address:
            point = _resolve_point(address, api_key)
            if not point:
                continue
            radius_m = int(area.get('radius_m', 5000))
            bbox = _bbox_from_point(point[0], point[1], radius_m)

        if not bbox:
            print(f'  [traffic] incident area "{name}" missing bbox/address — skipping')
            continue

        max_incidents = int(area.get('max_incidents', 5))
        incidents = _incidents(bbox, api_key, max_incidents)
        lines = [line for i in incidents if (line := _fmt_incident(i))]
        if lines:
            incident_blocks.append(f'### {name} ###\n\n' + '\n'.join(lines))

    if not blocks and not incident_blocks:
        return None

    sections = []
    if blocks:
        sections.append('\n'.join(blocks))
    if incident_blocks:
        sections.append('\n\n'.join(incident_blocks))

    return (
        f'\nTraffic\n-------\n\n'
        + '\n\n'.join(sections)
        + '\n'
    )
