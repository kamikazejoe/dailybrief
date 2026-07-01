"""
Include files plugin — appends the content of any plaintext files you specify.

Useful for prepending a standing agenda, notes, or any other static text into
the brief without having to maintain it inside config.yaml.

Config:
  include_files:
    files:
      - path: ~/notes/today.txt
        heading: Today's Notes    # optional section label
      - path: ~/projects/todo.txt
        heading: Project TODOs
      - path: /etc/motd            # no heading — content appended as-is
"""

import os


def run(config):
    cfg = config.get('include_files', {})
    if not cfg:
        return None

    files = cfg.get('files', [])
    if not files:
        return None

    blocks = []

    for entry in files:
        if not entry.get('enabled', True):
            continue
        path = os.path.expanduser(entry.get('path', ''))
        if not path:
            print('  [include_files] entry missing "path" — skipping')
            continue

        heading = entry.get('heading')
        label   = heading or path

        try:
            with open(path) as fh:
                content = fh.read().rstrip()
        except FileNotFoundError:
            print(f'  [{label}] file not found — skipping')
            continue
        except Exception as e:
            print(f'  [{label}] read failed: {e}')
            continue

        if not content:
            print(f'  [{label}] empty — skipping')
            continue

        if heading:
            blocks.append(f'### {heading} ###\n\n```\n{content}\n```')
        else:
            blocks.append(f'```\n{content}\n```')

    if not blocks:
        return None

    return (
        f'\nIncluded Files\n--------------\n\n'
        + '\n\n'.join(blocks)
        + '\n'
    )
