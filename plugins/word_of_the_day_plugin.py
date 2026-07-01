"""
Word of the day plugin — fetches the Word of the Day from Wordsmith (A.Word.A.Day).

No API key required.  Uses the AWAD RSS feed.
Requires: feedparser

Config:
  word_of_the_day:              # empty block enables with defaults
    show_definition: true       # set false to show only the word
    max_chars: 500              # truncate definition to this many characters
"""

import html
import re

import feedparser

DIVIDER  = '=' * 60
RSS_URL  = 'https://wordsmith.org/awad/rss1.xml'


def _strip_html(text):
    text = re.sub(r'<[^>]+>', ' ', text)
    text = html.unescape(text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def run(config):
    cfg = config.get('word_of_the_day')
    # Allow enabled with empty block (cfg == {}) or None means not configured
    if cfg is None:
        return None
    if not isinstance(cfg, dict):
        cfg = {}

    try:
        feed = feedparser.parse(RSS_URL)
        if not feed.entries:
            raise ValueError('empty feed')
        entry = feed.entries[0]
    except Exception as e:
        print(f'  [word_of_the_day] fetch failed: {e}')
        return None

    word    = entry.get('title', '').strip()
    summary = _strip_html(entry.get('summary', ''))

    if not word:
        return None

    lines = [word]

    if cfg.get('show_definition', True) and summary:
        max_chars = int(cfg.get('max_chars', 500))
        if len(summary) > max_chars:
            summary = summary[:max_chars].rsplit(' ', 1)[0] + '…'
        lines.append(summary)

    return (
        f'\n{DIVIDER}\nWORD OF THE DAY\n{DIVIDER}\n'
        + '\n'.join(lines)
        + '\n'
    )
