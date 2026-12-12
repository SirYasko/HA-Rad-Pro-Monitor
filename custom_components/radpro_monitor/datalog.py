"""Import the counter's on-device data log into Home Assistant statistics.

Rad Pro logs (time, tubePulseCount) to flash even when the counter is not
connected. After (re)connecting we read the new records and fill the hourly
long-term statistics (mean/min/max) of the count rate and dose rate sensors -
but only for hours in which Home Assistant recorded nothing itself.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import logging
import math
import time
from typing import TYPE_CHECKING

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import StatisticData
from homeassistant.components.recorder.statistics import (
    async_import_statistics,
    get_metadata,
    statistics_during_period,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store

from .const import DOMAIN, PULSE_COUNT_WRAP

if TYPE_CHECKING:
    from .coordinator import RadProCoordinator

_LOGGER = logging.getLogger(__name__)

HOUR = 3600
MIN_COVERAGE = 600  # seconds of log data needed for an hour to be imported
MAX_GAP = 2 * HOUR  # longer gaps between records are not interpolated
DOWNLOAD_TIMEOUT = 180  # seconds


@dataclass
class _Hour:
    pulses: float = 0.0
    seconds: float = 0.0
    min_cpm: float = math.inf
    max_cpm: float = 0.0


def parse_datalog(raw: str) -> tuple[list[list[tuple[int, int]]], bool]:
    """Return logging sessions as lists of (unix time, pulse count).

    The flag is False when the device stopped the download with ERROR: the
    records after that point are missing.
    """
    records = raw.split(";")
    if not records or not records[0]:
        return [], True
    fields = records[0].split(",")
    try:
        t_idx, p_idx = fields.index("time"), fields.index("tubePulseCount")
    except ValueError:
        _LOGGER.warning("Unknown data log format: %s", records[0])
        return [], True
    sessions: list[list[tuple[int, int]]] = [[]]
    complete = True
    for rec in records[1:]:
        if rec == "":
            if sessions[-1]:
                sessions.append([])
            continue
        if rec == "ERROR":
            _LOGGER.warning("Data log download was interrupted by the device")
            complete = False
            break
        parts = rec.split(",")
        try:
            sessions[-1].append((int(parts[t_idx]), int(parts[p_idx])))
        except (IndexError, ValueError):
            continue
    return [s for s in sessions if len(s) > 1], complete


def bucket_hours(sessions: list[list[tuple[int, int]]]) -> dict[int, _Hour]:
    """Spread pulses of each logging interval over the hours it covers."""
    hours: dict[int, _Hour] = defaultdict(_Hour)
    for session in sessions:
        steps = sorted(b[0] - a[0] for a, b in zip(session, session[1:]))
        # Regular logging interval of this session; longer steps are clock
        # changes (e.g. after syncing the clock) or pauses, not measurements.
        limit = min(MAX_GAP, steps[len(steps) // 2] * 1.5 + 5)
        for (t0, p0), (t1, p1) in zip(session, session[1:]):
            dt = t1 - t0
            if dt <= 0 or dt > limit:
                continue
            pulses = (p1 - p0) % PULSE_COUNT_WRAP
            if pulses > PULSE_COUNT_WRAP // 2:
                continue  # counter was set back (SET tubePulseCount), not a wrap
            cpm = pulses / dt * 60
            t = t0
            while t < t1:
                start = t - t % HOUR
                end = min(t1, start + HOUR)
                part = end - t
                h = hours[start]
                h.pulses += pulses * part / dt
                h.seconds += part
                h.min_cpm = min(h.min_cpm, cpm)
                h.max_cpm = max(h.max_cpm, cpm)
                t = end
    return hours


async def async_import_datalog(
    hass: HomeAssistant, coordinator: RadProCoordinator
) -> int:
    """Download new log records and import missing hours.

    Returns the number of hours imported, or -1 when it must be retried later.
    """
    ident = coordinator.identity
    assert ident is not None
    store: Store[dict] = Store(hass, 1, f"{DOMAIN}.{ident.device_id}")
    saved = await store.async_load() or {}
    since = int(saved.get("imported_until", 0))

    raw = await hass.async_add_executor_job(
        coordinator.client.request_long, f"GET datalog {since}", DOWNLOAD_TIMEOUT
    )
    sessions, downloaded = parse_datalog(raw)
    n_records = sum(len(s) for s in sessions)

    # Leave the current and the previous hour to the recorder.
    now = int(time.time())
    cutoff = now - now % HOUR - HOUR
    hours = {
        start: h
        for start, h in bucket_hours(sessions).items()
        if start + HOUR <= cutoff and h.seconds >= MIN_COVERAGE
    }

    sensitivity = coordinator.data.sensitivity if coordinator.data else None
    # An interrupted download: import what arrived, but keep the mark where it
    # was, so the missing records are downloaded again on the next try.
    imported, complete = 0, downloaded
    if hours:
        if sensitivity:
            imported, stats_ready = await _async_import(
                hass, coordinator, hours, sensitivity
            )
            complete = complete and stats_ready
        else:
            complete = False

    if complete:
        await store.async_save({"imported_until": max(since, cutoff)})
    _LOGGER.info(
        "%s data log: %d records in %d session(s) since %s, %d hour(s) imported",
        coordinator.config_entry.title,
        n_records,
        len(sessions),
        datetime.fromtimestamp(since, UTC).isoformat() if since else "the start",
        imported,
    )
    if not complete:
        _LOGGER.info(
            "%s: data log import not complete (download interrupted or "
            "statistics not created yet) – will retry",
            coordinator.config_entry.title,
        )
        return -1
    return imported


async def _async_import(
    hass: HomeAssistant,
    coordinator: RadProCoordinator,
    hours: dict[int, _Hour],
    sensitivity: float,
) -> tuple[int, bool]:
    """Import missing hours; returns (hours imported, all sensors handled)."""
    ident = coordinator.identity
    assert ident is not None
    registry = er.async_get(hass)
    targets = {}
    for key, scale in (("count_rate", 1.0), ("dose_rate", 1 / sensitivity)):
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{ident.device_id}_{key}"
        )
        if entity_id:
            targets[entity_id] = scale

    recorder = get_instance(hass)
    metadata = await recorder.async_add_executor_job(
        lambda: get_metadata(hass, statistic_ids=set(targets))
    )
    first = datetime.fromtimestamp(min(hours), UTC)
    last = datetime.fromtimestamp(max(hours) + HOUR, UTC)
    existing = await recorder.async_add_executor_job(
        statistics_during_period,
        hass, first, last, set(targets), "hour", None, {"mean"},
    )

    imported = 0
    complete = len(targets) == 2
    for entity_id, scale in targets.items():
        if entity_id not in metadata:
            # The recorder has not created statistics for this sensor yet.
            complete = False
            continue
        meta = dict(metadata[entity_id][1])
        have = {int(row["start"]) for row in existing.get(entity_id, [])}
        rows: list[StatisticData] = []
        for start, h in sorted(hours.items()):
            if start in have:
                continue
            mean = h.pulses / h.seconds * 60
            rows.append(
                StatisticData(
                    start=datetime.fromtimestamp(start, UTC),
                    mean=round(mean * scale, 5),
                    min=round(h.min_cpm * scale, 5),
                    max=round(h.max_cpm * scale, 5),
                )
            )
        if rows:
            async_import_statistics(hass, meta, rows)  # type: ignore[arg-type]
            imported = max(imported, len(rows))
    return imported, complete
