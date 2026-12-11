"""Constants for the Rad Pro integration."""

from datetime import timedelta

DOMAIN = "radpro_monitor"

CONF_SCAN_INTERVAL = "scan_interval"
CONF_AUTO_CLOCK_SYNC = "auto_clock_sync"
CONF_DOSE_BASELINE = "dose_baseline"  # tube pulse count at the last dose reset
CONF_DOSE_RESET_AT = "dose_reset_at"  # ISO time of the last dose reset
CONF_DOSE_BASELINE_TUBE_TIME = "dose_baseline_tube_time"  # tube seconds at reset
DEFAULT_AUTO_CLOCK_SYNC = True
CLOCK_TOLERANCE = 5  # seconds
CLOCK_CHECK_EVERY = 24 * 3600  # seconds
DEFAULT_SCAN_INTERVAL = 60  # seconds
MIN_SCAN_INTERVAL = 5
MAX_SCAN_INTERVAL = 3600

BAUDRATE = 115200
TIMEOUT = 2.0  # seconds per request

PULSE_COUNT_WRAP = 2**32

UNIT_CPM = "cpm"
UNIT_CPS = "cps"
UNIT_USV_H = "µSv/h"
UNIT_USV = "µSv"
UNIT_SENSITIVITY = "cpm/(µSv/h)"


def scan_interval(seconds: int) -> timedelta:
    """Return the polling interval as a timedelta."""
    return timedelta(seconds=seconds)
