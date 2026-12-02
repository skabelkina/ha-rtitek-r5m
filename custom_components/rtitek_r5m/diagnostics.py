"""Diagnostics support for the Rti-Tek R5M integration."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_DEVICE, CONF_HOST
from modbus_connection import ModbusError

from .protocol import SupportedFeatures

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .coordinator import R5mConfigEntry

TO_REDACT = {CONF_HOST, CONF_DEVICE}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: R5mConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for an Rti-Tek R5M config entry, including raw register dump."""
    coordinator = entry.runtime_data
    device = coordinator.device
    raw = read_error = None
    try:
        raw = await device.async_read_raw()
    except ModbusError as err:
        read_error = str(err) or type(err).__name__

    features = [
        flag.name.lower()
        for flag in SupportedFeatures
        if flag.name and flag in device.features
    ]

    return async_redact_data(
        {
            "config_entry": dict(entry.data),
            "model": device.model,
            "supported_features": features,
            "connected": device.connected,
            "read_error": read_error,
            "raw": raw,
        },
        TO_REDACT,
    )
