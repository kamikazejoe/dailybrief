"""
Bedtime plugin — suggests a bedtime by working backward from your first
scheduled event of the day, accounting for how long you need to get ready
and how many hours of sleep you want.

Config:
  bedtime:
    sleep_hours: 8              # hours of sleep desired (default: 8)
    prep_minutes: 60            # minutes needed to get ready (default: 60)
    default_wake_time: "07:00"  # fallback wake time if no events are found

The plugin queries any configured ics_sources and caldav_sources.
If no timed events are found and no default_wake_time is set, returns nothing.
"""

import datetime as dt

DIVIDER = '=' * 60


def _first_timed_event_ics(config):
    sources = config.get('ics_sources', [])
    if not sources:
        return None
    try:
        import requests
        from icalendar import Calendar as iCal
    except ImportError:
        return None

    today    = dt.date.today()
    earliest = None
    for source in sources:
        name = source.get('name', source['url'])
        try:
            resp = requests.get(source['url'], timeout=15)
            resp.raise_for_status()
            cal = iCal.from_ical(resp.text)
            for comp in cal.walk():
                if comp.name != 'VEVENT':
                    continue
                dtstart = comp.get('DTSTART')
                if not dtstart or not isinstance(dtstart.dt, dt.datetime):
                    continue
                try:
                    local = dtstart.dt.astimezone()
                except Exception:
                    local = dtstart.dt
                if local.date() != today:
                    continue
                t = local.time()
                if earliest is None or t < earliest[0]:
                    earliest = (t, str(comp.get('SUMMARY', 'Untitled')))
        except Exception as e:
            print(f'  [bedtime] ICS {name}: {e}')
    return earliest


def _first_timed_event_caldav(config):
    sources = config.get('caldav_sources', [])
    if not sources:
        return None
    try:
        import caldav
        from icalendar import Calendar as iCal
    except ImportError:
        return None

    today    = dt.date.today()
    start    = dt.datetime.combine(today, dt.time.min, tzinfo=dt.timezone.utc)
    end      = dt.datetime.combine(today, dt.time.max, tzinfo=dt.timezone.utc)
    earliest = None

    for source in sources:
        if not source.get('fetch_events', True):
            continue
        name = source.get('name', source['url'])
        try:
            client = caldav.DAVClient(
                url=source['url'],
                username=source.get('username', ''),
                password=source.get('password', ''),
            )
            try:
                all_cals = client.principal().calendars()
            except Exception:
                all_cals = [client.calendar(url=source['url'])]
            name_filter = source.get('calendars')
            if name_filter:
                all_cals = [c for c in all_cals if c.name in name_filter]
            for cal in all_cals:
                for obj in cal.date_search(start=start, end=end, expand=True):
                    ical = iCal.from_ical(obj.data)
                    for comp in ical.walk():
                        if comp.name != 'VEVENT':
                            continue
                        dtstart = comp.get('DTSTART')
                        if not dtstart or not isinstance(dtstart.dt, dt.datetime):
                            continue
                        try:
                            local = dtstart.dt.astimezone()
                        except Exception:
                            local = dtstart.dt
                        if local.date() != today:
                            continue
                        t = local.time()
                        if earliest is None or t < earliest[0]:
                            earliest = (t, str(comp.get('SUMMARY', 'Untitled')))
        except Exception as e:
            print(f'  [bedtime] CalDAV {name}: {e}')
    return earliest


def run(config):
    cfg          = config.get('bedtime') or {}
    sleep_hours  = int(cfg.get('sleep_hours', 8))
    prep_minutes = int(cfg.get('prep_minutes', 60))
    default_wake = cfg.get('default_wake_time')

    ics_event    = _first_timed_event_ics(config)
    caldav_event = _first_timed_event_caldav(config)

    candidates = [e for e in [ics_event, caldav_event] if e is not None]

    if candidates:
        event_time, event_name = min(candidates, key=lambda x: x[0])
        wake_dt = (
            dt.datetime.combine(dt.date.today(), event_time)
            - dt.timedelta(minutes=prep_minutes)
        )
        first_line = f'First event:   {event_time.strftime("%H:%M")}  {event_name}'
        prep_line  = f'Prep time:     {prep_minutes} min  →  wake by {wake_dt.strftime("%I:%M %p").lstrip("0")}'
    elif default_wake:
        try:
            wake_time = dt.datetime.strptime(default_wake, '%H:%M').time()
        except ValueError:
            print(f'  [bedtime] invalid default_wake_time: {default_wake!r}')
            return None
        wake_dt    = dt.datetime.combine(dt.date.today(), wake_time)
        first_line = f'Wake time:     {wake_dt.strftime("%I:%M %p").lstrip("0")}  (no events scheduled)'
        prep_line  = None
    else:
        return None

    bedtime_dt  = wake_dt - dt.timedelta(hours=sleep_hours)
    bedtime_str = bedtime_dt.strftime('%I:%M %p').lstrip('0')

    lines = [first_line]
    if prep_line:
        lines.append(prep_line)
    lines.append(f'Sleep goal:    {sleep_hours} hrs')
    lines.append('')
    lines.append(f'Suggested bedtime:  {bedtime_str}')

    return f'\n{DIVIDER}\nBEDTIME\n{DIVIDER}\n' + '\n'.join(lines) + '\n'
