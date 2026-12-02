"""Select platform for Rti-Tek R5M thermostat configuration enums."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import IntEnum
from typing import TYPE_CHECKING

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.exceptions import ServiceValidationError

from .const import DOMAIN
from .device import R5mDevice
from .entity import R5mEntity, R5mEntityDescription
from .protocol import LockStatus, WeeklyProgramMode

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import R5mConfigEntry

PARALLEL_UPDATES = 1

_LOCK_STATUS_OPTIONS: dict[str, LockStatus] = {
    "unlocked": LockStatus.UNLOCKED,
    "locked": LockStatus.LOCKED,
    "remotely_locked": LockStatus.REMOTELY_LOCKED,
}

_WEEKLY_PROGRAM_OPTIONS: dict[str, WeeklyProgramMode] = {
    "5_2": WeeklyProgramMode.FIVE_TWO,
    "6_1": WeeklyProgramMode.SIX_ONE,
    "7_0": WeeklyProgramMode.SEVEN_ZERO,
}


@dataclass(frozen=True, kw_only=True)
class R5mSelectEntityDescription(SelectEntityDescription, R5mEntityDescription):
    """Describe an R5M select entity backed by an ``IntEnum`` holding register."""

    field: str
    option_to_value: Mapping[str, IntEnum]
    value_to_option: Mapping[IntEnum, str]
    value_fn: Callable[[R5mDevice], IntEnum | None]


SELECT_DESCRIPTIONS: tuple[R5mSelectEntityDescription, ...] = (
    R5mSelectEntityDescription(
        key="weekly_program_mode",
        translation_key="weekly_program_mode",
        entity_category=EntityCategory.CONFIG,
        options=list(_WEEKLY_PROGRAM_OPTIONS),
        field="weekly_program_mode",
        option_to_value=_WEEKLY_PROGRAM_OPTIONS,
        value_to_option={v: k for k, v in _WEEKLY_PROGRAM_OPTIONS.items()},
        value_fn=lambda d: d.thermostat.weekly_program_mode,
    ),
    R5mSelectEntityDescription(
        key="lock_status",
        translation_key="lock_status",
        entity_category=EntityCategory.CONFIG,
        options=list(_LOCK_STATUS_OPTIONS),
        field="lock_status",
        option_to_value=_LOCK_STATUS_OPTIONS,
        value_to_option={v: k for k, v in _LOCK_STATUS_OPTIONS.items()},
        value_fn=lambda d: d.thermostat.lock_status,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: R5mConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Rti-Tek R5M select entities."""
    coordinator = entry.runtime_data
    async_add_entities(
        R5mSelect(coordinator, description) for description in SELECT_DESCRIPTIONS
    )


class R5mSelect(R5mEntity, SelectEntity):
    """Representation of a writable R5M enum configuration register."""

    entity_description: R5mSelectEntityDescription

    @property
    def current_option(self) -> str | None:
        """Return the currently active option."""
        value = self.entity_description.value_fn(self.coordinator.device)
        if value is None:
            return None
        return self.entity_description.value_to_option.get(value)

    async def async_select_option(self, option: str) -> None:
        """Write the selected option to the thermostat."""
        if (value := self.entity_description.option_to_value.get(option)) is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_option",
                translation_placeholders={"option": option},
            )
        await self._async_write(
            self.coordinator.device.thermostat.write(
                self.entity_description.field, value
            )
        )
