# Changelog

## 1.0.1 – 2026-12-12

### Fixed
- USB discovery no longer opens the port of a counter that is already set up (could mix up its answers at start-up or after a replug).
- An interrupted data log download no longer marks the missing hours as imported – they are downloaded again on the next try.
- Two data log imports (button during the automatic import) no longer run at the same time; the long download timeout is set and used under one lock.
- A port that disappears (unplug, USB reset) is closed and reopened, so entities come back by themselves after a replug; a counter plugged in while Home Assistant waits for it starts at once instead of at the next retry (up to 10 min).
- Time zones with quarter hours (e.g. UTC+5:45) are sent exactly, not rounded.
- `get_random` reports a counter error as a device error, and actions say so when no counter is loaded.
- README: precision note moved below the entity table.

## 1.0.0 – 2026-12-11

First release.

### Features
- USB discovery of Geiger counters running Rad Pro firmware (`0483:5740`), manual port selection for other USB chips; ports used by other integrations (Zigbee/Thread dongles) are hidden.
- Multiple counters: one device per counter, identified by its Rad Pro device ID; entity IDs and device name always include the last 4 characters of that ID (`sensor.radpro_fnirsi_gc_01_0020_dose_rate`).
- Dose rate and count rate (cpm, cps) averaged from the pulse counter over the polling interval (5–3600 s).
- Instantaneous dose rate and count rate (cpm, cps) as shown on the counter's screen.
- Precision (±%) of both, using Rad Pro's own confidence-interval formula; the counter's averaging mode is detected automatically.
- Average dose rate and count rate since the last reset, with precision – like the counter's *Average* screen – and accumulated dose; **Reset average and dose** button (the counter's own counters are not touched).
- Diagnostics: pulse count, battery (% and V), tube type, lifetime and sensitivity, time zone, clock offset, dead time, dead-time compensation, HV generator frequency and duty cycle; electric and magnetic field on devices that have them.
- **Connected** binary sensor and **Polling interval** setting on the device page.
- Automatic clock and time-zone sync (daylight saving time included) and a **Sync clock** button.
- Data log import into long-term statistics (fills only hours Home Assistant did not record), **Import data log** and safe **Clear data log** buttons.
- Actions `radpro_monitor.get_random` (true random bytes) and `radpro_monitor.set_tube_counters`.
- Entity list written to the Home Assistant log on start.
- Translations: English, Polish, Spanish, French.
