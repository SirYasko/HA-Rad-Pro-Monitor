"""Binary sensors for Rad Pro."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import RadProConfigEntry, RadProCoordinator
from .entity import RadProEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RadProConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add binary sensors for a config entry."""
    async_add_entities([RadProConnectedSensor(entry.runtime_data)])


class RadProConnectedSensor(RadProEntity, BinarySensorEntity):
    """On while the counter answers over USB. Never unavailable itself."""

    _attr_translation_key = "connected"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator: RadProCoordinator) -> None:
        super().__init__(coordinator, "binary_sensor", "connected")

    @property
    def available(self) -> bool:
        return True

    @property
    def is_on(self) -> bool:
        return self.coordinator.last_update_success
