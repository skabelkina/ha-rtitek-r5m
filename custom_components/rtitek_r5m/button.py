"""Button platform for Rti-Tek R5M thermostat commands."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.util import dt as dt_util

from .device import R5mDevice
from .entity import R5mEntity, R5mEntityDescription

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import R5mConfigEntry

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class R5mButtonEntityDescription(ButtonEntityDescription, R5mEntityDescription):
    """Describe an R5M command button."""

    press_fn: Callable[[R5mDevice], Awaitable[None]]


BUTTON_DESCRIPTIONS: tuple[R5mButtonEntityDescription, ...] = (
    R5mButtonEntityDescription(
        key="sync_time",
        translation_key="sync_time",
        entity_category=EntityCategory.CONFIG,
        press_fn=lambda d: d.async_sync_time(dt_util.now()),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: R5mConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Rti-Tek R5M command buttons."""
    coordinator = entry.runtime_data
    async_add_entities(
        R5mButton(coordinator, description) for description in BUTTON_DESCRIPTIONS
    )


class R5mButton(R5mEntity, ButtonEntity):
    """Execute a Modbus command on an R5M thermostat."""

    entity_description: R5mButtonEntityDescription

    async def async_press(self) -> None:
        """Send the command to the thermostat."""
        await self._async_write(
            self.entity_description.press_fn(self.coordinator.device),
            refresh=False,
        )
