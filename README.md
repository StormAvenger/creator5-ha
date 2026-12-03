# ⚠️ EXPERIMENTAL — USE AT YOUR OWN RISK

# FlashForge Creator 5 for Home Assistant

An unofficial LAN integration for monitoring a FlashForge Creator 5 printer in
Home Assistant, with an on-demand camera and optional, verified printer controls.

**Only the Creator 5 Pro has been tested on real hardware.** The standard Creator 5
is detected by the integration, but its behavior has not been verified on a
physical printer. Compatibility is not guaranteed.

I'm currently running this integration on my own Creator 5 Pro, and it is working
well for monitoring and chamber-light control in my setup. It was developed quickly with substantial AI assistance
("vibe-coded"), so expect rough edges and bugs. It is experimental software,
provided without warranty. Feedback, testing reports, code reviews and contributions
are very welcome. This project is not affiliated with or endorsed by FlashForge.

## Features

- Printer state, current filename, progress, layers, elapsed/remaining time and estimated finish time.
- On-demand current-model thumbnail and reported lifetime printing time/free storage.
- Bed and tool temperatures and targets, defaulting to Celsius for this device.
- Four material slots with material names, filament presence and color swatches.
- Reported nozzle diameters and optional manual tool-to-slot assignments and notes.
- Pro-specific chamber readings and door/lid status.
- Reported fan readings, firmware/model information, error codes and connection health.
- On-demand camera viewing through Home Assistant.
- Chamber-light on/off control.
- Reported lifetime filament, speed multiplier, Z offset, auto-shutdown and material-station activity.
- Optional pause/resume, completion acknowledgement, slot metadata editing, auto-shutdown, speed and temperature-target controls.
- On-demand recent-file browser and previews; optional upload-only, reprint and confirmed cancellation.
- Guided native dashboard and optional notification setup, with an optional sidebar shortcut.
- Optional camera pictures on alerts, briefly switching on the chamber light if it was off.
- Optional automatic dismissal of the print-complete screen after a chosen delay.
- Persisted last-print summary and a configurable bed-cooled indicator.
- User-set maintenance reminders and selected vendor-verified error explanations.
- Shared status polling every 10 seconds by default, configurable from 5–300 seconds.

New control groups are **off by default** and enabled individually in Configure.
Completion acknowledgement runs when its button is pressed, by your own automation,
or, if you enable it, automatically after a delay you choose (see the trade-off in
the controls guide). Slot edits change metadata, not filament loading. Material
assignments remain manual; the integration does not detect which slot feeds each tool.
See [controls, limits and validation status](docs/controls.md).

## Requirements and tested setup

| Item | Requirement / evidence |
| --- | --- |
| Home Assistant | Minimum 2026.10.1; tested with 2026.10.1 |
| Printer | Creator 5 Pro in LAN mode |
| Firmware | Monitoring and light control on 1.9.9 and 2.0.0. Other new controls need hardware validation |
| Standard Creator 5 | Experimental detection and synthetic tests only; no hardware validation |
| Install method | HA 2026.11+: the built-in Marketplace, connected to GitHub. HA 2026.10: HACS |
| Network | HA must reach the printer: UDP 48899, TCP 8898, and TCP 8080 for camera viewing |

Use a trusted local network: the stock printer LAN API uses unencrypted HTTP.
Remote access to Home Assistant does not itself establish a route from HA to the printer.

## Installation

### 1. Download

**Home Assistant 2026.11 or newer (Marketplace):**

1. Open **Settings → Marketplace** and choose **Add from link**.
2. Enter `https://github.com/StormAvenger/creator5-ha`. Custom repositories need
   the Marketplace's GitHub connection (a one-time device sign-in; it reads public
   information only).
3. Open **Creator 5 LAN (experimental)**, download it and restart when prompted.

**Home Assistant 2026.10 (HACS):** open **HACS → ⋮ → Custom repositories**, enter
the same URL as an **Integration**, download **Creator 5 LAN (experimental)** and
restart. If you already installed it through HACS, HA 2026.11 moves it into the
Marketplace automatically; nothing needs reinstalling.

This is a custom repository; it is not in the default catalog.

### 2. Connect the printer

1. Enable LAN mode on the printer and obtain its IP address and LAN check code.
2. In HA, open **Settings → Devices & services → Add integration**.
3. Search for **Creator 5** and select **FlashForge Creator 5 (experimental)**.
4. Enter the printer IP and case-sensitive LAN check code, then select **Submit**.
5. Finish the device setup. HA identifies the serial and model automatically.

Setup checks only the entered address. It does not scan the network or send printer
control commands. Unsupported or conflicting model identification stops setup.

### 3. Optional settings

Open the integration's **Configure** form. It is grouped into sections:

- **Notifications:** where alerts go (off by default) and which alerts to send.
- **Auto-clear bed:** confirm "bed is clear" automatically a set number of minutes
  after a print finishes (off by default).
- **Monitoring and camera**, **Optional printer controls**, **Maintenance
  reminders** and **Tool assignments**.

Update manual tool assignments when you change the physical setup. Saving options
sends no printer commands.

The separate last-success timestamp entity is disabled by default to avoid noisy
Activity entries. Current/total layers and progress are continuous measurements,
so they retain history without a stream of Activity entries. Connection health remains available.

## Files, dashboard and notifications

As an administrator, open **Settings → Devices & services → Creator 5 → Configure**
and follow **Creator 5 tools**. The tools page remains accessible with its sidebar
shortcut off (the default). Enable **Show Creator 5 tools in the sidebar** if wanted.

