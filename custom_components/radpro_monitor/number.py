"""Number entities for Rad Pro."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    scan_interval,
)
from .coordinator import RadProConfigEntry, RadProCoordinator
from .entity import RadProEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RadProConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add number entities for a config entry."""
    async_add_entities([RadProScanIntervalNumber(entry.runtime_data)])


class RadProScanIntervalNumber(RadProEntity, NumberEntity):
    """Polling interval, the same setting as in the integration options."""

    _attr_translation_key = "scan_interval"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = MIN_SCAN_INTERVAL
    _attr_native_max_value = MAX_SCAN_INTERVAL
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator: RadProCoordinator) -> None:
        super().__init__(coordinator, "number", "scan_interval")

    @property
    def available(self) -> bool:
        return True  # a setting, usable while the counter is unplugged

    @property
    def native_value(self) -> float:
        return self.coordinator.config_entry.options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
        )

    async def async_set_native_value(self, value: float) -> None:
        seconds = int(value)
        entry = self.coordinator.config_entry
        # Stored in the options (no reload) and applied to the running poller.
        self.hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_SCAN_INTERVAL: seconds}
        )
        self.coordinator.update_interval = scan_interval(seconds)
        self.async_write_ha_state()
        # Polls now and schedules the next poll with the new interval.
        await self.coordinator.async_request_refresh()
