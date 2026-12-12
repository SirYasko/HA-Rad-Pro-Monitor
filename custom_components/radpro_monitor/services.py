"""Actions of the Rad Pro integration."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.update_coordinator import UpdateFailed

from .api import RadProError
from .const import DOMAIN
from .coordinator import RadProCoordinator

ATTR_DEVICE_ID = "device_id"
ATTR_LENGTH = "length"
ATTR_PULSE_COUNT = "pulse_count"
ATTR_TUBE_TIME = "tube_time"

SCHEMA_SET_TUBE_COUNTERS = vol.All(
    vol.Schema(
        {
            vol.Optional(ATTR_DEVICE_ID): cv.string,
            vol.Optional(ATTR_PULSE_COUNT): vol.All(
                vol.Coerce(int), vol.Range(min=0, max=2**32 - 1)
            ),
            # Hours in the UI, seconds on the device.
            vol.Optional(ATTR_TUBE_TIME): vol.All(
                vol.Coerce(float), vol.Range(min=0, max=1_000_000)
            ),
        }
    ),
    cv.has_at_least_one_key(ATTR_PULSE_COUNT, ATTR_TUBE_TIME),
)

SCHEMA_GET_RANDOM = vol.Schema(
    {
        vol.Optional(ATTR_DEVICE_ID): cv.string,
        vol.Optional(ATTR_LENGTH, default=16): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=64)
        ),
    }
)


def _coordinator(hass: HomeAssistant, device_id: str | None) -> RadProCoordinator:
    entries = [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.state is ConfigEntryState.LOADED
    ]
    if device_id:
        device = dr.async_get(hass).async_get(device_id)
        entries = [e for e in entries if device and e.entry_id in device.config_entries]
    if not device_id and not entries:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="no_device_loaded"
        )
    if len(entries) != 1:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="device_required" if not device_id else "device_not_found",
        )
    return entries[0].runtime_data


async def _get_random(call: ServiceCall) -> ServiceResponse:
    coordinator = _coordinator(call.hass, call.data.get(ATTR_DEVICE_ID))
    length = call.data[ATTR_LENGTH]
    try:
        data = await coordinator.async_random_bytes(length)
    except UpdateFailed as err:
        raise HomeAssistantError(f"Rad Pro: {err}") from err
    if len(data) < length:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="not_enough_random"
        )
    return {
        "hex": data.hex(),
        "bytes": list(data),
        "integer": int.from_bytes(data, "big"),
    }


async def _set_tube_counters(call: ServiceCall) -> None:
    coordinator = _coordinator(call.hass, call.data.get(ATTR_DEVICE_ID))
    hours = call.data.get(ATTR_TUBE_TIME)
    try:
        await coordinator.async_set_tube_counters(
            call.data.get(ATTR_PULSE_COUNT),
            None if hours is None else round(hours * 3600),
        )
    except RadProError as err:
        raise HomeAssistantError(f"Rad Pro: {err}") from err


def async_setup_services(hass: HomeAssistant) -> None:
    """Register actions (once, independent of config entries)."""
    hass.services.async_register(
        DOMAIN,
        "get_random",
        _get_random,
        schema=SCHEMA_GET_RANDOM,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "set_tube_counters",
        _set_tube_counters,
        schema=SCHEMA_SET_TUBE_COUNTERS,
    )
