"""Counting statistics, matching Rad Pro's firmware."""

from __future__ import annotations

import math

# Rad Pro instantaneous-rate averaging (platform.io/src/measurements/instantaneous.c)
FAST_TARGET = 20  # pulses, "Adaptive fast"
PRECISION_TARGET = 100  # pulses, "Adaptive precision"
FIXED_WINDOW = 60  # seconds, "1 minute"

MODE_FAST = "adaptive_fast"
MODE_PRECISION = "adaptive_precision"
MODE_MINUTE = "1_minute"


def confidence_interval(n: int) -> float:
    """95 % confidence interval of a rate from n pulses, as a fraction.

    Same as getConfidenceInterval() in Rad Pro (platform.io/src/system/cmath.c):
    normal approximation plus a first-order correction for small n.
    """
    if n <= 1:
        return 2.6888794
    if n == 2:
        return 1.7858216
    return 1.959964 / math.sqrt(n) + 0.92095147 / (0.34074598 + n)


def _whole_seconds(window: float, cpm: float) -> bool:
    """True if `window` is a whole number of seconds, given 3-decimal cpm."""
    tolerance = window * 0.0006 / cpm + 0.002
    return window >= 1 and abs(window - round(window)) <= tolerance


def detect_instant_window(cpm: float, previous: str | None) -> tuple[str | None, int | None]:
    """Infer the device's averaging mode and pulse count from its rate.

    Adaptive windows hold (target - 1) pulses over a whole number of seconds,
    so (target - 1) * 60 / cpm is an integer; with 1-minute averaging the rate
    in cpm equals the pulse count. Returns (mode, pulses) or (previous, None).
    """
    if cpm <= 0:
        return previous, None
    candidates = [MODE_FAST, MODE_PRECISION, MODE_MINUTE]
    if previous in candidates:
        # Some rates fit two modes (e.g. 30 cpm); prefer the one seen before.
        candidates.remove(previous)
        candidates.insert(0, previous)
    for mode in candidates:
        if mode == MODE_MINUTE:
            if abs(cpm - round(cpm)) < 0.0006:
                return mode, round(cpm)
            continue
        target = FAST_TARGET if mode == MODE_FAST else PRECISION_TARGET
        if _whole_seconds((target - 1) * 60 / cpm, cpm):
            return mode, target - 1
    # Window shorter than the target (just after a rate change, or very low
    # rates): pulses unknown - assume the last detected mode.
    if previous == MODE_PRECISION:
        return previous, PRECISION_TARGET - 1
    if previous == MODE_MINUTE:
        return previous, max(1, round(cpm))
    return previous, FAST_TARGET - 1 if previous == MODE_FAST else None
