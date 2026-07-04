#!/usr/bin/env python3

import argparse
import datetime
import importlib
import os
import re
import sys
import tempfile

import yaml

from plugins._abort import AbortBrief

PLUGINS_DIR = 'plugins'

_DEFAULT_PLUGIN_ORDER = [
    'header_plugin',
    'weather_plugin',
    'caldav_plugin',
    'ics_plugin',
    'o365_plugin',
    'daily_tasks_plugin',
    'extralines_plugin',
]

_SOURCE_LIST_KEYS = ('caldav_sources', 'ics_sources', 'o365_sources')

_PLACEHOLDER = re.compile(r'\$\{([^}]+)\}')


# ── secrets / placeholder resolution ─────────────────────────────────────────

def _load_secrets_file(config):
    """
    Load a flat key→value YAML file pointed to by 'secrets_file' in config.
    Returns an empty dict if the key is absent or the file doesn't exist.
    """
    path = config.get('secrets_file')
    if not path:
        return {}
    path = os.path.expanduser(path)
    if not os.path.exists(path):
        print(f'Warning: secrets_file "{path}" not found')
        return {}
    with open(path) as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        print(f'Warning: secrets_file "{path}" must be a YAML mapping')
        return {}
    return data


def _resolve(value, secrets):
    """
    Replace every ${VAR_NAME} in a string.
    Resolution order: environment variable → secrets file.
    Unresolved placeholders are left as-is and a warning is printed.
    """
    def replace(match):
        key = match.group(1)
        result = os.environ.get(key) or secrets.get(key)
        if result is None:
            print(f'Warning: placeholder ${{{key}}} has no value (set env var or add to secrets_file)')
            return match.group(0)
        return str(result)
    return _PLACEHOLDER.sub(replace, value)


def _apply_secrets(obj, secrets):
    """Recursively walk config and resolve placeholders in every string value."""
    if isinstance(obj, dict):
        return {k: _apply_secrets(v, secrets) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_apply_secrets(v, secrets) for v in obj]
    if isinstance(obj, str):
        return _resolve(obj, secrets)
    return obj


def load_config(path):
    with open(path) as f:
        raw = yaml.safe_load(f)
    secrets = _load_secrets_file(raw)
    return _apply_secrets(raw, secrets)


# ── source filtering ──────────────────────────────────────────────────────────

def filter_disabled_sources(config):
    """
    Return a copy of config with disabled source entries removed from all
    list-based source keys.  Plugins receive the filtered copy and never
    need to check 'enabled' themselves.
    """
    filtered = dict(config)
    for key in _SOURCE_LIST_KEYS:
        filtered[key] = [s for s in config.get(key) or [] if s.get('enabled', True)]
    return filtered


# ── plugin management ─────────────────────────────────────────────────────────

def resolve_plugin_list(config):
    """
    Return an ordered list of (plugin_name, enabled) pairs.
    Falls back to _DEFAULT_PLUGIN_ORDER when 'plugins:' is absent from config.
    """
    raw = config.get('plugins', _DEFAULT_PLUGIN_ORDER)
    result = []
    for entry in raw:
        if isinstance(entry, str):
            result.append((entry, True))
        elif isinstance(entry, dict):
            result.append((entry['name'], entry.get('enabled', True)))
    return result


def load_plugin(name):
    project_root = os.path.dirname(os.path.abspath(__file__))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    try:
        return importlib.import_module(f'{PLUGINS_DIR}.{name}')
    except ImportError as e:
        print(f'[{name}] skipped — missing dependency: {e}')
        return None
    except Exception as e:
        print(f'[{name}] failed to load: {e}')
        return None


def run_plugins(config):
    """
    Returns the list of rendered sections, or None if a plugin raised AbortBrief
    (e.g. a location gate) — callers should treat None as "skip this run".
    """
    config = filter_disabled_sources(config)
    sections = []
    for name, enabled in resolve_plugin_list(config):
        if not enabled:
            print(f'[{name}] disabled — skipping')
            continue
        plugin = load_plugin(name)
        if plugin is None:
            continue
        try:
            result = plugin.run(config)
            if result:
                sections.append(result)
        except AbortBrief as e:
            print(f'[{name}] aborted brief generation: {e}')
            return None
        except Exception as e:
            print(f'[{name}] error during run: {e}')
    return sections


def run_delivery(config, path):
    """
    After the brief is written to disk, gives each plugin a chance to act on
    the final document (e.g. print it, email it) via an optional
    deliver(path, config) function. Plugins without one are skipped silently.
    """
    config = filter_disabled_sources(config)
    for name, enabled in resolve_plugin_list(config):
        if not enabled:
            continue
        plugin = load_plugin(name)
        if plugin is None or not hasattr(plugin, 'deliver'):
            continue
        try:
            plugin.deliver(path, config)
        except Exception as e:
            print(f'[{name}] error during delivery: {e}')


# ── output ────────────────────────────────────────────────────────────────────

def resolve_output_path(config, override=None):
    if override:
        return os.path.expanduser(override)
    output_dir = config.get('output_dir')
    if output_dir:
        output_dir = os.path.expanduser(output_dir)
        os.makedirs(output_dir, exist_ok=True)
    else:
        output_dir = tempfile.mkdtemp()
    filename = f"brief_{datetime.date.today().isoformat()}.md"
    return os.path.join(output_dir, filename)


def main():
    args = parse_args()
    config = load_config(args.config)
    sections = run_plugins(config)
    if sections is None:
        print('\nBrief generation skipped.')
        return
    path = resolve_output_path(config, args.output)
    with open(path, 'w') as f:
        f.write('\n'.join(sections))
    print(f'\nBrief saved to: {path}')
    run_delivery(config, path)


def parse_args():
    parser = argparse.ArgumentParser(description='Generate a daily briefing document')
    parser.add_argument('--config', '-c', default='config.yaml', help='Config file (default: config.yaml)')
    parser.add_argument('--output', '-o', help='Output file path (overrides output_dir in config)')
    return parser.parse_args()


if __name__ == '__main__':
    main()
