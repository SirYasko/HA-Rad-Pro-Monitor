"""Polling coordinator for Rad Pro."""

from __future__ import annotations

from dataclasses import dataclass, field
import asyncio
import logging
import time

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .stats import confidence_interval, detect_instant_window
from .api import RadProClient, RadProCommandError, RadProError, RadProIdentity
from .const import (
    CLOCK_CHECK_EVERY,
    CLOCK_TOLERANCE,
    CONF_AUTO_CLOCK_SYNC,
    CONF_DOSE_BASELINE,
    CONF_DOSE_BASELINE_TUBE_TIME,
    CONF_DOSE_RESET_AT,
    CONF_SCAN_INTERVAL,
    DEFAULT_AUTO_CLOCK_SYNC,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    PULSE_COUNT_WRAP,
    scan_interval,
)

_LOGGER = logging.getLogger(__name__)

# Optional GET commands, only available on some hardware.
OPTIONAL_COMMANDS = {
    "electric_field": "GET electricField",
    "magnetic_field": "GET magneticField",
    "dead_time": "GET tubeDeadTime",
    "dead_time_compensation": "GET tubeDeadTimeCompensation",
    "hv_frequency": "GET tubeHVFrequency",
    "hv_duty_cycle": "GET tubeHVDutyCycle",
}

# Single Li-ion cell (e.g. FNIRSI GC-01, Bosean FS-5000): 3.0 V empty, 4.2 V full.
LIION_EMPTY, LIION_FULL = 3.0, 4.2

IMPORT_EVERY = 6 * 3600  # seconds


class RadProClearRefused(Exception):
    """Clearing the data log now could lose records not yet in Home Assistant."""

    def __init__(self, ready_at: float) -> None:
        super().__init__(ready_at)
        self.ready_at = ready_at

type RadProConfigEntry = ConfigEntry[RadProCoordinator]


@dataclass
class RadProData:
    """One set of readings."""

    count_rate: float | None = None  # cpm averaged over the polling interval
    count_rate_precision: float | None = None  # ±% (95 %) of count_rate
    instant_precision: float | None = None  # ±% (95 %) of the device's rate
    instant_mode: str | None = None  # detected averaging mode on the device
    # Average since the last reset, like the counter's "Average" screen
    average_count_rate: float | None = None  # cpm
    average_dose_rate: float | None = None  # µSv/h
    average_precision: float | None = None  # ±%
    instant_dose_rate: float | None = None  # µSv/h from the device's own rate
    instant_count_rate: float | None = None  # cpm reported by the device
    dose_rate: float | None = None  # µSv/h
    pulse_count: int | None = None
    accumulated_dose: float | None = None  # µSv since the last dose reset
    sensitivity: float | None = None
    battery_voltage: float | None = None
    battery_level: int | None = None
    tube_time: float | None = None  # seconds
    clock_offset: int | None = None
    time_zone: str | None = None
    time_zone_hours: float | None = None  # device time zone, hours from UTC
    extra: dict[str, float] = field(default_factory=dict)