Choose **Refresh files** for the printer's recent-file list and **Show preview** for
a selected thumbnail. Enable **file uploads, reprints and cancellation** separately
in Configure to use those actions. Each requires confirmation. Uploads use a unique
filename, accept trusted sliced `.3mf`/`.gcode` files up to 64 MiB, and never start
a print. Reprinting requires a clear bed and the correct slicer-numbered material
slots; previous custom mappings and HA tool notes are not applied. See the
[file tools guide and limitations](docs/files.md). These new actions are not yet
hardware-validated.

On the tools page, select your printer
and click **Create dashboard** for a separate, editable native dashboard with grouped
material slots, camera, print information and enabled controls. Existing dashboards
are never replaced. A checkbox chooses whether the new dashboard appears in the
sidebar; it defaults to off and does not change existing dashboards.

Notifications are set in **Configure → Notifications**: choose Home Assistant
notifications or a phone with the Home Assistant app, and which alerts to send.
They are off by default and filenames are never included. Every alert is also fired
as a `creator5_event` event for your own automations. If you created a "Printer
alerts" automation from the tools page in an earlier version, delete or disable it
in **Settings → Automations** so alerts aren't sent twice.

See [setup, print summaries, cooling and maintenance](docs/usability.md). The older
manual dashboard examples remain available:

- [Full dashboard example](dashboards/creator5.yaml)
- [Material-slot card example](dashboards/material-slots.yaml)
- [Dashboard setup and entity details](docs/slot-display.md)

A separate [job-information card example](dashboards/job-overview.yaml) displays
the current model preview, filename, finish estimate and usage/storage readings.
See [job-monitoring limitations and privacy](docs/job-monitoring.md).

Configure tool-to-slot assignments first. Adjust the examples' entity IDs if your
HA device has a different name. Dashboard examples are not automatically installed
or replaced by updates.

## Updates and removal

The Marketplace (or HACS on HA 2026.10) checks GitHub periodically and offers
available updates. Install the desired release, then restart Home Assistant to load
the updated integration. Existing
printer configuration and options are retained; automatic installation requires
separate user configuration.

To remove the integration, delete its printer entry under **Devices & services**,
then remove it in the Marketplace (or HACS) and follow its restart instructions.

## Troubleshooting

| Problem | Check |
| --- | --- |
| Could not identify printer | Correct IP, LAN mode and UDP 48899 access from HA |
| Invalid LAN code | Exact capitalization; use the LAN code, not the serial number |
| Cannot read status | Printer powered on and reachable from HA on TCP 8898 |
| Printer IP changed | Use **⋮ → Reconfigure** on the integration, or add the printer again; the saved address is updated and history is kept |
| Readings flicker or go unavailable briefly | One or two missed status replies are ignored; longer outages show unavailable. Frequent outages usually mean a weak Wi-Fi link to the printer |
| Printer off when HA starts | Entities show unavailable until it is switched on; no restart needed. Very first setup still needs the printer on |
| Model mismatch | Report model and firmware; setup deliberately stops rather than guessing |
| No camera picture | Camera viewing enabled and TCP 8080 reachable |
| Light or other control times out | Check the printer's Wi-Fi signal and HA's route to it; status polling can keep working on a weak link. Check the printer before retrying |
| Optional control unavailable | Enable its group in Configure and check the allowed printer states in the controls guide |
| Tool material is unknown | Assign that tool to a material slot in Configure |

See the [installation guide](docs/install.md) for more detail.

## Feedback and contributions

Please [open an issue](https://github.com/StormAvenger/creator5-ha/issues) for bugs,
feature suggestions or testing reports. Include the integration version, HA version,
printer model, firmware and steps to reproduce the problem. Reports from standard
Creator 5 owners would be especially useful.

Do not post LAN codes, serial numbers, IP/MAC addresses, private camera URLs, raw
printer responses or unreviewed diagnostics. Integration diagnostics omit printer
credentials and identifiers, but review the entire file before sharing it.

Useful future work includes broader firmware/base-model testing, more verified error
meanings and investigating camera reconnect behavior. Hardware test reports are welcome.

## Development and validation

The standalone `creator5py` client lives inside `custom_components/creator5/creator5py`
and is also packaged as an independent Python library. It has no HA dependency.
Use Python 3.12 or newer for client development, with a fresh virtual environment
on macOS or Ubuntu:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m pytest tests --ignore=tests/ha
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
node tests/frontend/test_setup.mjs
```

HA runtime tests use a separate Python 3.14 environment pinned to HA 2026.10.1.
Version 0.8.0 passes 252 client tests, 172 HA tests and 21 frontend workflow checks.
All modules also import without warnings on HA 2026.12.0, which the HA test
framework does not support yet. See [validation and physical-test limitations](docs/releases/0.8.0.md). Earlier
public HACS download and fresh authenticated Pro setup were also verified. This does not establish compatibility with every printer or HA version.
Tests use synthetic data and do not contact a printer. The same checks, plus HACS and
hassfest validation, run in GitHub Actions on standard free runners for this public
repository; see the [cost policy](docs/cost-policy.md).

AI agents working on this repository follow [AGENTS.md](AGENTS.md).
See [validation evidence](docs/hacs-candidate.md), [API research](docs/api-research.md),
[development scope and sources](docs/legal-and-sources.md), and the
[project guide](docs/project-guide.md).

## License

Copyright (C) 2026 StormAvenger. Licensed under the
[GNU General Public License, version 3 only](LICENSE) (`GPL-3.0-only`), without
warranty. Third-party dependencies retain their own licenses.
