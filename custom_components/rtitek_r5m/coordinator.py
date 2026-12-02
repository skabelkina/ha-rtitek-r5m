"""Data update coordinator for Rti-Tek R5M thermostats."""

from __future__ import annotations

from datetime import timedelta
from functools import cached_property
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from modbus_connection import ModbusError

from .const import DOMAIN, LOGGER, MANUFACTURER, SCAN_INTERVAL
from .device import R5mDevice

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

type R5mConfigEntry = ConfigEntry[R5mDataUpdateCoordinator]


class R5mDataUpdateCoordinator(DataUpdateCoordinator[None]):
    """Coordinate polling holding registers on an Rti-Tek R5M thermostat."""

    config_entry: R5mConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: R5mConfigEntry,
        device: R5mDevice,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=entry.title,
            update_interval=timedelta(seconds=SCAN_INTERVAL),
        )
        self.device = device

    @cached_property
    def device_info(self) -> dr.DeviceInfo:
        """Return device registry metadata keyed by the immutable config entry ID."""
        return dr.DeviceInfo(
            identifiers={(DOMAIN, self.config_entry.entry_id)},
            manufacturer=MANUFACTURER,
            model=self.device.model,
            name=self.config_entry.title,
        )

    async def _async_update_data(self) -> None:
        """Fetch the latest register state from the thermostat."""
        try:
            await self.device.async_update()
        except ModbusError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="modbus_error",
            ) from err
