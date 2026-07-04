# dailybrief

A plugin-based daily briefing generator. It pulls together your calendars,
tasks, weather, and a couple dozen other small sources into a single
Markdown document — and can optionally print or email it to you every
morning.

Every section is a plugin: a small Python module with a `run(config)`
function that returns a Markdown snippet (or `None` to skip itself). Enable
only what you use; nothing talks to a network you haven't configured.

## Features

| Plugin | What it does |
|---|---|
| `header_plugin` | Date/greeting header |
| `weather_plugin` | Current conditions and forecast (wttr.in) |
| `astronomy_plugin` | Sunrise, sunset, day length, moon phase |
| `moon_plugin` | ASCII moon art (alternative to astronomy's phase) |
| `air_quality_plugin` | AQI and dominant pollutant (OpenWeatherMap) |
| `pollen_plugin` | Today's peak pollen levels (Open-Meteo) |
| `caldav_plugin` | Events/tasks from any CalDAV server (Nextcloud, iCloud, ...) |
| `ics_plugin` | Events from public/private ICS calendar URLs |
| `o365_plugin` | Events/tasks from Microsoft 365 / Exchange |
| `home_assistant_plugin` | Selected entity states; can gate the whole brief on location |
| `birthdays_plugin` | Upcoming birthdays within a configurable window |
| `countdown_plugin` | Days remaining until named future dates |
| `daily_tasks_plugin` | A fixed list of recurring tasks |
| `habit_tracker_plugin` | Checkbox list of daily habits |
| `bedtime_plugin` | Suggested bedtime, worked back from your first event |
| `include_files_plugin` | Appends the content of local plaintext files |
| `rss_plugin` | Headlines from RSS/Atom feeds |
| `on_this_day_plugin` | Historical events for today's date (Wikipedia) |
| `word_of_the_day_plugin` | Word of the Day (Wordsmith) |
| `quote_of_the_day_plugin` | A quote from a local text file |
| `random_fact_plugin` | A random fact |
| `public_transit_plugin` | Upcoming departures for configured stops (TransitLand) |
| `traffic_plugin` | Commute travel times and nearby incidents (TomTom) |
| `crypto_prices_plugin` | Price and 24h change, with sparkline (CoinGecko) |
| `stock_ticker_plugin` | Price and daily change, with sparkline |
| `sports_scores_plugin` | Recent results for configured teams |
| `github_activity_plugin` | Open PRs, review requests, assigned issues (`gh` CLI) |
| `extralines_plugin` | Trailing blank lines (handy for printed pages) |
| `print_plugin` | Sends the finished brief to a printer (delivery-only) |
| `email_plugin` | Emails the finished brief via SMTP (delivery-only) |

Most plugins run standalone; `print_plugin` and `email_plugin` don't add a
section — they run after the file is written and act on the finished
document instead.

## Requirements

- Python 3.10+
- Dependencies in `requirements.txt`
- Optional, per plugin you enable:
  - `gh` CLI, authenticated (`github_activity_plugin`)
  - CUPS / `lp` (`print_plugin`, method `cups` — built into Linux and macOS)
  - Network access to your CalDAV/O365/SMTP/printer endpoints

## Installation

```bash
git clone https://github.com/kamikazejoe/dailybrief.git
cd dailybrief
./scripts/install.sh
```

This creates a venv in the repo directory, writes
`~/.config/dailybrief/config.yaml` and `~/.config/dailybrief/secrets.yaml`
(from the `-sample`/`.sample` templates, without overwriting existing
files), and installs a `dailybrief` launcher to `~/.local/bin`.

Prefer to do it by hand?

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

mkdir -p ~/.config/dailybrief
cp config-sample.yaml ~/.config/dailybrief/config.yaml
cp secrets.yaml.sample ~/.config/dailybrief/secrets.yaml
chmod 600 ~/.config/dailybrief/secrets.yaml
```

Arch Linux users can build a package instead — see [Arch Linux](#arch-linux)
below.

## Configuration

Edit `~/.config/dailybrief/config.yaml`:

- `plugins:` controls which plugins run and in what order. Set
  `enabled: false` to disable one without deleting its config block.
- `secrets_file:` points at a YAML file of secret values (defaults to
  `~/.config/dailybrief/secrets.yaml`). Any `${VAR_NAME}` placeholder
  elsewhere in `config.yaml` resolves first from an environment variable of
  that name, then from this file — so the same config works locally and
  under systemd without editing it.
- Each plugin's own section (`weather:`, `caldav_sources:`, `traffic:`, ...)
  configures that plugin. See the comments in `config-sample.yaml` for every
  option and where to get API keys.

## Usage

```bash
dailybrief                                    # installed launcher; uses ~/.config/dailybrief/config.yaml
python3 dailybrief.py -c /path/to/config.yaml  # running straight from the repo instead
python3 dailybrief.py -o ~/brief.md            # override the output path
```

The brief is written to `output_dir` from config (default: a temp
directory) as `brief_YYYY-MM-DD.md`.

## Running daily

A systemd user timer is provided in `systemd/`:

```bash
mkdir -p ~/.config/systemd/user
cp systemd/dailybrief.service systemd/dailybrief.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now dailybrief.timer
```

Edit the `OnCalendar` schedule in `~/.config/systemd/user/dailybrief.timer`
to your preferred time (default: 06:30 daily). Check status with:

```bash
systemctl --user status dailybrief.timer
journalctl --user -u dailybrief.service
```

## Arch Linux

A `PKGBUILD` is included:

```bash
git clone https://github.com/kamikazejoe/dailybrief.git
cd dailybrief
makepkg -si
```

This installs `dailybrief` and its Python dependencies system-wide, plus
the systemd user unit files (disabled by default — enable with
`systemctl --user enable --now dailybrief.timer`).

## Writing a plugin

A plugin is a module in `plugins/` with:

```python
def run(config):
    cfg = config.get('my_plugin', {})
    if not cfg:
        return None
    ...
    return '\nMy Section\n----------\n\n...\n'
```

Return `None` to omit the section entirely (missing config, fetch failure,
nothing to show). Optionally add:

```python
def deliver(path, config):
    ...  # act on the finished brief file — see print_plugin.py, email_plugin.py
```

`deliver` runs once the brief has been written to disk and is for plugins
that act on the whole document rather than contribute a section.

Register the module's filename (without `.py`) under `plugins:` in
`config.yaml`.

## License

MIT — see [LICENSE](LICENSE).
