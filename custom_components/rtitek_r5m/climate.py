"""Climate platform for Rti-Tek R5M electric floor-heating thermostats."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    ClimateEntity,
    ClimateEntityDescription,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import callback
from homeassistant.exceptions import ServiceValidationError

from .const import DOMAIN
from .entity import R5mEntity, R5mEntityDescription
from .protocol import OperatingMode

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import R5mConfigEntry, R5mDataUpdateCoordinator

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class R5mClimateEntityDescription(ClimateEntityDescription, R5mEntityDescription):
    """Describe the primary R5M thermostat climate entity."""


CLIMATE_DESCRIPTION = R5mClimateEntityDescription(key="thermostat")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: R5mConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the R5M climate entity."""
    async_add_entities([R5mClimate(entry.runtime_data, CLIMATE_DESCRIPTION)])


class R5mClimate(R5mEntity, ClimateEntity):
    """Representation of an R5M electric floor-heating thermostat."""

    _attr_name = None
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes: ClassVar[list[HVACMode]] = [
        HVACMode.OFF,
        HVACMode.HEAT,
        HVACMode.AUTO,
    ]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(
        self,
        coordinator: R5mDataUpdateCoordinator,
        entity_description: R5mClimateEntityDescription,
    ) -> None:
        """Initialize the climate entity."""
        super().__init__(coordinator, entity_description)
        initial_op = coordinator.device.thermostat.operating_mode
        self._last_active_mode: HVACMode = (
            HVACMode.AUTO if initial_op is OperatingMode.AUTO else HVACMode.HEAT
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        """Track the latest active operating mode before writing updated state."""
        thermostat = self.coordinator.device.thermostat
        if thermostat.power:
            self._last_active_mode = (
                HVACMode.AUTO
                if thermostat.operating_mode is OperatingMode.AUTO
                else HVACMode.HEAT
            )
        super()._handle_coordinator_update()

    @property
    def min_temp(self) -> float:
        """Return the minimum target temperature configured on the thermostat."""
        return self.coordinator.device.min_temperature

    @property
    def max_temp(self) -> float:
        """Return the maximum target temperature configured on the thermostat."""
        return self.coordinator.device.max_temperature

    @property
    def target_temperature_step(self) -> float:
        """Return the temperature adjustment step reported by the thermostat."""
        return self.coordinator.device.temperature_step

    @property
    def native_current_temperature(self) -> float | None:
        """Return the measured floor temperature."""
        return self.coordinator.device.thermostat.floor_temperature

    @property
    def native_target_temperature(self) -> float | None:
        """Return the configured target temperature."""
        return self.coordinator.device.thermostat.target_temperature

    @property
    def hvac_mode(self) -> HVACMode | None:
        """Return ``OFF``, ``AUTO`` (weekly schedule), or ``HEAT`` (manual)."""
        thermostat = self.coordinator.device.thermostat
        if thermostat.power is None:
            return None
        if not thermostat.power:
            return HVACMode.OFF
        if thermostat.operating_mode is OperatingMode.AUTO:
            return HVACMode.AUTO
        return HVACMode.HEAT

    @property
    def hvac_action(self) -> HVACAction | None:
        """Return live operating action derived from power and relay state."""
        device = self.coordinator.device
        power = device.thermostat.power
        if power is None:
            return None
        if not power:
            return HVACAction.OFF
        if device.heating_active:
            return HVACAction.HEATING
        return HVACAction.IDLE

    def _validate_hvac_mode(self, hvac_mode: HVACMode | str) -> HVACMode:
        """Validate ``hvac_mode`` against supported modes and return its enum."""
        try:
            mode = HVACMode(hvac_mode)
        except ValueError:
            mode = None
        if mode is None or mode not in self._attr_hvac_modes:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_hvac_mode",
                translation_placeholders={"hvac_mode": str(hvac_mode)},
            )
        return mode

    def _snap_temperature(self, temperature: float) -> float:
        """Snap ``temperature`` to the device's step and validate bounds."""
        step = self.target_temperature_step
        snapped = round(round(float(temperature) / step) * step, 1)
        if not self.min_temp <= snapped <= self.max_temp:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="temperature_out_of_range",
                translation_placeholders={
                    "temperature": str(snapped),
                    "min_temp": str(self.min_temp),
                    "max_temp": str(self.max_temp),
                },
            )
        return snapped

    async def _async_apply_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Write power and operating-mode registers for ``hvac_mode``."""
        thermostat = self.coordinator.device.thermostat
        if hvac_mode is HVACMode.OFF:
            await thermostat.write("power", False)
            return

        self._last_active_mode = hvac_mode
        target_op = (
            OperatingMode.AUTO if hvac_mode is HVACMode.AUTO else OperatingMode.MANUAL
        )
        if thermostat.operating_mode is not target_op:
            await thermostat.write("operating_mode", target_op)
        if not thermostat.power:
            await thermostat.write("power", True)

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set power state and manual/auto operating mode."""
        mode = self._validate_hvac_mode(hvac_mode)
        await self._async_write(self._async_apply_hvac_mode(mode))

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Write a new target temperature snapped to the device's step."""
        mode = (
            self._validate_hvac_mode(raw_mode)
            if (raw_mode := kwargs.get(ATTR_HVAC_MODE)) is not None
            else None
        )
        snapped = (
            self._snap_temperature(temperature)
            if (temperature := kwargs.get(ATTR_TEMPERATURE)) is not None
            else None
        )
        if snapped is None and mode is None:
            return

        async def _apply() -> None:
            if mode is not None:
                await self._async_apply_hvac_mode(mode)
            if snapped is not None:
                await self.coordinator.device.thermostat.write(
                    "target_temperature", snapped
                )

        await self._async_write(_apply())

    async def async_turn_on(self) -> None:
        """Turn the thermostat on, restoring the last active mode."""
        await self.async_set_hvac_mode(self._last_active_mode)

    async def async_turn_off(self) -> None:
        """Turn the thermostat off."""
        await self.async_set_hvac_mode(HVACMode.OFF)
