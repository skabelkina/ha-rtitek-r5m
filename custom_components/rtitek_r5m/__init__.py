"""The Rti-Tek R5M integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.modbus import async_get_unit
from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryError, HomeAssistantError
from homeassistant.helpers import config_validation as cv

from .config_flow import connection_params
from .const import CONF_UNIT_ID, DOMAIN
from .coordinator import R5mConfigEntry, R5mDataUpdateCoordinator
from .device import R5mDevice

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CLIMATE,
    Platform.SELECT,
    Platform.SENSOR,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup_entry(hass: HomeAssistant, entry: R5mConfigEntry) -> bool:
    """Set up Rti-Tek R5M from a config entry."""
    try:
        unit = async_get_unit(
            hass,
            entry,
            connection_params(entry.data),
            entry.data[CONF_UNIT_ID],
        )
    except HomeAssistantError as err:
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key="connection_conflict",
            translation_placeholders={"error": str(err) or type(err).__name__},
        ) from err

    device = R5mDevice(unit)
    coordinator = R5mDataUpdateCoordinator(hass, entry, device)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: R5mConfigEntry) -> bool:
    """Unload an Rti-Tek R5M config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