class RadProCoordinator(DataUpdateCoordinator[RadProData]):
    """Reads the device every scan interval."""

    config_entry: RadProConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: RadProConfigEntry, client: RadProClient
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=scan_interval(
                entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )
        self.client = client
        self.identity: RadProIdentity | None = None
        self.tube_type: str | None = None
        self.supported_extra: list[str] = []
        self._last_pulses: int | None = None
        self._last_time: float | None = None
        # Data log import: at start, after every reconnect and every 6 hours.
        self._import_due = True
        self._last_import = 0.0
        self._importing = False
        self._import_lock = asyncio.Lock()
        self.connected_since: float | None = None  # wall clock, for clear_datalog
        self._last_clock_check = 0.0  # monotonic; 0 = check at next poll
        self._syncing = False
        self._instant_mode: str | None = None
        self._last_tz_sync = -CLOCK_CHECK_EVERY  # monotonic

    async def _async_setup(self) -> None:
        """Read static information once."""
        try:
            await self.hass.async_add_executor_job(self._setup_blocking)
        except RadProError as err:
            raise UpdateFailed(f"Rad Pro not responding: {err}") from err

    def _setup_blocking(self) -> None:
        self.identity = self.client.identify()
        try:
            self.tube_type = self.client.request("GET tubeType")
        except RadProCommandError:
            self.tube_type = None
        self.supported_extra = [
            key for key, cmd in OPTIONAL_COMMANDS.items() if self.client.probe(cmd)
        ]

    async def _async_update_data(self) -> RadProData:
        try:
            data = await self.hass.async_add_executor_job(self._update_blocking)
        except RadProError as err:
            # Forget the baseline so a reconnect does not produce a bogus average.
            self._last_pulses = self._last_time = None
            self._import_due = True
            self.connected_since = None
            self._last_clock_check = 0.0  # check the clock again after reconnect
            raise UpdateFailed(f"Rad Pro not responding: {err}") from err
        if self.connected_since is None:
            self.connected_since = time.time()
        if self._clock_needs_sync(data):
            self._syncing = True
            self.config_entry.async_create_background_task(
                self.hass, self._async_auto_sync(), "radpro_auto_clock_sync"
            )
        if not self._importing and (
            self._import_due or time.monotonic() - self._last_import > IMPORT_EVERY
        ):
            self._importing = True
            self.config_entry.async_create_background_task(
                self.hass, self._async_background_import(), "radpro_datalog_import"
            )
        return data

    @property
    def auto_clock_sync(self) -> bool:
        """Whether the clock is kept in sync automatically."""
        return self.config_entry.options.get(
            CONF_AUTO_CLOCK_SYNC, DEFAULT_AUTO_CLOCK_SYNC
        )

    @property
    def dose_baseline(self) -> int:
        """Tube pulse count when the accumulated dose was last reset."""
        return int(self.config_entry.options.get(CONF_DOSE_BASELINE, 0))

    @property
    def dose_baseline_tube_time(self) -> float:
        """Tube lifetime (s) when the accumulated dose was last reset."""
        return float(self.config_entry.options.get(CONF_DOSE_BASELINE_TUBE_TIME, 0))

    @property
    def dose_reset_at(self) -> str | None:
        """When the accumulated dose was last reset (ISO), None = never."""
        return self.config_entry.options.get(CONF_DOSE_RESET_AT)

    async def async_reset_dose(self) -> None:
        """Start the accumulated dose from zero (device counters stay as they are)."""
        await self.async_refresh()
        if not self.last_update_success or self.data.pulse_count is None:
            raise UpdateFailed("Rad Pro not responding")
        entry = self.config_entry
        self.hass.config_entries.async_update_entry(
            entry,
            options={
                **entry.options,
                CONF_DOSE_BASELINE: self.data.pulse_count,
                CONF_DOSE_BASELINE_TUBE_TIME: self.data.tube_time or 0,
                CONF_DOSE_RESET_AT: dt_util.utcnow().isoformat(timespec="seconds"),
            },
        )
        _LOGGER.info(
            "%s: average rate and accumulated dose reset at pulse count %d",
            entry.title,
            self.data.pulse_count,
        )
        await self.async_refresh()

    @staticmethod
    def ha_utc_offset_hours() -> float:
        """Home Assistant's current UTC offset (follows daylight saving time)."""
        offset = dt_util.now().utcoffset()
        return offset.total_seconds() / 3600 if offset else 0.0

    def _clock_needs_sync(self, data: RadProData) -> bool:
        """Time zone on every poll; time on connect and once a day."""
        if not self.auto_clock_sync or self._syncing or self._importing:
            return False
        if (
            data.time_zone_hours is not None
            and abs(data.time_zone_hours - self.ha_utc_offset_hours()) > 0.01
            # Do not retry endlessly if the device refuses the time zone.
            and time.monotonic() - self._last_tz_sync > CLOCK_CHECK_EVERY
        ):
            self._last_tz_sync = time.monotonic()
            return True
        if time.monotonic() - self._last_clock_check < CLOCK_CHECK_EVERY and (
            self._last_clock_check
        ):
            return False
        self._last_clock_check = time.monotonic()
        return data.clock_offset is not None and abs(data.clock_offset) > CLOCK_TOLERANCE

    async def _async_auto_sync(self) -> None:
        try:
            _LOGGER.info(
                "%s: clock or time zone out of sync – setting it from Home Assistant",
                self.config_entry.title,
            )
            await self.async_sync_clock()
        except UpdateFailed as err:
            _LOGGER.warning("%s auto clock sync failed: %s", self.config_entry.title, err)
        finally:
            self._syncing = False

    async def _async_background_import(self) -> None:
        try:
            await self.async_import_datalog()
        except Exception as err:  # noqa: BLE001 - never break polling
            _LOGGER.warning("%s data log import failed: %s", self.config_entry.title, err)
            self._last_import = time.monotonic()  # retry in IMPORT_EVERY

    async def async_import_datalog(self) -> int:
        """Import new data log records now; returns hours imported."""
        from .datalog import async_import_datalog  # noqa: PLC0415 - needs recorder

        # One import at a time: a second one (button during the automatic
        # import) waits and then finds only what is still new.
        async with self._import_lock:
            self._importing = True
            try:
                hours = await async_import_datalog(self.hass, self)
            finally:
                self._importing = False
        self._import_due = False
        self._last_import = time.monotonic()
        if hours < 0:
            # Statistics not created yet: try again in 15 minutes.
            self._last_import -= IMPORT_EVERY - 900
        return hours

    async def async_clear_datalog(self) -> None:
        """Import the data log, then erase it on the device.

        Refused while records could still be lost: the import leaves the current
        and the previous hour to the recorder, so the counter must have been
        connected to Home Assistant for that whole time.
        """
        now = time.time()
        safe_after = now - now % 3600 - 3600
        if self.connected_since is None or self.connected_since > safe_after:
            since = self.connected_since or now
            # First moment when the previous full hour starts after `since`.
            raise RadProClearRefused(since - since % 3600 + 2 * 3600)
        hours = await self.async_import_datalog()
        if hours < 0:
            raise RadProError("data log import is not complete yet")

        def _reset() -> None:
            self.client.request("RESET datalog")

        await self.hass.async_add_executor_job(_reset)
        _LOGGER.info("%s: data log erased on the device", self.config_entry.title)

    async def async_set_tube_counters(
        self, pulse_count: int | None, tube_time: int | None
    ) -> None:
        """Set the tube's lifetime pulse count and/or lifetime (seconds)."""

        def _set() -> None:
            if pulse_count is not None:
                self.client.request(f"SET tubePulseCount {pulse_count}")
            if tube_time is not None:
                self.client.request(f"SET tubeTime {tube_time}")

        await self.hass.async_add_executor_job(_set)
        # The pulse counter jumped: start a new averaging baseline.
        self._last_pulses = self._last_time = None
        _LOGGER.info(
            "%s: tube counters set (pulse count %s, tube time %s s)",
            self.config_entry.title,
            pulse_count,
            tube_time,
        )
        await self.async_request_refresh()

    async def async_random_bytes(self, length: int) -> bytes:
        """Collect `length` true random bytes from the device's generator."""

        def _collect() -> bytes:
            out = b""
            for _ in range(length * 4 + 10):
                chunk = self.client.request("GET randomData")
                out += bytes.fromhex(chunk)
                if len(out) >= length:
                    return out[:length]
                time.sleep(0.5)  # generator needs new pulses
            return out

        try:
            return await self.hass.async_add_executor_job(_collect)
        except (RadProError, ValueError) as err:
            raise UpdateFailed(f"Random data failed: {err}") from err

    def _update_blocking(self) -> RadProData:
        c = self.client
        data = RadProData()
        now = time.monotonic()
        data.pulse_count = int(c.request_float("GET tubePulseCount"))
        data.instant_count_rate = c.request_float("GET tubeRate")
        data.sensitivity = c.request_float("GET tubeSensitivity")
        data.battery_voltage = c.request_float("GET deviceBatteryVoltage")
        # Only Li-ion devices report > 2.5 V; AA/AAA voltages are not mapped.
        if data.battery_voltage > 2.5:
            pct = (data.battery_voltage - LIION_EMPTY) / (LIION_FULL - LIION_EMPTY)
            data.battery_level = round(min(max(pct, 0.0), 1.0) * 100)
        data.tube_time = c.request_float("GET tubeTime")
        data.clock_offset = round(c.request_float("GET deviceTime") - time.time())
        try:
            tz = c.request_float("GET deviceTimeZone")
        except RadProCommandError:
            pass
        else:
            sign = "+" if tz >= 0 else "-"
            minutes = round(abs(tz) * 60)
            data.time_zone = f"UTC{sign}{minutes // 60:02d}:{minutes % 60:02d}"
            data.time_zone_hours = tz
        for key in self.supported_extra:
            try:
                data.extra[key] = c.request_float(OPTIONAL_COMMANDS[key])
            except RadProCommandError:
                pass

        # Average rate from the pulse counter (recommended by the protocol doc).
        if self._last_pulses is not None and self._last_time is not None:
            minutes = (now - self._last_time) / 60
            delta = (data.pulse_count - self._last_pulses) % PULSE_COUNT_WRAP
            if minutes > 0 and delta <= PULSE_COUNT_WRAP // 2:
                data.count_rate = round(delta / minutes, 2)
                # 95 % interval, the same formula Rad Pro shows on screen.
                if delta > 0:
                    data.count_rate_precision = round(
                        confidence_interval(delta) * 100, 1
                    )
        if data.count_rate is None:
            data.count_rate = data.instant_count_rate

        mode, pulses = detect_instant_window(data.instant_count_rate, self._instant_mode)
        self._instant_mode = data.instant_mode = mode
        if pulses:
            data.instant_precision = round(confidence_interval(pulses) * 100, 1)
        self._last_pulses, self._last_time = data.pulse_count, now

        if data.sensitivity:
            data.dose_rate = round(data.count_rate / data.sensitivity, 4)
            data.instant_dose_rate = round(
                data.instant_count_rate / data.sensitivity, 4
            )
            baseline, tube_baseline = self.dose_baseline, self.dose_baseline_tube_time
            if data.pulse_count < baseline or (data.tube_time or 0) < tube_baseline:
                # Tube counters were set back on the device: count from zero.
                baseline, tube_baseline = 0, 0
            pulses = data.pulse_count - baseline
            data.accumulated_dose = round(pulses / data.sensitivity / 60, 3)
            # Average over the tube's running time since the reset - the same
            # as Rad Pro's average rate (pulses / time since the average started).
            seconds = (data.tube_time or 0) - tube_baseline
            if seconds > 0:
                data.average_count_rate = round(pulses / seconds * 60, 3)
                data.average_dose_rate = round(
                    data.average_count_rate / data.sensitivity, 4
                )
                if pulses > 0:
                    data.average_precision = round(
                        confidence_interval(pulses) * 100, 1
                    )
        return data

    async def async_sync_clock(self) -> None:
        """Set the device clock to the current time."""

        hours = self.ha_utc_offset_hours()

        def _sync() -> None:
            # Time zone first, so the display is right as soon as the time is set.
            try:
                self.client.request(f"SET deviceTimeZone {hours:g}")  # 5.75, not 5.8
            except RadProCommandError:
                _LOGGER.debug("Device does not support SET deviceTimeZone")
            self.client.request(f"SET deviceTime {int(time.time())}")

        try:
            await self.hass.async_add_executor_job(_sync)
        except RadProError as err:
            raise UpdateFailed(f"Clock sync failed: {err}") from err
        await self.async_request_refresh()
