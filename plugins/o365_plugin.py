"""
O365 / Exchange plugin — fetches calendar events and tasks from Microsoft 365
(Exchange Online) via the Microsoft Graph API.

Auth uses MSAL device-code flow: on first run you will be shown a short URL
and a code to enter in a browser.  The token is cached in a local file and
refreshed automatically on subsequent runs.

Requires: msal, requests  (pip install msal requests)

Setup:
  1. portal.azure.com → Azure Active Directory → App registrations → New
  2. Choose "Public client / native" (no secret needed)
  3. Add delegated permissions: Calendars.Read  Tasks.ReadWrite  offline_access
  4. Copy the Application (client) ID and Directory (tenant) ID into config.yaml
"""

import datetime as dt
import os

try:
    import msal
    import requests
except ImportError as e:
    raise ImportError(f'Install with: pip install msal requests — {e}')

GRAPH    = 'https://graph.microsoft.com/v1.0'
SCOPES   = [
    'https://graph.microsoft.com/Calendars.Read',
    'https://graph.microsoft.com/Tasks.ReadWrite',
    'offline_access',
]


# ── auth ──────────────────────────────────────────────────────────────────────

def _get_token(source):
    client_id  = source['client_id']
    tenant_id  = source.get('tenant_id', 'common')
    cache_file = source.get('token_cache', f'.o365_cache_{source.get("name", "default")}.json')

    cache = msal.SerializableTokenCache()
    if os.path.exists(cache_file):
        with open(cache_file) as f:
            cache.deserialize(f.read())

    app = msal.PublicClientApplication(
        client_id,
        authority=f'https://login.microsoftonline.com/{tenant_id}',
        token_cache=cache,
    )

    result = None
    accounts = app.get_accounts()
    if accounts:
        result = app.acquire_token_silent(SCOPES, account=accounts[0])

    if not result:
        flow = app.initiate_device_flow(scopes=SCOPES)
        if 'message' not in flow:
            print(f'  O365 device flow error: {flow}')
            return None
        print(f'\n  {flow["message"]}\n')
        result = app.acquire_token_by_device_flow(flow)

    if cache.has_state_changed:
        with open(cache_file, 'w') as f:
            f.write(cache.serialize())

    if 'access_token' not in result:
        print(f'  [{source.get("name", "O365")}] auth failed: {result.get("error_description", result)}')
        return None

    return result['access_token']


# ── Graph API helpers ─────────────────────────────────────────────────────────

def _graph_get(name, label, token, url):
    """GET a Graph URL, following @odata.nextLink pagination."""
    headers = {'Authorization': f'Bearer {token}'}
    items = []
    while url:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code != 200:
            print(f'  [{name}] {label} failed — HTTP {resp.status_code}: {resp.text[:200]}')
            break
        data = resp.json()
        items.extend(data.get('value', []))
        url = data.get('@odata.nextLink')
    return items


def _get_events(name, token):
    today = dt.date.today()
    start = dt.datetime.combine(today, dt.time.min).isoformat() + 'Z'
    end   = dt.datetime.combine(today, dt.time.max).isoformat() + 'Z'
    url   = (
        f'{GRAPH}/me/calendarView'
        f'?startDateTime={start}&endDateTime={end}'
        f'&$select=subject,start,end,isAllDay'
        f'&$orderby=start/dateTime'
    )
    events = _graph_get(name, 'calendar events', token, url)
    print(f'  [{name}] events: {len(events)} found')
    return events


def _get_events_range(name, token, start_date, end_date):
    start = dt.datetime.combine(start_date, dt.time.min).isoformat() + 'Z'
    end   = dt.datetime.combine(end_date,   dt.time.max).isoformat() + 'Z'
    url   = (
        f'{GRAPH}/me/calendarView'
        f'?startDateTime={start}&endDateTime={end}'
        f'&$select=subject,start,end,isAllDay'
        f'&$orderby=start/dateTime'
    )
    events = _graph_get(name, 'upcoming calendar events', token, url)
    print(f'  [{name}] upcoming events: {len(events)} found')
    return events


