"""
Home Assistant plugin — reports selected entity states, and can gate the
entire brief on a location entity (person/device_tracker) being in a
required zone. When the gate fails, this raises AbortBrief and no output
file is written for the run at all — not just this section.

Requires a long-lived access token:
  Home Assistant → profile (click your name) → Security →
  Long-Lived Access Tokens → Create Token.

Config:
  home_assistant:
    base_url: http://homeassistant.local:8123
    api_key:  ${HA_TOKEN}

    # Optional — abort the entire brief (no file written) unless this holds.
    # Put this plugin early in the 'plugins:' order so the gate runs before
    # other plugins do their own (slower) fetching.
    location:
      entity_id: person.joe        # a person or device_tracker entity
      required_state: home         # zone slug/name the entity's state must equal
      # skip_if_unavailable: true  # default; abort if the entity can't be read at all

    history_hours: 24             # default lookback window for sensors with show_history: true

    sensors:
      - entity_id: sensor.living_room_temperature
        name: Living Room Temp
        unit: true                 # append the HA-reported unit_of_measurement
        show_history: true         # adds an ASCII sparkline + min/max over history_hours
        # history_hours: 12        # optional per-sensor override
      - entity_id: binary_sensor.garage_door
        name: Garage Door
        map:                       # optional friendly value mapping
          "on": Open
          "off": Closed
"""

import datetime

import requests

from plugins._abort import AbortBrief
from plugins._chart import sparkline

_TIMEOUT = 10


def _headers(api_key):
    return {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
    }


def _get_state(base_url, api_key, entity_id):
    resp = requests.get(
        f'{base_url.rstrip("/")}/api/states/{entity_id}',
        headers=_headers(api_key),
        timeout=_TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()


def _get_numeric_history(base_url, api_key, entity_id, hours):
    """Return the numeric state values for entity_id over the past `hours`, oldest first."""
    now = datetime.datetime.now(datetime.timezone.utc)
    start = (now - datetime.timedelta(hours=hours)).strftime('%Y-%m-%dT%H:%M:%SZ')
    resp = requests.get(
        f'{base_url.rstrip("/")}/api/history/period/{start}',
        params={
            'filter_entity_id': entity_id,
            'minimal_response': 'true',
            'no_attributes': 'true',
        },
        headers=_headers(api_key),
        timeout=_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    if not data:
        return []
    values = []
    for item in data[0]:
        try:
            values.append(float(item['state']))
        except (TypeError, ValueError):
            continue
    return values


def _check_location(base_url, api_key, cfg):
    """Raise AbortBrief if a location gate is configured and not satisfied."""
    entity_id = cfg.get('entity_id')
    required = cfg.get('required_state')
    if not entity_id or not required:
        print('  [home_assistant] location.entity_id and required_state are both required')
        return

    skip_if_unavailable = cfg.get('skip_if_unavailable', True)

    try:
        state = _get_state(base_url, api_key, entity_id)['state']
    except Exception as e:
        print(f'  [home_assistant] location lookup failed: {e}')
        if skip_if_unavailable:
            raise AbortBrief(f'could not determine location of {entity_id}')
        return

    if state != required:
        raise AbortBrief(f'{entity_id} is "{state}", not required zone "{required}"')


def _format_sensor(base_url, api_key, sensor_cfg, default_history_hours):
    entity_id = sensor_cfg.get('entity_id')
    if not entity_id:
        return None
    name = sensor_cfg.get('name', entity_id)

    try:
        data = _get_state(base_url, api_key, entity_id)
    except Exception as e:
        print(f'  [home_assistant] fetch failed for {entity_id}: {e}')
        return None

    state = data.get('state')
    mapping = sensor_cfg.get('map')
    if mapping and state in mapping:
        state = mapping[state]
    elif sensor_cfg.get('unit'):
        unit = data.get('attributes', {}).get('unit_of_measurement')
        if unit:
            state = f'{state} {unit}'

    lines = [f'- **{name}:** {state}']

    if sensor_cfg.get('show_history'):
        hours = int(sensor_cfg.get('history_hours', default_history_hours))
        try:
            values = _get_numeric_history(base_url, api_key, entity_id, hours)
        except Exception as e:
            print(f'  [home_assistant] history fetch failed for {entity_id}: {e}')
            values = []
        chart = sparkline(values) if len(values) >= 2 else None
        if chart:
            lines.append(f'  - `{chart}` last {hours}h (min {min(values):g}, max {max(values):g})')

    return '\n'.join(lines)


def run(config):
    cfg = config.get('home_assistant', {})
    if not cfg:
        return None

    base_url = cfg.get('base_url')
    api_key = cfg.get('api_key')
    if not base_url or not api_key:
        print('  [home_assistant] base_url and api_key are required')
        return None

    location_cfg = cfg.get('location')
    if location_cfg:
        _check_location(base_url, api_key, location_cfg)

    default_history_hours = int(cfg.get('history_hours', 24))

    lines = []
    for sensor_cfg in cfg.get('sensors', []):
        line = _format_sensor(base_url, api_key, sensor_cfg, default_history_hours)
        if line:
            lines.append(line)

    if not lines:
        return None

    return (
        '\nHome Assistant\n--------------\n\n'
        + '\n'.join(lines)
        + '\n'
    )
