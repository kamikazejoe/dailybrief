"""
Birthdays plugin — shows upcoming birthdays within a configurable window.

Two source types are supported and can be mixed:

  carddav        — reads BDAY fields from vCards on a CardDAV server
                   (Nextcloud, iCloud Contacts, etc.)
                   Requires: requests, vobject

  caldav_calendar — reads birthday events from a named CalDAV calendar
                   (the "Birthdays" calendar synced by iCloud / Google, or
                   a "Contacts' Birthdays" calendar from Nextcloud)
                   Requires: caldav, icalendar

Config:
  birthdays:
    advance_days: 7       # warn this many days before the birthday
    sources:
      - name: Nextcloud Contacts
        type: carddav
        # Nextcloud address book URL format:
        # {base}/remote.php/dav/addressbooks/users/{username}/{book}/
        url: https://cloud.example.com/remote.php/dav/addressbooks/users/myuser/contacts/
        username: ${NEXTCLOUD_USER}
        password: ${NEXTCLOUD_PASS}

      - name: iCloud Birthdays Calendar
        type: caldav_calendar
        url: https://caldav.icloud.com
        username: ${ICLOUD_USER}
        password: ${ICLOUD_PASS}
        calendar: Birthdays   # display name of the calendar
"""

import datetime as dt
import xml.etree.ElementTree as ET

DIVIDER = '=' * 60

_CARDDAV_NS = {
    'D': 'DAV:',
    'C': 'urn:ietf:params:xml:ns:carddav',
}

_ADDRESSBOOK_QUERY = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<C:addressbook-query xmlns:D="DAV:" xmlns:C="urn:ietf:params:xml:ns:carddav">'
    '<D:prop><C:address-data/></D:prop>'
    '</C:addressbook-query>'
)


# ── date helpers ──────────────────────────────────────────────────────────────

def _parse_bday(val):
    """
    Parse a vCard BDAY value into a date.  Year-unknown entries (--MM-DD)
    are stored with year=1 as a sentinel so we can detect them later.
    Returns None if the value cannot be parsed.
    """
    if isinstance(val, dt.datetime):
        return val.date()
    if isinstance(val, dt.date):
        return val
    if not isinstance(val, str):
        return None
    s = val.strip()
    for fmt in ('%Y-%m-%d', '%Y%m%d'):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    # Year-less formats: --MM-DD or --MMDD
    # Prepend a real year so strptime doesn't emit a deprecation warning.
    if s.startswith('--'):
        month_day = s[2:]
        for prefixed, fmt in [('2000-' + month_day, '%Y-%m-%d'),
                               ('2000'  + month_day, '%Y%m%d')]:
            try:
                d = dt.datetime.strptime(prefixed, fmt)
                return dt.date(1, d.month, d.day)  # year=1 sentinel
            except ValueError:
                pass
    return None


def _days_until_birthday(bday, today):
    """Days until the next annual occurrence (0 = today, handles year wrap)."""
    for year in (today.year, today.year + 1):
        try:
            candidate = bday.replace(year=year)
        except ValueError:
            candidate = bday.replace(year=year, day=28)  # Feb 29 edge case
        if candidate >= today:
            return (candidate - today).days
    return 999


def _age_label(bday, today):
    """
    Return '(turns N)' when the birth year is known, empty string otherwise.
    Year=1 is our sentinel for year-unknown vCard entries.
    """
    if bday.year <= 1:
        return ''
    age = today.year - bday.year
    try:
        if bday.replace(year=today.year) > today:
            age -= 1   # birthday hasn't happened yet this year
    except ValueError:
        pass
    return f'(turns {age + 1})'


# ── CardDAV source ────────────────────────────────────────────────────────────

def _fetch_carddav(source):
    """
    Return list of (display_text, days_until) for contacts with upcoming
    birthdays, fetched from a CardDAV address book.
    """
    try:
        import requests
        import vobject
    except ImportError as e:
        print(f'  CardDAV birthdays require: pip install requests vobject — {e}')
        return []

    name     = source.get('name', source['url'])
    url      = source['url']
    username = source.get('username', '')
    password = source.get('password', '')
    today    = dt.date.today()
    advance  = source['_advance_days']

    try:
        resp = requests.request(
            'REPORT', url,
            auth=(username, password),
            headers={
                'Content-Type': 'application/xml; charset=utf-8',
                'Depth': '1',
            },
            data=_ADDRESSBOOK_QUERY.encode('utf-8'),
            timeout=30,
        )
        resp.raise_for_status()
    except Exception as e:
        print(f'  [{name}] CardDAV fetch failed: {e}')
        return []

    contacts_with_bday = 0
    results = []

    try:
        root = ET.fromstring(resp.content)
        for node in root.findall('.//C:address-data', _CARDDAV_NS):
            if not node.text:
                continue
            try:
                vcard = vobject.readOne(node.text)
                if not hasattr(vcard, 'bday'):
                    continue
                contacts_with_bday += 1
                bday = _parse_bday(vcard.bday.value)
                if bday is None:
                    continue
                fn   = str(vcard.fn.value) if hasattr(vcard, 'fn') else 'Unknown'
                days = _days_until_birthday(bday, today)
                if days > advance:
                    continue
                age   = _age_label(bday, today)
                label = f"{fn}'s birthday {age}".strip()
                results.append((label, days))
            except Exception:
                pass
    except Exception as e:
        print(f'  [{name}] CardDAV parse failed: {e}')
        return []

    print(f'  [{name}] {contacts_with_bday} contact(s) with BDAY; '
          f'{len(results)} upcoming within {advance} days')
    return results