def _get_tasks(name, token):
    """Return all incomplete To Do tasks that are due today or overdue."""
    today = dt.date.today()
    lists = _graph_get(name, 'task lists', token, f'{GRAPH}/me/todo/lists')
    tasks = []
    for lst in lists:
        lst_tasks = _graph_get(
            name,
            f'tasks in "{lst.get("displayName", lst["id"])}"',
            token,
            f'{GRAPH}/me/todo/lists/{lst["id"]}/tasks'
            f'?$filter=status ne \'completed\''
            f'&$select=title,dueDateTime,status',
        )
        for task in lst_tasks:
            due = task.get('dueDateTime')
            if due:
                try:
                    due_date = dt.datetime.fromisoformat(
                        due['dateTime'].replace('Z', '+00:00')
                    ).date()
                    if due_date > today:
                        continue
                except Exception as e:
                    print(f'  [{name}] could not parse due date for "{task.get("title")}": {e}')
            tasks.append(task.get('title', 'Untitled'))
    print(f'  [{name}] tasks: {len(tasks)} found')
    return tasks


# ── formatting ────────────────────────────────────────────────────────────────

def _fmt_event(event):
    if event.get('isAllDay'):
        time_str = 'All Day'
    else:
        start_block = event.get('start', {})
        raw = start_block.get('dateTime') or start_block.get('date', '')
        try:
            parsed = dt.datetime.fromisoformat(raw.replace('Z', '+00:00'))
            time_str = parsed.astimezone().strftime('%H:%M')
        except Exception:
            time_str = raw[:5] if raw else '??:??'
    return f'- [ ] {time_str}  {event.get("subject", "Untitled")}'


def _fmt_event_dated(event):
    """Return (date, time_str, summary) for an upcoming event."""
    subject = event.get('subject', 'Untitled')
    start_block = event.get('start', {})
    if event.get('isAllDay'):
        raw = start_block.get('date') or start_block.get('dateTime', '')
        try:
            date = dt.date.fromisoformat(raw[:10])
        except Exception:
            date = dt.date.today()
        return date, 'All Day', subject
    raw = start_block.get('dateTime') or start_block.get('date', '')
    try:
        parsed = dt.datetime.fromisoformat(raw.replace('Z', '+00:00'))
        local  = parsed.astimezone()
        return local.date(), local.strftime('%H:%M'), subject
    except Exception:
        return dt.date.today(), '??:??', subject


# ── main entry point ──────────────────────────────────────────────────────────

def run(config):
    sources = config.get('o365_sources', [])
    if not sources:
        return None

    today  = dt.date.today()
    blocks = []

    for source in sources:
        name      = source.get('name', 'O365')
        next_days = source.get('next_agenda_days')
        print(f'Connecting to O365: {name}')
        token = _get_token(source)
        if not token:
            continue

        event_lines    = []
        task_lines     = []
        upcoming_lines = []

        if source.get('fetch_events', True):
            for event in _get_events(name, token):
                event_lines.append(_fmt_event(event))
            if next_days:
                tomorrow = today + dt.timedelta(days=1)
                future   = today + dt.timedelta(days=int(next_days))
                for event in _get_events_range(name, token, tomorrow, future):
                    date, time_str, summary = _fmt_event_dated(event)
                    upcoming_lines.append(f'- {date.strftime("%a %b %d")}  {time_str}  {summary}')

        if source.get('fetch_todos', True):
            for title in _get_tasks(name, token):
                task_lines.append(f'- [ ] {title}')

        block = f'### {name} ###'
        if event_lines:
            block += '\n\nEvents:\n\n' + '\n'.join(event_lines)
        if task_lines:
            block += '\n\nTasks:\n\n' + '\n'.join(task_lines)
        if upcoming_lines:
            block += '\n\nUpcoming:\n\n' + '\n'.join(upcoming_lines)
        if not event_lines and not task_lines and not upcoming_lines:
            block += '\n\n(no events or tasks today)'
        blocks.append(block)

    if not blocks:
        return None

    return f'\nO365 / Exchange\n---------------\n\n' + '\n\n'.join(blocks) + '\n'
