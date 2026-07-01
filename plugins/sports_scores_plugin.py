"""
Sports scores plugin — recent results for configured teams.

Uses TheSportsDB free API (no key required).
Find team IDs by browsing thesportsdb.com or searching:
  https://www.thesportsdb.com/api/v1/json/3/searchteams.php?t=Blues

Config:
  sports_scores:
    max_per_team: 1    # recent events shown per team
    teams:
      - name: Blues
        id: 134865
      - name: Cardinals
        id: 134952
"""

import requests

DIVIDER  = '=' * 60
BASE_URL = 'https://www.thesportsdb.com/api/v1/json/3'


def _last_events(team_id, count):
    try:
        resp = requests.get(
            f'{BASE_URL}/eventslast.php',
            params={'id': team_id},
            timeout=10,
        )
        resp.raise_for_status()
        events = resp.json().get('results') or []
        # API returns oldest-first; take the most recent N
        return events[-count:]
    except Exception as e:
        print(f'  [sports_scores] fetch failed for team {team_id}: {e}')
        return []


def _fmt_event(event):
    home  = event.get('strHomeTeam', '?')
    away  = event.get('strAwayTeam', '?')
    hs    = event.get('intHomeScore')
    as_   = event.get('intAwayScore')
    date  = event.get('dateEvent', '')
    league = event.get('strLeague', '')

    if hs is not None and as_ is not None:
        score = f'{hs}–{as_}'
        return f'  {date}  {home} {score} {away}'
    return f'  {date}  {home} vs {away} (scheduled)'


def run(config):
    cfg = config.get('sports_scores', {})
    if not cfg:
        return None

    teams = cfg.get('teams', [])
    if not teams:
        print('  [sports_scores] no teams configured')
        return None

    max_per_team = int(cfg.get('max_per_team', 1))
    lines        = []

    for team in teams:
        team_name = team.get('name', '?')
        team_id   = team.get('id')
        if not team_id:
            print(f'  [sports_scores] team "{team_name}" missing id — skipping')
            continue

        events = _last_events(team_id, max_per_team)
        if not events:
            continue

        lines.append(f'[{team_name}]')
        for ev in events:
            lines.append(_fmt_event(ev))

    if not lines:
        return None

    return (
        f'\n{DIVIDER}\nSPORTS SCORES\n{DIVIDER}\n'
        + '\n'.join(lines)
        + '\n'
    )
