# Changelog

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
