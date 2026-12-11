"""Buttons for Rad Pro."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import UpdateFailed

from .const import DOMAIN
from .coordinator import RadProClearRefused, RadProConfigEntry, RadProCoordinator
from .entity import RadProEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RadProConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add buttons for a config entry."""
    async_add_entities(
        [
            RadProSyncClockButton(entry.runtime_data),
            RadProImportDatalogButton(entry.runtime_data),
            RadProClearDatalogButton(entry.runtime_data),
            RadProResetDoseButton(entry.runtime_data),
        ]
    )


class RadProSyncClockButton(RadProEntity, ButtonEntity):
    """Set the device clock to Home Assistant's time."""

    _attr_translation_key = "sync_clock"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: RadProCoordinator) -> None:
        super().__init__(coordinator, "button", "sync_clock")

    async def async_press(self) -> None:
        try:
            await self.coordinator.async_sync_clock()
        except UpdateFailed as err:
            raise HomeAssistantError(str(err)) from err


class RadProImportDatalogButton(RadProEntity, ButtonEntity):
    """Import new records of the on-device data log into statistics."""

    _attr_translation_key = "import_datalog"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: RadProCoordinator) -> None:
        super().__init__(coordinator, "button", "import_datalog")

    async def async_press(self) -> None:
        try:
            await self.coordinator.async_import_datalog()
        except Exception as err:
            raise HomeAssistantError(f"Data log import failed: {err}") from err


class RadProClearDatalogButton(RadProEntity, ButtonEntity):
    """Import the data log, then erase it on the device (disabled by default)."""

    _attr_translation_key = "clear_datalog"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: RadProCoordinator) -> None:
        super().__init__(coordinator, "button", "clear_datalog")

    async def async_press(self) -> None:
        try:
            await self.coordinator.async_clear_datalog()
        except RadProClearRefused as err:
            ready = dt_util.as_local(dt_util.utc_from_timestamp(err.ready_at))
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="clear_too_early",
                translation_placeholders={"time": ready.strftime("%H:%M")},
            ) from err
        except Exception as err:
            raise HomeAssistantError(f"Data log not erased: {err}") from err


class RadProResetDoseButton(RadProEntity, ButtonEntity):
    """Start the accumulated dose from zero (Home Assistant side only)."""

    _attr_translation_key = "reset_dose"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: RadProCoordinator) -> None:
        super().__init__(coordinator, "button", "reset_dose")

    async def async_press(self) -> None:
        try:
            await self.coordinator.async_reset_dose()
        except UpdateFailed as err:
            raise HomeAssistantError(str(err)) from err
