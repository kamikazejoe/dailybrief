"""
Astronomy plugin — shows sunrise, sunset, day length, and moon phase.

Requires: astral  (pip install astral)

Config:
  astronomy:
    latitude:  38.6270
    longitude: -90.1994
    timezone:  America/Chicago   # optional; defaults to system timezone
    show:                        # optional; omit to show the four defaults
      - sunrise
      - sunset
      - day_length
      - moon_phase
      # additional fields available:
      # - dawn
      # - noon
      # - dusk
"""

import datetime as dt

try:
    from astral import LocationInfo
    from astral.sun import sun
    from astral.moon import phase as moon_phase
except ImportError as e:
    raise ImportError(f'Install with: pip install astral — {e}')

DIVIDER = '=' * 60

_PHASES = [
    (0.5,  'New Moon'),
    (6.5,  'Waxing Crescent'),
    (7.5,  'First Quarter'),
    (13.5, 'Waxing Gibbous'),
    (14.5, 'Full Moon'),
    (20.5, 'Waning Gibbous'),
    (21.5, 'Last Quarter'),
    (27.5, 'Waning Crescent'),
    (28.0, 'New Moon'),
]

_DEFAULT_SHOW = ('sunrise', 'sunset', 'day_length', 'moon_phase')


def _phase_name(p):
    for threshold, name in _PHASES:
        if p <= threshold:
            return name
    return 'New Moon'


def run(config):
    cfg = config.get('astronomy', {})
    if not cfg:
        return None

    lat = cfg.get('latitude')
    lon = cfg.get('longitude')
    if lat is None or lon is None:
        print('  [astronomy] latitude and longitude are required')
        return None

    tz_name = cfg.get('timezone')
    if not tz_name:
        tz_name = str(dt.datetime.now().astimezone().tzinfo)

    location = LocationInfo(
        name='dailybrief',
        region='',
        timezone=tz_name,
        latitude=float(lat),
        longitude=float(lon),
    )

    today = dt.date.today()

    try:
        import zoneinfo
        tz = zoneinfo.ZoneInfo(tz_name)
    except Exception:
        tz = dt.timezone.utc

    try:
        s = sun(location.observer, date=today, tzinfo=tz)
    except Exception as e:
        print(f'  [astronomy] sun calculation failed: {e}')
        return None

    show = set(cfg.get('show') or _DEFAULT_SHOW)

    lines = []

    def _fmt(key):
        return s[key].strftime('%H:%M') if key in s else None

    if 'dawn' in show:
        t = _fmt('dawn')
        if t:
            lines.append(f'Dawn:       {t}')

    if 'sunrise' in show:
        try:
            lines.append(f'Sunrise:    {s["sunrise"].strftime("%H:%M")}')
        except Exception as e:
            print(f'  [astronomy] sunrise formatting failed: {e}')

    if 'noon' in show:
        t = _fmt('noon')
        if t:
            lines.append(f'Solar noon: {t}')

    if 'sunset' in show:
        try:
            lines.append(f'Sunset:     {s["sunset"].strftime("%H:%M")}')
        except Exception as e:
            print(f'  [astronomy] sunset formatting failed: {e}')

    if 'dusk' in show:
        t = _fmt('dusk')
        if t:
            lines.append(f'Dusk:       {t}')

    if 'day_length' in show:
        try:
            length = s['sunset'] - s['sunrise']
            hours, rem = divmod(int(length.total_seconds()), 3600)
            minutes = rem // 60
            lines.append(f'Day length: {hours}h {minutes:02d}m')
        except Exception as e:
            print(f'  [astronomy] day length calculation failed: {e}')

    if 'moon_phase' in show:
        try:
            phase = moon_phase(today)
            lines.append(f'Moon:       {_phase_name(phase)}')
        except Exception as e:
            print(f'  [astronomy] moon phase calculation failed: {e}')

    if not lines:
        return None

    return f'\n{DIVIDER}\nASTRONOMY\n{DIVIDER}\n' + '\n'.join(lines) + '\n'
