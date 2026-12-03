# Setup, print summaries and reminders — 0.6.0

## Create a dashboard

After updating through HACS and restarting HA, open **Creator 5 tools** from the
integration's Configure form while signed in as an administrator. The optional
**Show Creator 5 tools in the sidebar** preference defaults to off. Select a
configured printer, choose a dashboard title/address and optional sidebar checkbox,
then click **Create dashboard**. Existing dashboards and their visibility are unchanged.

The new native dashboard has Printer and Materials views, using the selected
printer's actual entity IDs. Renamed entities are supported and disabled entities
are omitted. Materials are grouped into four slots with native color swatches.
Enabled controls, temperatures, the camera, last-print details and maintenance
records are included. Camera viewing still uses the existing on-demand entity.

The dashboard is a normal editable HA dashboard. Creation never replaces another
dashboard. If the address is already taken, choose another. Later integration
updates do not rewrite your cards. Controls enabled after creation can be added
using HA's card editor, or included by creating another dashboard at a new address.

The admin setup page is separate from the dashboard. If its usual sidebar address
is occupied, the integration uses an available suffix and preserves the existing panel.
Headless HA installations keep monitoring without loading a frontend.

## Alert pictures

Enable **Attach a camera picture to alerts** in Configure (the printer camera must
be enabled too). For completed, bed-cooled, error and prolonged-pause alerts:

1. If the chamber light reports off, the integration switches it on and waits the
   configured time (default 10 s, 0–30) for the light and camera exposure to settle.
2. It grabs one frame through the existing camera entity and saves it to
   **Media → creator5**, keeping the 20 most recent pictures per printer.
3. It sends the alert with the picture, then switches the light back off.

A light that is already on, or whose state is unknown, is left alone. Set the delay
to 0 to never switch the light. If the light command can't be confirmed (for
example a weak Wi-Fi link), the picture is still taken without waiting; the light is
switched off afterwards only if a fresh status read reports it on. Each command is
sent at most once. Alerts with pictures arrive about 10–20 seconds later than
without. Connection-lost and maintenance alerts never include a picture. Reloading
the integration during the few seconds the light is on can leave it on.

Phone alerts show the picture (Android `image`, iOS `attachment`); the Companion app
fetches it with its own login, and the file is not made public. Home Assistant
notification-panel alerts can't display authenticated media, so they say a picture
was saved instead.

Alerts sent through **Configure → Notifications** include the picture
automatically. For your own automation on `creator5_event`, add this to its notify
action in YAML:

```yaml
data: >-
  {{ {'image': trigger.event.data.image, 'attachment':
  {'url': trigger.event.data.image, 'content-type': 'jpeg'}}
  if trigger.event.data.image else {} }}
```

## Choose notifications

Notifications are **off by default**. In **Settings → Devices & services → Creator 5
→ Configure → Notifications**:

- **Send alerts to:** Off, **Home Assistant notifications**, or a phone with the
  Home Assistant app (listed as "Phone: …"). You can change it at any time; the
  change applies immediately without restarting monitoring.
- **Alerts to send:** tick the events you want. Unticked events are not sent.

A Home Assistant notification for an event replaces the previous one of the same
kind rather than piling up. If the chosen phone is later removed from Home
Assistant, alerts are skipped with a warning in the log, and the form shows it as
"(not available)" until you choose another destination.

| Event | Behavior |
| --- | --- |
| Print completed | Once when a tracked job reaches the printer's completed state |
| Bed cooled | Once after that completion, when the bed is below the configured Celsius threshold and its target is off |
| Printer error | Once for a newly observed error/code; unchanged errors do not repeat |
| Prolonged pause | Once after a continuous pause reaches the configured delay |
| Connection lost | Once after an outage that starts during a job (printing, heating or paused) reaches the configured delay. Switching off an idle, finished or auto-shut-down printer does not alert |
| Maintenance due | Once when a configured reminder crosses its printing-hours interval |

Every alert is also fired as a `creator5_event` event (`entry_id`, `device_id`,
`kind`, `message`, `image`) whatever destination you choose, so you can build your
own automations, for example to send to several phones. Alerts send messages only;
they send no printer commands or completion acknowledgement. Alert pictures are
separate and opt-in (above). Filenames are excluded from notifications.

