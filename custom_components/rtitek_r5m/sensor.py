"""Sensor platform for Rti-Tek R5M thermostats."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTemperature

from .device import R5mDevice
from .entity import R5mEntity, R5mEntityDescription

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import R5mConfigEntry

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class R5mSensorEntityDescription(SensorEntityDescription, R5mEntityDescription):
    """Describe a temperature sensor backed by an R5M thermostat register."""

    value_fn: Callable[[R5mDevice], float | None]


SENSOR_DESCRIPTIONS: tuple[R5mSensorEntityDescription, ...] = (
    R5mSensorEntityDescription(
        key="floor_temperature",
        translation_key="floor_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda d: d.thermostat.floor_temperature,
    ),
    R5mSensorEntityDescription(
        key="min_temperature",
        translation_key="min_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        suggested_display_precision=1,
        value_fn=lambda d: d.thermostat.min_temperature,
    ),
    R5mSensorEntityDescription(
        key="max_temperature",
        translation_key="max_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        suggested_display_precision=1,
        value_fn=lambda d: d.thermostat.max_temperature,
    ),
    R5mSensorEntityDescription(
        key="frost_protection_temperature",
        translation_key="frost_protection_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        suggested_display_precision=1,
        value_fn=lambda d: d.thermostat.frost_protection_temperature,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: R5mConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Rti-Tek R5M sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        R5mSensor(coordinator, description) for description in SENSOR_DESCRIPTIONS
    )


class R5mSensor(R5mEntity, SensorEntity):
    """Representation of an R5M temperature sensor."""

    entity_description: R5mSensorEntityDescription

    @property
    def native_value(self) -> float | None:
        """Return the current temperature reading."""
        return self.entity_description.value_fn(self.coordinator.device)
