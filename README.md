<img src="images/icon.png" alt="Rad Pro Monitor" width="96" align="right">

# Rad Pro Monitor for Home Assistant

![Version](https://img.shields.io/github/v/release/SirYasko/HA-Rad-Pro-Monitor) ![License](https://img.shields.io/github/license/SirYasko/HA-Rad-Pro-Monitor)

Home Assistant integration for **Geiger counters running [Rad Pro](https://github.com/Gissio/radpro) firmware**, connected over **USB**. No ESP, no Wi‑Fi bridge, no MQTT – plug the counter into your Home Assistant host and it is discovered automatically.

[![Open your Home Assistant instance and open this repository.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=SirYasko&repository=HA-Rad-Pro-Monitor&category=integration)
[![Open your Home Assistant instance and start setting up Rad Pro.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=radpro_monitor)

[!["Buy Me A Coffee"](https://www.buymeacoffee.com/assets/img/custom_images/orange_img.png)](https://www.buymeacoffee.com/siryasko)

## Features

- **Automatic USB discovery** – plug the counter in, Home Assistant shows *Discovered: FNIRSI GC-01* (or your model).
- **Dose rate (µSv/h)** and **count rate (cpm)** averaged from the pulse counter over the polling interval – less noise than the instantaneous value.
- **Accumulated dose**, pulse count, battery voltage, tube type, tube lifetime and tube sensitivity.
- **Electric and magnetic field** on devices that have these sensors.
- **Data log import** – the counter keeps logging while it is unplugged (or while Home Assistant is down). After reconnecting, the new records are downloaded and the missing hours are added to the long‑term statistics (mean/min/max) of count rate and dose rate. Hours Home Assistant recorded itself are never overwritten. Runs at start, after every reconnect, every 6 hours, or with the **Import data log** button.
- **True random numbers** – action `radpro_monitor.get_random` returns bytes from Rad Pro's radioactive‑decay random generator.
- **Automatic clock sync** – the counter's time and time zone follow Home Assistant: the time zone is checked on every poll (daylight saving time), the clock on connect and once a day (corrected when more than 5 s off). Can be switched off; a **Sync clock** button sets it immediately.
- **Connected** sensor – on while the counter answers over USB, handy for automations.
- **Multiple counters** – each one is a separate device identified by its Rad Pro device ID, with its own entities (`sensor.radpro_fnirsi_gc_01_0020_dose_rate`, …). Moving a counter to another USB port keeps its entities.
- Survives unplugging: entities become unavailable and recover automatically.
- Translated into **English, Polish, Spanish and French** (other languages fall back to English).
- Works with **every device supported by Rad Pro** (FS2011, Bosean FS‑600/FS‑1000/FS‑5000, FNIRSI GC‑01, GQ GMC‑800, …) – the integration only uses the [Rad Pro USB protocol](https://github.com/Gissio/radpro/blob/main/docs/comm.md).

## Installation

1. Click **Open repository** above (or in the Marketplace add the custom repository `https://github.com/SirYasko/HA-Rad-Pro-Monitor`, category *Integration*) and download **Rad Pro Monitor**.
2. Restart Home Assistant.
3. Plug the counter into a USB port of the Home Assistant host and switch it on.
4. Accept the *Discovered* notification in **Settings → Devices & services** – or click **Add integration** above and pick the serial port manually.

> On some models USB data communication must be enabled in the counter's settings first (see the Rad Pro user manual for your device).

### Options

**Polling interval** entity on the device page, or **Settings → Devices & services → Rad Pro Monitor → Configure** – polling interval (5–3600 s, default 60 s). Count rate and dose rate are averaged over this interval; a longer interval gives a smoother value.

## Entities

| Entity | Unit | Description |
|---|---|---|
| `sensor.radpro_<device>_dose_rate` | µSv/h | Dose rate over the last polling interval (count rate ÷ tube sensitivity) |
| `sensor.radpro_<device>_count_rate` | cpm | Count rate averaged over the polling interval |
| `sensor.radpro_<device>_count_rate_cps` | cps | The same in counts per second |
| `sensor.radpro_<device>_instant_count_rate` | cpm | Instantaneous rate reported by the device – the value on its screen (disabled by default) |
| `sensor.radpro_<device>_instant_count_rate_cps` | cps | The device's instantaneous rate in counts per second |
| `sensor.radpro_<device>_instant_dose_rate` | µSv/h | Instantaneous dose rate – the device's own rate ÷ tube sensitivity |
| `sensor.radpro_<device>_instant_precision` | ±% | Confidence interval of the device's instantaneous rate – **the ±% on the counter's screen**. The averaging mode (adaptive fast / adaptive precision / 1 minute) is detected from the rate itself and shown as attribute `averaging` |
| `sensor.radpro_<device>_count_rate_precision` | ±% | Confidence interval of the averaged count rate. Longer polling interval = more pulses = better precision |

Both precision sensors use Rad Pro's own formula (`getConfidenceInterval()` in the firmware: 1.96/√n + 0.921/(n + 0.341), 95 %).
| `sensor.radpro_<device>_average_dose_rate` | µSv/h | Average since the last **Reset average and dose** – pulses ÷ tube running time, like the counter's *Average* screen |
| `sensor.radpro_<device>_average_count_rate` | cpm | The same in cpm |
| `sensor.radpro_<device>_average_count_rate_cps` | cps | The same in counts per second |
| `sensor.radpro_<device>_average_precision` | ±% | Precision of the average – gets better the longer it runs |
| `sensor.radpro_<device>_accumulated_dose` | µSv | Dose since the last **Reset accumulated dose** (attribute `since`); before the first reset, since the tube was new |
| `sensor.radpro_<device>_electric_field` | V/m | Only on devices with this sensor |
| `sensor.radpro_<device>_magnetic_field` | µT | Only on devices with this sensor |
| `binary_sensor.radpro_<device>_connected` | – | Counter connected and answering |
| `number.radpro_<device>_scan_interval` | s | Polling interval (5–3600 s) – same as in the options, applied immediately |
| `switch.radpro_<device>_auto_clock_sync` | – | Keep clock and time zone in sync automatically (on by default) |
| `button.radpro_<device>_sync_clock` | – | Set the device clock and time zone from Home Assistant |
| `button.radpro_<device>_reset_dose` | – | Start the average and the accumulated dose from zero (only in Home Assistant – the counters on the device are not touched). Reset the average on the counter at the same time to compare both |
| `button.radpro_<device>_import_datalog` | – | Import new data log records into statistics now |
| `button.radpro_<device>_clear_datalog` | – | Import, then erase the data log on the device (disabled by default) |
| *Diagnostic:* pulse count, battery (%, Li-ion devices), battery voltage, tube lifetime, tube sensitivity, tube type, time zone, clock offset | | |
| *Diagnostic, disabled by default, if supported:* tube dead time, dead-time compensation, HV generator frequency and duty cycle | | |

`<device>` is the model plus the last 4 characters of the Rad Pro device ID, e.g. `fnirsi_gc_01_0020` – so several counters, even of the same model, never collide. The device name follows the same rule (*FNIRSI GC-01 0020*).

The full list of entities is written to the Home Assistant log when the integration starts (level `info`):

```yaml
logger:
  logs:
    custom_components.radpro_monitor: info
```

The dose rate uses the tube sensitivity configured on the counter (**Settings → Geiger tube** in Rad Pro), so the value in Home Assistant always matches the display.

### Typical values

Natural background is usually **0.05–0.30 µSv/h**. Short spikes are normal statistics; look at averages (e.g. a *Statistics* helper with a 1 h mean) before drawing conclusions.

### Example: alert on high radiation

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.radpro_fnirsi_gc_01_0020_dose_rate
    above: 1
    for: "00:05:00"
actions:
  - action: notify.notify
    data:
      title: "☢️ Radiation"
      message: "Dose rate {{ states('sensor.radpro_fnirsi_gc_01_0020_dose_rate') }} µSv/h"
```

## Actions

### `radpro_monitor.get_random`

Returns true random bytes (1–64, default 16). `device_id` is optional when only one counter is configured. At background radiation the generator is slow (several pulses per byte), so long requests may take a while.

```yaml
action: radpro_monitor.get_random
data:
  length: 8
response_variable: rnd
# rnd.hex = "8623342ccb2ed89e", rnd.bytes = [134, 35, …], rnd.integer = 9665626592259266718
```

### `radpro_monitor.set_tube_counters`

Sets the tube's lifetime pulse count and/or lifetime (hours), e.g. after replacing the tube. Setting the pulse count also resets the accumulated dose. Jumps of the counter are skipped by the data log import.

```yaml
action: radpro_monitor.set_tube_counters
data:
  pulse_count: 0
  tube_time: 0
```

### Clearing the data log

**Clear data log** (disabled by default – enable it on the device page) first imports the log and erases it only when nothing can be lost: the counter must have been connected to Home Assistant since before the previous full hour, otherwise the button refuses and tells you when to try again.

Other settings (alarm thresholds, tube sensitivity, units, display, sound) cannot be changed over USB – Rad Pro only allows that on the device. The high-voltage generator settings are intentionally not exposed.

## FAQ

**The data log import shows wrong values.** The import uses the counter's own clock. Keep **Auto clock sync** on (default); jumps caused by clock changes are skipped automatically.

**Why "Rad Pro Monitor" / `radpro_monitor`?** Another, unrelated custom integration already uses the domain `radpro`; a different domain lets both be installed side by side.



**The device is not discovered.** Check that it shows up in **Settings → System → Hardware → All hardware** as *Rad Pro* (USB ID `0483:5740`). If it is there, add the integration manually and select its port.

**Can I use the counter in another program at the same time?** No – only one program can talk to the serial port at a time.

**Does it change settings on my counter?** No. The integration only reads values. The only write is the **Sync clock** button, when you press it.

## Support

- Bugs and ideas: https://github.com/SirYasko/HA-Rad-Pro-Monitor/issues
- If this saves you time

[!["Buy Me A Coffee"](https://www.buymeacoffee.com/assets/img/custom_images/orange_img.png)](https://www.buymeacoffee.com/siryasko)

Rad Pro firmware is made by [Gissio](https://github.com/Gissio/radpro) – this integration is an independent project.

## Changelog

See [CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE)
