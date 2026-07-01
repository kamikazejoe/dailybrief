"""
ICS plugin — fetches read-only calendar events from public or private ICS URLs
(Google Calendar public feeds, Outlook Web App calendar exports, etc.).

Requires: requests, icalendar  (pip install requests icalendar)
"""

import datetime as dt

try:
    import requests
    from icalendar import Calendar as iCal
except ImportError as e:
    raise ImportError(f'Install with: pip install requests icalendar — {e}')

def _unpack_dt(val):
    if isinstance(val, dt.datetime):
        try:
            local = val.astimezone()
            return local.date(), local.strftime('%H:%M')
        except Exception:
            return val.date(), val.strftime('%H:%M')
    if isinstance(val, dt.date):
        return val, 'All Day'
    return None, None


def _fetch(name, url):
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        return resp.text
    except requests.RequestException as e:
        print(f'  [{name}] fetch failed: {e}')
        return None


def _events_today(name, ics_text):
    today = dt.date.today()
    results = []
    try:
        cal = iCal.from_ical(ics_text)
        for comp in cal.walk():
            if comp.name != 'VEVENT':
                continue
            dtstart = comp.get('DTSTART')
            if not dtstart:
                continue
            date, time_str = _unpack_dt(dtstart.dt)
            if date != today:
                continue
            summary = str(comp.get('SUMMARY', 'Untitled'))
            results.append((time_str, summary))
    except Exception as e:
        print(f'  [{name}] parse error: {e}')
    results = sorted(results)
    print(f'  [{name}] events: {len(results)} found')
    return results


def _events_date_range(name, ics_text, start_date, end_date):
    results = []
    try:
        cal = iCal.from_ical(ics_text)
        for comp in cal.walk():
            if comp.name != 'VEVENT':
                continue
            dtstart = comp.get('DTSTART')
            if not dtstart:
                continue
            date, time_str = _unpack_dt(dtstart.dt)
            if date is None or not (start_date <= date <= end_date):
                continue
            summary = str(comp.get('SUMMARY', 'Untitled'))
            results.append((date, time_str, summary))
    except Exception as e:
        print(f'  [{name}] upcoming parse error: {e}')
    results = sorted(results)
    print(f'  [{name}] upcoming events: {len(results)} found')
    return results


def run(config):
    sources = config.get('ics_sources', [])
    if not sources:
        return None

    today           = dt.date.today()
    blocks          = []
    upcoming_blocks = []

    for source in sources:
        name      = source.get('name', source['url'])
        next_days = source.get('next_agenda_days')
        print(f'Fetching ICS: {name}')
        text = _fetch(name, source['url'])
        if not text:
            continue
        events = _events_today(name, text)
        if events:
            lines = [f'- [ ] {t}  {s}' for t, s in events]
            blocks.append(f'### {name} ###\n\n' + '\n'.join(lines))
        if next_days:
            tomorrow = today + dt.timedelta(days=1)
            future   = today + dt.timedelta(days=int(next_days))
            upcoming = _events_date_range(name, text, tomorrow, future)
            if upcoming:
                lines = [f'- {d.strftime("%a %b %d")}  {t}  {s}' for d, t, s in upcoming]
                upcoming_blocks.append(f'### {name} ###\n\n' + '\n'.join(lines))

    output = ''
    if blocks:
        output += f'\nICS Calendar Events\n-------------------\n\n' + '\n\n'.join(blocks) + '\n'
    if upcoming_blocks:
        output += f'\nICS Upcoming Events\n-------------------\n\n' + '\n\n'.join(upcoming_blocks) + '\n'

    return output if output else None
