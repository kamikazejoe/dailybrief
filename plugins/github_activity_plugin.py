"""
GitHub activity plugin — shows open PRs, review requests, and assigned issues.

Requires the GitHub CLI (gh) to be installed and authenticated:
  gh auth login

Config:
  github_activity:
    show_my_prs:          true
    show_review_requests: true
    show_assigned_issues: false
    max_items: 5
"""

import json
import subprocess


def _gh_api(endpoint):
    try:
        result = subprocess.run(
            ['gh', 'api', endpoint],
            capture_output=True, text=True, timeout=15,
        )
        if result.returncode != 0:
            return None, result.stderr.strip()
        return json.loads(result.stdout), None
    except FileNotFoundError:
        return None, 'gh CLI not found — install from cli.github.com'
    except subprocess.TimeoutExpired:
        return None, 'gh API call timed out'
    except Exception as e:
        return None, str(e)


def _repo_name(url):
    """Extract owner/repo from a GitHub API repository_url."""
    parts = (url or '').rstrip('/').split('/')
    if len(parts) >= 2:
        return '/'.join(parts[-2:])
    return parts[-1] if parts else '?'


def _fmt_item(item):
    repo   = _repo_name(item.get('repository_url', ''))
    number = item.get('number', '?')
    title  = item.get('title', '').strip()
    return f'- #{number} {title}  [{repo}]'


def _search(query, max_items, label):
    data, err = _gh_api(f'search/issues?q={query}&per_page={max_items}')
    if err:
        print(f'  [github_activity] {label}: {err}')
        return []
    return (data or {}).get('items', [])


def run(config):
    cfg = config.get('github_activity')
    if cfg is None:
        return None
    if not isinstance(cfg, dict):
        cfg = {}

    max_items = int(cfg.get('max_items', 5))
    sections  = []

    if cfg.get('show_my_prs', True):
        items = _search('author:@me+type:pr+state:open', max_items, 'my PRs')
        if items:
            lines = [_fmt_item(i) for i in items]
            sections.append('### My Open PRs ###\n\n' + '\n'.join(lines))

    if cfg.get('show_review_requests', True):
        items = _search('review-requested:@me+type:pr+state:open', max_items, 'review requests')
        if items:
            lines = [_fmt_item(i) for i in items]
            sections.append('### Review Requested ###\n\n' + '\n'.join(lines))

    if cfg.get('show_assigned_issues', False):
        items = _search('assignee:@me+type:issue+state:open', max_items, 'assigned issues')
        if items:
            lines = [_fmt_item(i) for i in items]
            sections.append('### Assigned Issues ###\n\n' + '\n'.join(lines))

    if not sections:
        return None

    return (
        f'\nGitHub Activity\n---------------\n\n'
        + '\n\n'.join(sections)
        + '\n'
    )
