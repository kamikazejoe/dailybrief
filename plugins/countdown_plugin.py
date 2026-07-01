"""
Countdown plugin — shows days remaining until named future dates.

Past events are silently skipped.  Use max_days to hide events that are too
far out to be worth showing yet.

Config:
  countdowns:
    max_days: 90        # optional: hide events further away than this
    events:
      - name: Conference
        date: 2026-09-15
      - name: Vacation
        date: 2026-08-01
"""

import datetime as dt

DIVIDER = '=' * 60


def run(config):
    cfg = config.get('countdowns', {})
    if not cfg:
        return None

    events = cfg.get('events', [])
    if not events:
        return None

    today    = dt.date.today()
    max_days = cfg.get('max_days')
    lines    = []

    for event in events:
        if not event.get('enabled', True):
            continue
        name = event.get('name', 'Unnamed')
        raw  = event.get('date')
        if not raw:
            print(f'  [countdown] "{name}" has no date — skipping')
            continue
        try:
            target = dt.date.fromisoformat(str(raw))
        except ValueError as e:
            print(f'  [countdown] bad date for "{name}": {e}')
            continue

        days = (target - today).days

        if days < 0:
            continue  # past
        if max_days is not None and days > max_days:
            continue  # too far out

        date_str = target.strftime('%B %d, %Y')
        if days == 0:
            lines.append(f'*** TODAY: {name}! ***')
        elif days == 1:
            lines.append(f'   1 day  until {name}  ({date_str})')
        else:
            lines.append(f'{days:4d} days until {name}  ({date_str})')

    if not lines:
        return None

    return f'\n{DIVIDER}\nCOUNTDOWNS\n{DIVIDER}\n' + '\n'.join(lines) + '\n'
