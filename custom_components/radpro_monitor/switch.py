"""Switches for Rad Pro."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_AUTO_CLOCK_SYNC
from .coordinator import RadProConfigEntry, RadProCoordinator
from .entity import RadProEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RadProConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add switches for a config entry."""
    async_add_entities([RadProAutoClockSyncSwitch(entry.runtime_data)])


class RadProAutoClockSyncSwitch(RadProEntity, SwitchEntity):
    """Keep the counter's clock and time zone in sync with Home Assistant."""

    _attr_translation_key = "auto_clock_sync"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: RadProCoordinator) -> None:
        super().__init__(coordinator, "switch", "auto_clock_sync")

    @property
    def available(self) -> bool:
        return True  # a setting, usable while the counter is unplugged

    @property
    def is_on(self) -> bool:
        return self.coordinator.auto_clock_sync

    async def _async_set(self, value: bool) -> None:
        entry = self.coordinator.config_entry
        # Stored in the options; no reload needed, the coordinator reads it live.
        self.hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_AUTO_CLOCK_SYNC: value}
        )
        self.async_write_ha_state()
        if value:
            await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._async_set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._async_set(False)
