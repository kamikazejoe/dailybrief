"""
Daily tasks plugin — displays a fixed list of recurring tasks from config and
optionally creates VTODO entries on a CalDAV calendar so they appear in your
task app (Nextcloud Tasks, etc.).

Tasks are only pushed if they don't already exist for today (duplicate-safe).

Config keys used:
  daily_tasks:
    push_to:              # omit entirely to skip pushing
      url: https://...
      username: ...
      password: ...
      calendar: tasks     # calendar display name (null = first found)
    tasks:
      - Task One
      - Task Two
"""

import datetime as dt
import uuid

DIVIDER = '=' * 60


def _supported_components(calendar):
    try:
        return set(calendar.get_supported_components())
    except Exception:
        return {'VEVENT', 'VTODO'}


def _push_to_caldav(tasks, source_cfg, cal_name_filter):
    try:
        import caldav
        from icalendar import Calendar as iCal
    except ImportError as e:
        print(f'  Skipping task push — missing dependency: {e}')
        return

    client = caldav.DAVClient(
        url=source_cfg['url'],
        username=source_cfg.get('username', ''),
        password=source_cfg.get('password', ''),
    )

    # Discover calendars
    all_cals = []
    try:
        principal = client.principal()
        all_cals  = principal.calendars()
        print(f'  Found {len(all_cals)} calendar(s): {[c.name for c in all_cals]}')
    except Exception as e:
        print(f'  Could not discover calendars: {e}')
        try:
            all_cals = [client.calendar(url=source_cfg['url'])]
            print(f'  Fell back to direct URL')
        except Exception as e2:
            print(f'  [{source_cfg.get("name", source_cfg["url"])}] direct access also failed: {e2}')
            return

    # Pick the target calendar
    if cal_name_filter:
        matches = [c for c in all_cals if c.name == cal_name_filter]
        if not matches:
            print(f'  Calendar "{cal_name_filter}" not found; using first available')
        target = matches[0] if matches else (all_cals[0] if all_cals else None)
    else:
        target = all_cals[0] if all_cals else None

    if not target:
        print('  No writable calendar found — skipping task push')
        return

    cal_label = cal_name_filter or getattr(target, 'name', None) or 'calendar'

    # Verify the target calendar actually supports VTODO
    components = _supported_components(target)
    if 'VTODO' not in components:
        print(f'  [{cal_label}] does not support VTODO — skipping task push')
        return

    # Build set of task summaries already present today to avoid duplicates
    today = dt.date.today()
    existing = set()
    try:
        for obj in target.todos():
            try:
                cal = iCal.from_ical(obj.data)
                for comp in cal.walk():
                    if comp.name != 'VTODO':
                        continue
                    dtstart = comp.get('DTSTART')
                    if dtstart:
                        val = dtstart.dt
                        if isinstance(val, dt.datetime):
                            val = val.date()
                        if val != today:
                            continue
                    existing.add(str(comp.get('SUMMARY', '')))
            except Exception:
                pass
    except Exception as e:
        print(f'  [{cal_label}] could not check existing todos: {e}')

    today_str = today.strftime('%Y%m%d')
    now_str   = dt.datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
    added     = 0

    for summary in tasks:
        if summary in existing:
            continue
        vtodo = (
            'BEGIN:VCALENDAR\r\n'
            'VERSION:2.0\r\n'
            'PRODID:-//dailybrief//dailybrief//EN\r\n'
            'BEGIN:VTODO\r\n'
            f'UID:{uuid.uuid4()}@dailybrief\r\n'
            f'DTSTAMP:{now_str}\r\n'
            f'DTSTART;VALUE=DATE:{today_str}\r\n'
            f'DUE;VALUE=DATE:{today_str}\r\n'
            f'SUMMARY:{summary}\r\n'
            'STATUS:NEEDS-ACTION\r\n'
            'END:VTODO\r\n'
            'END:VCALENDAR\r\n'
        )
        try:
            target.add_todo(vtodo)
            added += 1
        except Exception as e:
            print(f'  [{cal_label}] could not add task "{summary}": {e}')

    if added:
        print(f'  [{cal_label}] pushed {added} new task(s)')
    else:
        print(f'  [{cal_label}] all daily tasks already present — nothing pushed')


def run(config):
    tasks_cfg = config.get('daily_tasks')
    if not tasks_cfg:
        return None

    tasks = tasks_cfg.get('tasks', [])
    if not tasks:
        return None

    push_cfg = tasks_cfg.get('push_to')
    if push_cfg:
        cal_name = push_cfg.get('calendar')
        print(f'Pushing daily tasks to {push_cfg["url"]} / {cal_name or "(first calendar)"}')
        _push_to_caldav(tasks, push_cfg, cal_name)

    lines = [f'[ ] {task}' for task in tasks]
    return (
        f'\n{DIVIDER}\nDAILY TASKS\n{DIVIDER}\n'
        + '\n'.join(lines)
        + '\n'
    )
