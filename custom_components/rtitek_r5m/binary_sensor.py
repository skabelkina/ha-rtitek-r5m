"""Binary sensor platform for Rti-Tek R5M relay output and sensor faults."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory

from .device import R5mDevice
from .entity import R5mEntity, R5mEntityDescription

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import R5mConfigEntry

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class R5mBinarySensorEntityDescription(
    BinarySensorEntityDescription, R5mEntityDescription
):
    """Describe an R5M binary sensor backed by relay or error flags."""

    is_on_fn: Callable[[R5mDevice], bool | None]


BINARY_SENSOR_DESCRIPTIONS: tuple[R5mBinarySensorEntityDescription, ...] = (
    R5mBinarySensorEntityDescription(
        key="heating",
        translation_key="heating",
        is_on_fn=lambda d: d.heating_active,
    ),
    R5mBinarySensorEntityDescription(
        key="built_in_sensor_error",
        translation_key="built_in_sensor_error",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda d: d.built_in_sensor_error,
    ),
    R5mBinarySensorEntityDescription(
        key="floor_sensor_error",
        translation_key="floor_sensor_error",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda d: d.floor_sensor_error,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: R5mConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Rti-Tek R5M binary sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        R5mBinarySensor(coordinator, description)
        for description in BINARY_SENSOR_DESCRIPTIONS
    )


class R5mBinarySensor(R5mEntity, BinarySensorEntity):
    """Representation of an R5M relay status or sensor fault flag."""

    entity_description: R5mBinarySensorEntityDescription

    @property
    def is_on(self) -> bool | None:
        """Return the current boolean state."""
        return self.entity_description.is_on_fn(self.coordinator.device)
