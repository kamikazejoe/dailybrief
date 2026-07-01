"""
CalDAV plugin — fetches events (VEVENT) and tasks (VTODO) from any CalDAV
server.  Works with Nextcloud, iCloud, and generic CalDAV endpoints.

Requires: caldav, icalendar  (pip install caldav icalendar)
"""

import datetime as dt

try:
    import caldav
    from icalendar import Calendar as iCal
except ImportError as e:
    raise ImportError(f'Install with: pip install caldav icalendar — {e}')

DIVIDER = '=' * 60


# ── helpers ───────────────────────────────────────────────────────────────────

def _unpack_dt(val):
    """Return (date, time_str) from a datetime or date value."""
    if isinstance(val, dt.datetime):
        try:
            local = val.astimezone()
            return local.date(), local.strftime('%H:%M')
        except Exception:
            return val.date(), val.strftime('%H:%M')
    if isinstance(val, dt.date):
        return val, 'All Day'
    return None, None


def _supported_components(calendar):
    """Return the set of component types this calendar supports (e.g. {'VEVENT'})."""
    try:
        return set(calendar.get_supported_components())
    except Exception:
        return {'VEVENT', 'VTODO'}  # assume both if we can't tell


def _get_calendars(source):
    """
    Connect to a CalDAV source and return a list of Calendar objects.

    Strategy:
      1. Try principal discovery (works for Nextcloud, iCloud, standard servers).
      2. Fall back to treating the URL as a direct calendar reference.

    An optional 'calendars' list in the source config filters by display name.
    """
    client = caldav.DAVClient(
        url=source['url'],
        username=source.get('username', ''),
        password=source.get('password', ''),
    )
    name_filter = source.get('calendars')

    calendars = []
    try:
        principal = client.principal()
        all_cals = principal.calendars()
        if name_filter:
            calendars = [c for c in all_cals if c.name in name_filter]
        else:
            calendars = list(all_cals)
        print(f'  Found {len(calendars)} calendar(s): {[c.name for c in calendars]}')
    except Exception as discovery_err:
        print(f'  Principal discovery failed: {discovery_err}')

    if not calendars:
        print(f'  Falling back to direct URL: {source["url"]}')
        try:
            calendars = [client.calendar(url=source['url'])]
        except Exception as e:
            print(f'  Direct URL also failed: {e}')

    return calendars


def _events_today(calendar, label):
    today = dt.date.today()
    start = dt.datetime.combine(today, dt.time.min, tzinfo=dt.timezone.utc)
    end   = dt.datetime.combine(today, dt.time.max, tzinfo=dt.timezone.utc)
    try:
        results = calendar.date_search(start=start, end=end, expand=True)
        print(f'  [{label}] events: {len(results)} found')
        return results
    except Exception as e:
        print(f'  [{label}] event search failed: {e}')
        return []


def _fetch_range(calendar, label, start_date, end_date):
    start = dt.datetime.combine(start_date, dt.time.min, tzinfo=dt.timezone.utc)
    end   = dt.datetime.combine(end_date,   dt.time.max, tzinfo=dt.timezone.utc)
    try:
        results = calendar.date_search(start=start, end=end, expand=True)
        print(f'  [{label}] upcoming: {len(results)} found')
        return results
    except Exception as e:
        print(f'  [{label}] upcoming search failed: {e}')
        return []


def _todos_pending(calendar, label):
    try:
        results = calendar.todos()
        print(f'  [{label}] todos: {len(results)} found')
        return results
    except Exception as e:
        print(f'  [{label}] todo fetch failed: {e}')
        return []


# ── parsing ───────────────────────────────────────────────────────────────────

def _parse_events(raw_objects):
    """Return sorted list of (time_str, summary) for today's VEVENTs."""
    today = dt.date.today()
    results = []
    for obj in raw_objects:
        try:
            cal = iCal.from_ical(obj.data)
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
            print(f'  Event parse error: {e}')
    return sorted(results)


def _parse_events_dated(raw_objects, start_date, end_date):
    """Return sorted list of (date, time_str, summary) for VEVENTs in the date range."""
    results = []
    for obj in raw_objects:
        try:
            cal = iCal.from_ical(obj.data)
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
            print(f'  Event parse error: {e}')
    return sorted(results)