**Upgrading from 0.7 or earlier:** the tools page used to create a "Printer
alerts" automation. It is not changed or removed automatically. Delete or disable
it in **Settings → Automations & scenes** when you switch to the Notifications
options, or you will get each alert twice.

The defaults are a 10-minute prolonged pause and a 2-minute connection outage.
Change them in the integration's **Configure** form. Startup/reload does not replay
past completion/error/reminder events. Alert timers begin fresh after reload, and
brief disconnects that recover before the delay do not notify. Events follow the
existing poll interval, so detection is not instantaneous.

## Last-print summary

The **Last print** sensor retains one most recent result: completed, failed,
cancelled or unconfirmed. Attributes include filename, the reported elapsed duration,
inferred start time, completion-observed time and an incomplete-observation flag.
A job is **failed** when HA saw an error state or error code during it and it then
ended without completing (returned to ready or was cancelled). `error_code` holds the
last reported code, if any. A recovered error, such as a resumed filament runout,
still ends as completed, with `error_code` kept for reference. The
created dashboard displays these details without needing custom cards.

HA records this summary from observed transitions; the printer is not queried for
a historical job log. Already-running jobs, missed updates, HA restarts during a
job and unobserved job transitions are marked incomplete. Returning to ready without
an observed completion is unconfirmed, never assumed successful. The last active
elapsed reading is retained when firmware resets its timer on completion; it may
lag the finish by a poll interval. Completion time is when HA observed the outcome,
not a timestamp supplied by the printer. Heating/error states do not by themselves
mean a job finished.

The summary survives integration reloads and remains readable while the printer
is offline. Only one previous job is retained; there is no growing job-history database.

## Bed-cooled indicator

**Bed cooled after print** is unknown before a tracked completion, then follows
the bed reading and target. The default threshold is strictly below 40 °C,
configurable from 20–70 °C. A missing/invalid reading is unknown, and a nonzero
bed target prevents an on state. Starting a new job clears the prior completion.
The notification fires only once per completion even if the bed is later reheated
and cools again. This reports the bed only, not the temperature or safety of the
nozzles, chamber or printed object.

## Maintenance reminders

Under **Configure**, set a printing-hours interval for bed cleaning, rail lubrication
and nozzle inspection. Each starts at **0 (disabled)**. The values are your own
reminder preferences, not manufacturer-prescribed service intervals.

Enabling an interval begins tracking from the current reported lifetime printing
hours; it does not claim maintenance was performed. After doing the work, press
**Record bed cleaning**, **Record rail lubrication** or **Record nozzle inspection**
on the device page or created dashboard. This records the date/current counter
and resets that reminder locally. No printer command or extra status request is sent.

Remaining hours and due indicators are available as entities. Unknown lifetime data
makes remaining/due unknown. A printer lifetime-counter rollback invalidates existing
baselines rather than inventing usage; record the next actual service to restart
tracking. Records and baselines survive reloads.

## Error explanations

The existing raw, format-validated error code remains available. A separate
**Error explanation** sensor adds original plain-language summaries for selected
codes in FlashForge's [Creator 5 error reference](https://wiki.flashforge.com/en/creator-series/creator-5-series/error_code_creator_5).
The supported set covers filament interruption/clog detection, rejected files,
model mismatch, tool pickup, nozzle heating/file-validation checks and bed/chamber
heating faults. The vendor lists multiple possible causes for some codes; hints
are checks, not remote diagnoses. Unknown codes remain visible with a reference
link; meanings from other printer families are not guessed. No error-clearing or
recovery command is sent.

## Local data and permissions

Job/maintenance state is stored with HA's storage helper under an entry-specific
`creator5.<entry_id>.history` key. It contains a bounded filename and selected job
metadata, not the printer's raw response or credentials. Writes are throttled and
pending changes flush on unload. Integration removal deletes its own storage file;
HA Recorder retention, existing dashboards/automations and backups are independent.
Filenames/summary records never enter integration diagnostics. Normal HA history
and authorized household users may still see the entities' attributes.

The setup helpers require an authenticated administrator. The frontend is bundled
with the integration, uses HA's authenticated dashboard APIs,
and loads no third-party scripts. It contains no printer address or credentials.
These additions use the existing status poll and send no new printer commands.
