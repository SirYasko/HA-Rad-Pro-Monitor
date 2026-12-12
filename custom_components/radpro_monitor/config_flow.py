"""Config flow for Rad Pro."""

from __future__ import annotations

from typing import Any

import serial.tools.list_ports
import voluptuous as vol

from homeassistant.components import usb
from homeassistant.config_entries import (
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)
from homeassistant.helpers.service_info.usb import UsbServiceInfo

from .api import RadProClient, RadProError, RadProIdentity
from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)


def _identify(port: str) -> RadProIdentity:
    client = RadProClient(port)
    try:
        return client.identify()
    finally:
        client.close()


def _list_ports(in_use: set[str]) -> dict[str, str]:
    """Return {stable path: label} of serial ports not used by other integrations."""
    ports: dict[str, str] = {}
    for p in serial.tools.list_ports.comports():
        path = usb.get_serial_by_id(p.device)
        if path in in_use or p.device in in_use:
            continue
        label = p.description or p.device
        if p.manufacturer and p.manufacturer not in label:
            label = f"{label} – {p.manufacturer}"
        ports[path] = f"{label} ({p.device})"
    return ports


class RadProConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Rad Pro."""

    VERSION = 1

    def __init__(self) -> None:
        self._port: str | None = None
        self._identity: RadProIdentity | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> RadProOptionsFlow:
        return RadProOptionsFlow()

    async def _async_probe(self, port: str) -> RadProIdentity:
        return await self.hass.async_add_executor_job(_identify, port)

    async def async_step_usb(self, discovery_info: UsbServiceInfo) -> ConfigFlowResult:
        """Handle a Rad Pro plugged in over USB."""
        port = await self.hass.async_add_executor_job(
            usb.get_serial_by_id, discovery_info.device
        )
        # A counter that is already set up: do not open its port a second time
        # while the running integration is talking to it. If its entry is
        # waiting for the device (unplugged at start), start it right away
        # instead of at the next retry, which can be up to 10 minutes away.
        for entry in self._async_current_entries(include_ignore=False):
            if entry.data.get(CONF_PORT) == port:
                if entry.state is ConfigEntryState.SETUP_RETRY:
                    self.hass.config_entries.async_schedule_reload(entry.entry_id)
                return self.async_abort(reason="already_configured")
        try:
            identity = await self._async_probe(port)
        except RadProError:
            return self.async_abort(reason="cannot_connect")
        await self.async_set_unique_id(identity.device_id)
        self._abort_if_unique_id_configured(updates={CONF_PORT: port})
        self._port, self._identity = port, identity
        self.context["title_placeholders"] = {"name": identity.name}
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm a discovered device."""
        assert self._identity is not None and self._port is not None
        if user_input is not None:
            return self._create_entry()
        self._set_confirm_only()
        return self.async_show_form(
            step_id="confirm",
            description_placeholders={
                "hardware": self._identity.hardware,
                "firmware": self._identity.software,
                "port": self._port,
            },
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick a serial port manually."""
        errors: dict[str, str] = {}
        if user_input is not None:
            port = user_input[CONF_PORT]
            try:
                identity = await self._async_probe(port)
            except RadProError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(identity.device_id)
                self._abort_if_unique_id_configured(updates={CONF_PORT: port})
                self._port, self._identity = port, identity
                return self._create_entry()

        ports = await self.hass.async_add_executor_job(
            _list_ports, self._ports_in_use()
        )
        # Rad Pro devices first.
        options = sorted(
            ports.items(), key=lambda kv: "rad" not in (kv[0] + kv[1]).lower()
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_PORT): SelectSelector(
                    SelectSelectorConfig(
                        options=[{"value": k, "label": v} for k, v in options],
                        mode=SelectSelectorMode.DROPDOWN,
                        custom_value=True,
                    )
                )
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    def _ports_in_use(self) -> set[str]:
        """Serial paths found in the data of other config entries (e.g. ZHA)."""
        found: set[str] = set()

        def walk(value: Any) -> None:
            if isinstance(value, str) and value.startswith("/dev/"):
                found.add(value)
            elif isinstance(value, dict):
                for v in value.values():
                    walk(v)
            elif isinstance(value, (list, tuple)):
                for v in value:
                    walk(v)

        for entry in self.hass.config_entries.async_entries():
            if entry.domain != DOMAIN:
                walk(dict(entry.data))
        return found

    def _create_entry(self) -> ConfigFlowResult:
        assert self._identity is not None
        return self.async_create_entry(
            title=self._identity.name,
            data={CONF_PORT: self._port},
        )


class RadProOptionsFlow(OptionsFlowWithReload):
    """Polling interval."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                data={
                    **self.config_entry.options,
                    CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                }
            )
        current = self.config_entry.options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_INTERVAL, default=current): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL,
                        max=MAX_SCAN_INTERVAL,
                        step=1,
                        unit_of_measurement="s",
                        mode=NumberSelectorMode.BOX,
                    )
                )
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