def _parse_todos(raw_objects):
    """Return list of summaries for incomplete VTODOs due today or overdue."""
    today = dt.date.today()
    results = []
    for obj in raw_objects:
        try:
            cal = iCal.from_ical(obj.data)
            for comp in cal.walk():
                if comp.name != 'VTODO':
                    continue
                status = str(comp.get('STATUS', 'NEEDS-ACTION')).upper()
                if status in ('COMPLETED', 'CANCELLED'):
                    continue
                due = comp.get('DUE')
                if due:
                    due_date, _ = _unpack_dt(due.dt)
                    if due_date and due_date > today:
                        continue
                summary = str(comp.get('SUMMARY', 'Untitled'))
                results.append(summary)
        except Exception as e:
            print(f'  Todo parse error: {e}')
    return results


# ── main entry point ──────────────────────────────────────────────────────────

def run(config):
    sources = config.get('caldav_sources', [])
    if not sources:
        return None

    today           = dt.date.today()
    event_blocks    = []
    task_blocks     = []
    upcoming_blocks = []

    for source in sources:
        src_name  = source.get('name', source['url'])
        next_days = source.get('next_agenda_days')
        print(f'Connecting to CalDAV: {src_name}')
        calendars = _get_calendars(source)
        if not calendars:
            print(f'  No calendars found for {src_name}')
            continue

        fetch_events = source.get('fetch_events', True)
        fetch_todos  = source.get('fetch_todos', True)

        src_events   = []  # (time_str, summary, label)
        src_tasks    = []  # (summary, label)
        src_upcoming = []  # (date, time_str, summary, label)

        for cal in calendars:
            try:
                cal_name = cal.name or ''
            except Exception:
                cal_name = ''

            label      = f'{src_name} / {cal_name}' if cal_name else src_name
            components = _supported_components(cal)

            if fetch_events and 'VEVENT' in components:
                for time_str, summary in _parse_events(_events_today(cal, label)):
                    src_events.append((time_str, summary, label))
                if next_days:
                    tomorrow = today + dt.timedelta(days=1)
                    future   = today + dt.timedelta(days=int(next_days))
                    raw = _fetch_range(cal, label, tomorrow, future)
                    for date, time_str, summary in _parse_events_dated(raw, tomorrow, future):
                        src_upcoming.append((date, time_str, summary, label))
            elif fetch_events and 'VEVENT' not in components:
                print(f'  [{label}] skipping events — VEVENT not supported')

            if fetch_todos and 'VTODO' in components:
                for summary in _parse_todos(_todos_pending(cal, label)):
                    src_tasks.append((summary, label))
            elif fetch_todos and 'VTODO' not in components:
                print(f'  [{label}] skipping todos — VTODO not supported')

        if src_events:
            grouped = {}
            for time_str, summary, label in sorted(src_events):
                grouped.setdefault(label, []).append(f'[ ] {time_str}  {summary}')
            for label, lines in grouped.items():
                event_blocks.append(f'[{label}]\n' + '\n'.join(lines))

        if src_tasks:
            grouped = {}
            for summary, label in src_tasks:
                grouped.setdefault(label, []).append(f'[ ] {summary}')
            for label, lines in grouped.items():
                task_blocks.append(f'[{label}]\n' + '\n'.join(lines))

        if src_upcoming:
            grouped = {}
            for date, time_str, summary, label in sorted(src_upcoming):
                date_str = date.strftime('%a %b %d')
                grouped.setdefault(label, []).append(f'{date_str}  {time_str}  {summary}')
            for label, lines in grouped.items():
                upcoming_blocks.append(f'[{label}]\n' + '\n'.join(lines))

    output = ''

    if event_blocks:
        output += f'\n{DIVIDER}\nCALENDAR EVENTS\n{DIVIDER}\n'
        output += '\n\n'.join(event_blocks) + '\n'

    if task_blocks:
        output += f'\n{DIVIDER}\nTASKS\n{DIVIDER}\n'
        output += '\n\n'.join(task_blocks) + '\n'

    if upcoming_blocks:
        output += f'\n{DIVIDER}\nUPCOMING EVENTS\n{DIVIDER}\n'
        output += '\n\n'.join(upcoming_blocks) + '\n'

    return output if output else None
