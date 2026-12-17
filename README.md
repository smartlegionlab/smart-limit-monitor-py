# Smart Limit Monitor

[![Website](https://img.shields.io/badge/website-smartlegionlab.github.io-blue)](https://smartlegionlab.github.io/projects/smart-limit-monitor-py.html)
[![Release](https://img.shields.io/github/v/release/smartlegionlab/smart-limit-monitor-py)](https://github.com/smartlegionlab/smart-limit-monitor-py/releases)
[![Stars](https://img.shields.io/github/stars/smartlegionlab/smart-limit-monitor-py?style=flat)](https://github.com/smartlegionlab/smart-limit-monitor-py/stargazers)
[![Forks](https://img.shields.io/github/forks/smartlegionlab/smart-limit-monitor-py?style=flat)](https://github.com/smartlegionlab/smart-limit-monitor-py/forks)
[![License](https://img.shields.io/github/license/smartlegionlab/smart-limit-monitor-py)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://python.org)
[![PyQt5](https://img.shields.io/badge/PyQt5-5.15-green)](https://pypi.org/project/PyQt5/)
[![Platform](https://img.shields.io/badge/platform-linux-lightgrey)](https://kernel.org)
[![Tests](https://img.shields.io/badge/tests-pytest-informational)](tests)

System tray application for Linux. Reads the API key state from
`https://routerai.ru/api/v1/key` and shows the limit, the spent amount and the
remaining balance.

The application name does not use the upstream brand. The service is named only
where it is technical information: the API endpoint and the description. The
project is unaffiliated with the service and its terms apply to the use of the
API.

![Main](https://github.com/smartlegionlab/smart-limit-monitor-py/blob/master/data/images/smart-limit-monitor-py.png)

![History](https://github.com/smartlegionlab/smart-limit-monitor-py/blob/master/data/images/smart-limit-monitor-history-py.png)


## Requirements

- Linux with a system tray
- Python 3.10 or newer
- PyQt5 5.15
- `requests`
- `libxcb-cursor0` on Qt 5.15 or newer X11 sessions

## Install

One command:

```bash
curl -fsSL https://raw.githubusercontent.com/smartlegionlab/smart-limit-monitor-py/master/install.sh | bash
```

The installer clones the repository into a temporary directory, copies the
application to `~/.local/share/smart-limit-monitor`, creates a virtual
environment, installs the dependencies, adds the launcher
`~/.local/bin/smart-limit-monitor`, registers the application menu entry and
removes the temporary clone. Your data is not touched.

After installation:

```bash
smart-limit-monitor
```

To create the desktop shortcut during installation:

```bash
export SMART_LIMIT_MONITOR_CREATE_DESKTOP_SHORTCUT=1
curl -fsSL https://raw.githubusercontent.com/smartlegionlab/smart-limit-monitor-py/master/install.sh | bash
```

### Removal

```bash
curl -fsSL https://raw.githubusercontent.com/smartlegionlab/smart-limit-monitor-py/master/uninstall.sh | bash
```

The uninstaller stops running instances and removes the application
directory, the launcher, the menu entry, the desktop shortcut and the
autostart entry. Add `--purge` to remove the API key, the settings and the
history as well.

### From source

```bash
git clone https://github.com/smartlegionlab/smart-limit-monitor-py.git
cd smart-limit-monitor-py
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m smart_limit_monitor
```

`./install.sh` works from a local checkout as well: the script detects its own
directory and installs from it instead of cloning. The package directory is
copied as is, so new modules need no installer changes.

## Configuration

The API key is entered in Settings on the first start. It is stored in
`~/.config/smart-limit-monitor/key` with mode 600.

| File                                                      | Content                                                                      |
|-----------------------------------------------------------|------------------------------------------------------------------------------|
| `~/.config/smart-limit-monitor/key`                       | API key, mode 600                                                            |
| `~/.config/smart-limit-monitor/settings.json`             | poll interval, history mode, notifications, autostart, theme                 |
| `~/.cache/smart-limit-monitor/profiles/<id>/history.json` | balance history of one key, `<id>` is a SHA-256 prefix of the key            |
| `~/.cache/smart-limit-monitor/state.json`                 | pause state, last known values, key fingerprint, window size                 |

The key itself is never written to history, state or logs: the history path uses
a truncated SHA-256 digest, the Key tab shows a mask, and the only place the raw
key is used is the `Authorization` header of the API request.

Writes are atomic: data goes to a temporary file, is flushed and renamed over
the target. `SMART_LIMIT_MONITOR_CONFIG_DIR` and `SMART_LIMIT_MONITOR_CACHE_DIR`
override the directories, they are used by the tests.

## API

| Item     | Value                                                        |
|----------|--------------------------------------------------------------|
| Endpoint | `GET https://routerai.ru/api/v1/key`                         |
| Header   | `Authorization: Bearer <key>`                                |
| Timeout  | 5 seconds                                                    |
| Spent    | value of the current `limit_reset` period, see below         |

Response fields according to the upstream schema:

| Field                      | Use                                                          |
|----------------------------|--------------------------------------------------------------|
| `usage`                    | total spent over the whole key lifetime                      |
| `usage_daily`              | spent in the current day                                     |
| `usage_monthly`            | spent in the current month                                   |
| `limit`                    | spending limit of the current period                         |
| `limit_remaining`          | remaining limit, shown as the balance                        |
| `limit_reset`              | limit reset period: `daily`, `weekly`, `monthly`, `yearly`   |
| `name`                     | key name                                                     |
| `hash`                     | key hash identifier                                          |
| `disabled`                 | key state                                                    |
| `created_at`, `updated_at` | creation and last modification time                          |

The spent value follows `limit_reset`, so a daily key reports the spending of
today and starts from zero after the reset:

| `limit_reset`          | Spent source                                        |
|------------------------|-----------------------------------------------------|
| `daily`                | `usage_daily`, then `limit - limit_remaining`       |
| `weekly`               | `limit - limit_remaining`, then `usage_daily`       |
| `monthly`              | `usage_monthly`, then `limit - limit_remaining`     |
| `yearly`, `annual`     | `usage`, then `limit - limit_remaining`             |
| missing or unknown     | `limit - limit_remaining`, then `usage_daily`       |

The balance is `limit_remaining`. A key without `limit` is treated as
unlimited. The Key tab shows every field above, the history and the tooltip use
`limit_remaining`.

A positive difference in the history appears when the balance grows: the limit
reset, the key limit was raised or a payment was returned. Normal requests only
decrease `limit_remaining`.

## Errors and backoff

| Error  | Condition                                                      | Next request |
|--------|----------------------------------------------------------------|--------------|
| no_key | no key stored                                                  | 300 s        |
| auth   | 401 or 403, the message carries the status and the server text | 300 s        |
| rate   | 429                                                            | 300 s        |
| net    | timeout or 5xx                                                 | 120 s        |
| api    | invalid JSON or unexpected payload                             | 120 s        |

On error the last known values stay on screen, in the tray tooltip and in the
status bar message. No history record is written for a failed request.

The values stored in `state.json` are restored on start only while they belong
to the current reset period: a snapshot taken on a previous day is dropped for a
daily key, one taken in a previous month for a monthly key, and a snapshot
without a reset period is dropped after 24 hours.

## Interface

### Tray

- Icon in the system tray. The badge carries `ON` (monitoring), `OFF` (paused), `X` (error) or `?` (no data).
- The tooltip is plain text, no HTML: tray hosts such as xfce4-panel do not render markup.
- The first line carries the application name and the state: `Smart Limit Monitor | LIVE`,
  `Smart Limit Monitor | PAUSED`, `Smart Limit Monitor | ERROR` or `Smart Limit Monitor | N/A`.
  The state follows the window, not the last request: pausing switches it to PAUSED, a failed
  request switches it to ERROR until the next snapshot.
- The tooltip body is multiline:

```
Smart Limit Monitor | LIVE
Key: prod | Active
Limit: 100₽ | Spent: 4.02₽ | Left: 95.98₽
Usage: 4.0% of the limit used
Reset: Monthly
Updated: 10.10.2026 21:47:12
Next poll in 47 s
```

  The key name and status come right under the application name. `Limit` and `Spent` are
  `limit` and the spent value of the current reset period, `Left` is `limit_remaining`.
  The key lifetime total is not shown in the tooltip: it is in the Overview and Key tabs.
  Missing fields are omitted, the last line shows the countdown to the next
  request or `Paused`, and a failed request appends `Error: <message>` while the last known
  values stay visible.
- Starting a second instance shows a tray notification instead of a hidden warning; the running
  instance keeps working.
- Left click opens the main window.
- Right click opens the menu, header first:

| Row     | Content                                                                                                             |
|---------|---------------------------------------------------------------------------------------------------------------------|
| Title   | application name, bold                                                                                              |
| Status  | `Monitoring`, `Paused`, `Connection error` or `Waiting for data`, bold, with a colored dot: green, amber, red, grey |
| Balance | `Limit: 100₽ \| Spent: 4.02₽ \| Left: 95.98₽`, `Limit: unlimited \| Spent: 12₽` for an unlimited key, grey dot      |
| Polling | `Polling: next in 47 s` or `Polling: paused`                                                                        |

  Then `Show`, `Settings`, `Pause` or `Resume monitoring`, `Exit`. Menu text is disabled so it
  cannot be selected; the dot is drawn as a menu icon because Qt menu items cannot carry a text color.

### Main window

The window opens at 1040x720 and can be reduced to 640x480. The version is shown
in About only.

| Section    | Content                                                                                                                                                                                             |
|------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Overview   | limit, spent in the current reset period, remaining, usage percent with a progress bar, low balance and over limit notices, footer panel with the reset period, the update time and the total usage |
| History    | time, previous balance, new balance, difference, Clear history, footer panel with the covered window, the number of records and balance changes, the spent amount inside the window and the average per minute and per hour |
| Statistics | covered window, spent inside the window, average per minute, average per hour, footer panel with the window range and the server spent value                                    |
| Key        | key mask, name, status, short hash (`ab12...1234`), creation and update time, reset period, free tier, limit, spent in the current period, remaining, spent in total, last request, storage note    |

The header of the window is a panel: the application name and the key name with its status stay on
the left, the `LIVE` or `PAUSED` badge, the state dot and the connection state stay on the right.
Below the header the balance bar is a panel with three equal blocks, `BALANCE`, `SPENT` and `USAGE`,
separated by dividers.

Every tab is scrollable and keeps its natural minimum height: when the window is reduced, the
content scrolls instead of being squeezed, text wraps and is never clipped on the right.

Control panel: Pause or Resume with a state indicator, interval field with Apply, Refresh now,
connection indicator and the countdown to the next request. On pause the header badge changes to
PAUSED, the window title gets the paused suffix, the button turns green with a Resume label, the
countdown shows Paused and the tray icon and menu show the paused state. The interval
field accepts 10 to 3600 seconds.

History records are written when the remaining balance changes between two
requests. Recording behaviour is selected in Settings:

| Mode               | Behaviour                                                                          |
|--------------------|------------------------------------------------------------------------------------|
| Limit and rotate   | keeps the newest `Maximum length` records, default 500, oldest records are dropped |
| Keep until cleared | stores every change without trimming                                               |
| Do not record      | keeps records in memory only until exit, nothing is written to disk                |

`Minimum gap` skips records that arrive sooner than the configured number of
minutes after the previous one; `every change` disables the filter.

History and statistics describe only what the application recorded itself, they are
never derived from the values returned by the API. The covered window is the
span between the oldest and the newest stored record, the spent amount is the
sum of the balance decreases inside this window, and the averages are the
spent amount divided by the window length. Calendar day, week and month sums
are not shown: they would silently mix the observed records with the time the
application was closed, and clearing the history would keep the totals wrong.
A shortened or cleared history therefore produces a shorter window instead of a
wrong daily total.

History is stored per API key in
`~/.cache/smart-limit-monitor/profiles/<sha256 prefix>/history.json`. Changing or
removing the key switches to an empty profile and clears the last snapshot, so
values of the previous key never appear in the window. Profiles of previous
keys stay on disk and can be removed with the cache directory.
Clearing the history asks for confirmation and removes the history file of the
active key.

### Settings

API key with a password mask and a Remove button, poll interval,
notifications, autostart, history persistence, history length limit and the
theme. Dark is the default, the theme is applied immediately after saving. System reads the
freedesktop appearance setting over D-Bus, or the KDE color scheme file, and follows the switch
while the application is running.

## Keyboard shortcuts

| Shortcut   | Action          |
|------------|-----------------|
| F5         | Refresh now     |
| Ctrl+P     | Pause or Resume |
| Ctrl+,     | Settings        |
| F1         | Help            |
| Ctrl+Alt+A | About           |
| Ctrl+Q     | Exit            |

The window close button hides the window to the tray, monitoring continues.
Exit from the tray menu or File -> Exit stops the worker and quits.

## Launchers

Tools -> Create menu entry writes `~/.local/share/applications/smart-limit-monitor.desktop`.
Tools -> Create desktop shortcut writes the same entry to the desktop.
Tools -> Remove launchers removes only entries created by the application.
The Settings switch "Start with the system" writes
`~/.config/autostart/smart-limit-monitor.desktop` that starts the application
minimized with `--minimized`.

## Development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
python3 -m smart_limit_monitor
python3 -m pytest
```

All network work runs in a worker thread. The window updates are coalesced to at most one
repaint per five seconds, so a slow request never blocks the interface and dialogs open
without waiting for the poll cycle.

Tests run headless with `QT_QPA_PLATFORM=offscreen`, use `tmp_path` for the
configuration and cache directories and never read or write the real user data.
Modal dialogs are not opened in tests.

## Links

- Website: https://smartlegionlab.github.io/projects/smart-limit-monitor-py.html
- Repository: https://github.com/smartlegionlab/smart-limit-monitor-py
- Author: https://github.com/smartlegionlab
- License: https://github.com/smartlegionlab/smart-limit-monitor-py/blob/master/LICENSE

## Disclaimer

By using this software, you agree to the full disclaimer terms.

Summary: software is provided "AS IS" without warranty. You assume all risks.

Full legal disclaimer: [DISCLAIMER.md](DISCLAIMER.md)

## License

BSD 3-Clause License, see [LICENSE](LICENSE).

Copyright (c) 2026, Alexander Suvorov.
