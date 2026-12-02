"""Base entity class for Rti-Tek R5M thermostats."""

from __future__ import annotations

from collections.abc import Awaitable
from dataclasses import dataclass

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from modbus_connection import ModbusError

from .const import DOMAIN
from .coordinator import R5mDataUpdateCoordinator


@dataclass(frozen=True, kw_only=True)
class R5mEntityDescription(EntityDescription):
    """Describe an Rti-Tek R5M entity."""


class R5mEntity(CoordinatorEntity[R5mDataUpdateCoordinator]):
    """Shared base entity for all Rti-Tek R5M platforms."""

    _attr_has_entity_name = True
    entity_description: R5mEntityDescription

    def __init__(
        self,
        coordinator: R5mDataUpdateCoordinator,
        entity_description: R5mEntityDescription,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.entity_description = entity_description
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_{entity_description.key}"
        )
        self._attr_device_info = coordinator.device_info

    async def _async_write(
        self, action: Awaitable[None], *, refresh: bool = True
    ) -> None:
        """Run a Modbus write, translating errors and refreshing coordinator state."""
        try:
            await action
        except (ModbusError, ValueError) as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_failed",
                translation_placeholders={"error": str(err) or type(err).__name__},
            ) from err
        if refresh:
            await self.coordinator.async_refresh()
