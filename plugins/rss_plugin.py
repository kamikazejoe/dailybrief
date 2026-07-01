"""
RSS plugin — fetches headlines from RSS and Atom feeds.

Each feed can override the global max_items limit.

Requires: feedparser  (pip install feedparser)

Config:
  rss:
    max_items: 5          # global default; overridable per feed
    feeds:
      - name: Ars Technica
        url: https://feeds.arstechnica.com/arstechnica/index
      - name: Local News
        url: https://example.com/feed.rss
        max_items: 3      # override for this feed only
"""

try:
    import feedparser
except ImportError as e:
    raise ImportError(f'Install with: pip install feedparser — {e}')

DIVIDER = '=' * 60


def _fetch(name, url, max_items):
    try:
        parsed = feedparser.parse(url)
        if parsed.bozo and not parsed.entries:
            print(f'  [{name}] feed error: {parsed.bozo_exception}')
            return []
        entries = parsed.entries[:max_items]
        print(f'  [{name}] {len(entries)} item(s) fetched')
        return entries
    except Exception as e:
        print(f'  [{name}] fetch failed: {e}')
        return []


def run(config):
    cfg = config.get('rss', {})
    if not cfg:
        return None

    feeds = cfg.get('feeds', [])
    if not feeds:
        return None

    global_max = cfg.get('max_items', 5)
    blocks = []

    for feed in feeds:
        if not feed.get('enabled', True):
            continue
        name = feed.get('name', feed['url'])
        print(f'Fetching RSS: {name}')
        entries = _fetch(name, feed['url'], feed.get('max_items', global_max))
        if entries:
            lines = [f'  • {e.get("title", "Untitled")}' for e in entries]
            blocks.append(f'[{name}]\n' + '\n'.join(lines))

    if not blocks:
        return None

    return f'\n{DIVIDER}\nNEWS\n{DIVIDER}\n' + '\n\n'.join(blocks) + '\n'