# ── CalDAV birthday calendar source ──────────────────────────────────────────

def _fetch_caldav_calendar(source):
    """
    Return list of (display_text, days_until) by searching a named CalDAV
    calendar over the next advance_days.  Works with recurring RRULE events
    (the birthday calendars synced by iCloud and Nextcloud).
    """
    try:
        import caldav
        from icalendar import Calendar as iCal
    except ImportError as e:
        print(f'  CalDAV birthdays require: pip install caldav icalendar — {e}')
        return []

    name     = source.get('name', source['url'])
    url      = source['url']
    username = source.get('username', '')
    password = source.get('password', '')
    cal_name = source.get('calendar', 'Birthdays')
    today    = dt.date.today()
    advance  = source['_advance_days']

    client = caldav.DAVClient(url=url, username=username, password=password)

    calendar = None
    try:
        principal = client.principal()
        all_cals  = principal.calendars()
        matches   = [c for c in all_cals if c.name == cal_name]
        if not matches:
            print(f'  [{name}] calendar "{cal_name}" not found')
            print(f'  [{name}] available: {[c.name for c in all_cals]}')
            return []
        calendar = matches[0]
    except Exception as e:
        print(f'  [{name}] connection failed: {e}')
        return []

    start = dt.datetime.combine(today,                         dt.time.min, tzinfo=dt.timezone.utc)
    end   = dt.datetime.combine(today + dt.timedelta(days=advance), dt.time.max, tzinfo=dt.timezone.utc)

    results = []
    try:
        events = calendar.date_search(start=start, end=end, expand=True)
        for obj in events:
            try:
                cal = iCal.from_ical(obj.data)
                for comp in cal.walk():
                    if comp.name != 'VEVENT':
                        continue
                    summary  = str(comp.get('SUMMARY', ''))
                    dtstart  = comp.get('DTSTART')
                    if not dtstart:
                        continue
                    val      = dtstart.dt
                    evt_date = val.date() if isinstance(val, dt.datetime) else val
                    days     = (evt_date - today).days
                    if 0 <= days <= advance:
                        results.append((summary, days))
            except Exception:
                pass
    except Exception as e:
        print(f'  [{name}] search failed: {e}')

    print(f'  [{name}] {len(results)} upcoming birthday event(s) within {advance} days')
    return results


# ── main entry point ──────────────────────────────────────────────────────────

def run(config):
    cfg = config.get('birthdays', {})
    if not cfg:
        return None

    sources      = cfg.get('sources', [])
    advance_days = cfg.get('advance_days', 7)

    if not sources:
        return None

    upcoming = []  # (days, display_text)

    for source in sources:
        if not source.get('enabled', True):
            continue

        # Inject advance_days so helpers don't need to receive it separately
        source = dict(source, _advance_days=advance_days)

        src_type = source.get('type', '').lower()
        src_name = source.get('name', src_type)
        print(f'Fetching birthdays: {src_name} ({src_type})')

        if src_type == 'carddav':
            for label, days in _fetch_carddav(source):
                upcoming.append((days, label))

        elif src_type == 'caldav_calendar':
            for label, days in _fetch_caldav_calendar(source):
                upcoming.append((days, label))

        else:
            print(f'  Unknown birthday source type "{src_type}" '
                  f'— use carddav or caldav_calendar')

    if not upcoming:
        return None

    upcoming.sort()
    lines = []
    for days, label in upcoming:
        if days == 0:
            lines.append(f'*** TODAY: {label} ***')
        elif days == 1:
            lines.append(f'  Tomorrow: {label}')
        else:
            lines.append(f'  In {days:2d} days: {label}')

    return (
        f'\n{DIVIDER}\nUPCOMING BIRTHDAYS\n{DIVIDER}\n'
        + '\n'.join(lines)
        + '\n'
    )
