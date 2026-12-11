"""The Rad Pro integration: Geiger counters running Rad Pro firmware over USB."""

from __future__ import annotations

import logging

from homeassistant.const import CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.typing import ConfigType

from .api import RadProClient
from .const import DOMAIN
from .coordinator import RadProConfigEntry, RadProCoordinator
from .services import async_setup_services

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
]

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the integration's actions."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: RadProConfigEntry) -> bool:
    """Set up Rad Pro from a config entry."""
    client = RadProClient(entry.data[CONF_PORT])
    coordinator = RadProCoordinator(hass, entry, client)
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        await hass.async_add_executor_job(client.close)
        raise
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _log_entities(hass, entry, coordinator)
    return True


def _log_entities(
    hass: HomeAssistant, entry: RadProConfigEntry, coordinator: RadProCoordinator
) -> None:
    """Log the device and every entity it provides (like an app log)."""
    ident = coordinator.identity
    assert ident is not None
    entries = sorted(
        er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id),
        key=lambda e: (e.entity_category is not None, e.entity_id),
    )
    lines = [
        f"  {e.entity_id:<55} "
        f"{f'({e.entity_category.value}) ' if e.entity_category else ''}"
        f"{'(disabled)' if e.disabled_by else ''}"
        for e in entries
    ]
    _LOGGER.info(
        "%s – %s, %s, tube %s, port %s – %d entities:\n%s",
        entry.title,
        ident.hardware,
        ident.software,
        coordinator.tube_type,
        entry.data[CONF_PORT],
        len(entries),
        "\n".join(line.rstrip() for line in lines),
    )


async def async_unload_entry(hass: HomeAssistant, entry: RadProConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await hass.async_add_executor_job(entry.runtime_data.client.close)
    return unloaded

