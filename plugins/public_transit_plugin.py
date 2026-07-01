"""
Public transit plugin — upcoming departures for configured stops.

Uses the TransitLand API (free tier at transit.land — registration required).
Find stop onestop IDs by browsing transit.land/stops or searching:
  https://transit.land/api/v2/rest/stops?search=Forest+Park

Config:
  public_transit:
    api_key: ${TRANSITLAND_API_KEY}
    max_departures: 3           # per stop
    stops:
      - name: Olive & Hanley
        onestop_id: s-dp3wm5yktd-olive~hanley
      - name: Forest Park Station
        onestop_id: s-dp3wk5-forestpark
"""

import requests

DIVIDER  = '=' * 60
BASE_URL = 'https://transit.land/api/v2/rest'


def _departures(stop_id, api_key, count):
    url = f'{BASE_URL}/stops/{stop_id}/departures'
    try:
        resp = requests.get(
            url,
            headers={'apikey': api_key},
            params={'per_page': count},
            timeout=10,
        )
        resp.raise_for_status()
        stops = resp.json().get('stops', [])
        return stops[0].get('departures', []) if stops else []
    except Exception as e:
        print(f'  [public_transit] fetch failed for {stop_id}: {e}')
        return []


def _fmt_departure(dep):
    route    = dep.get('route_short_name') or dep.get('route_long_name', '?')
    headsign = (dep.get('trip') or {}).get('trip_headsign', '')
    times    = dep.get('departure', {})
    # prefer estimated, fall back to scheduled
    raw_time = (
        times.get('estimated_local')
        or times.get('estimated')
        or times.get('scheduled_local')
        or times.get('scheduled')
        or ''
    )
    time_str = raw_time[:16].replace('T', ' ')

    parts = [f'  {route}']
    if headsign:
        parts.append(f'→ {headsign}')
    if time_str:
        parts.append(f'at {time_str}')
    return ' '.join(parts)


def run(config):
    cfg = config.get('public_transit', {})
    if not cfg:
        return None

    api_key = cfg.get('api_key')
    stops   = cfg.get('stops', [])

    if not api_key:
        print('  [public_transit] api_key required (free at transit.land)')
        return None
    if not stops:
        print('  [public_transit] no stops configured')
        return None

    max_dep = int(cfg.get('max_departures', 3))
    lines   = []

    for stop in stops:
        stop_name = stop.get('name', stop.get('onestop_id', '?'))
        stop_id   = stop.get('onestop_id')
        if not stop_id:
            print(f'  [public_transit] stop "{stop_name}" missing onestop_id — skipping')
            continue

        deps = _departures(stop_id, api_key, max_dep)
        if not deps:
            continue

        lines.append(f'[{stop_name}]')
        for dep in deps[:max_dep]:
            lines.append(_fmt_departure(dep))

    if not lines:
        return None

    return (
        f'\n{DIVIDER}\nPUBLIC TRANSIT\n{DIVIDER}\n'
        + '\n'.join(lines)
        + '\n'
    )
