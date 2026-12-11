"""Base entity for Rad Pro."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.util import slugify
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import RadProCoordinator


class RadProEntity(CoordinatorEntity[RadProCoordinator]):
    """Common device info and naming."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: RadProCoordinator, platform: str, key: str) -> None:
        super().__init__(coordinator)
        ident = coordinator.identity
        assert ident is not None
        self._attr_unique_id = f"{ident.device_id}_{key}"
        # e.g. sensor.radpro_fnirsi_gc_01_0020_dose_rate – unique per counter.
        self.entity_id = f"{platform}.radpro_{slugify(ident.name)}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, ident.device_id)},
            name=coordinator.config_entry.title,
            manufacturer="Rad Pro",
            model=ident.hardware,
            sw_version=ident.firmware,
            serial_number=ident.device_id,
        )
