"""
Habit tracker plugin — prints a checkbox list of daily habits.

Habits are never pushed to a calendar; they appear in the brief as a manual
checklist.  For tasks that should be pushed to CalDAV, use daily_tasks_plugin.

Config:
  habit_tracker:
    habits:
      - Drink 8 glasses of water
      - 30 minutes exercise
      - Read 20 pages
    # file: ~/habits.txt   # optional: one habit per line; merged with habits above
"""

import os

DIVIDER = '=' * 60


def run(config):
    cfg = config.get('habit_tracker', {})
    if not cfg:
        return None

    habits = list(cfg.get('habits') or [])

    file_path = cfg.get('file')
    if file_path:
        path = os.path.expanduser(file_path)
        try:
            with open(path) as fh:
                habits += [line.strip() for line in fh if line.strip()]
        except FileNotFoundError:
            print(f'  [habit_tracker] file not found: {path}')
        except Exception as e:
            print(f'  [habit_tracker] file read failed: {e}')

    if not habits:
        print('  [habit_tracker] no habits configured')
        return None

    lines = [f'[ ] {h}' for h in habits]

    return (
        f'\n{DIVIDER}\nHABIT TRACKER\n{DIVIDER}\n'
        + '\n'.join(lines)
        + '\n'
    )
