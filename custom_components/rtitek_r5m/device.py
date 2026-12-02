"""Top-level Rti-Tek R5M thermostat object over ``modbus-connection``."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import TYPE_CHECKING

from modbus_connection.model import Device, Raw

from .const import MESSAGE_SPACING, MODEL
from .protocol import (
    DEFAULT_MAX_TEMPERATURE,
    DEFAULT_MIN_TEMPERATURE,
    DEFAULT_TEMPERATURE_STEP,
    FILE_TIME,
    ErrorFlags,
    RelayStatus,
    SupportedFeatures,
    Thermostat,
)

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

_HEATING_RELAYS = RelayStatus.FLOOR_HEATING_VALVE | RelayStatus.HEAT_VALVE


class R5mDevice(Device):
    """R5M electric floor-heating thermostat reached through a ``ModbusUnit``."""

    def __init__(self, unit: ModbusUnit) -> None:
        """Initialize the thermostat component and bus spacing."""
        super().__init__(unit)
        unit.set_message_spacing(MESSAGE_SPACING)
        self.thermostat = Thermostat(unit)

    @property
    def model(self) -> str:
        """Return human-readable R5M thermostat model string."""
        return MODEL

    @property
    def connected(self) -> bool:
        """Return whether the underlying Modbus transport is currently connected."""
        return self.modbus_unit.connected

    @property
    def features(self) -> SupportedFeatures:
        """Return decoded supported feature flags."""
        return self.thermostat.supported_features or SupportedFeatures(0)

    @property
    def heating_active(self) -> bool | None:
        """Return whether the floor-heating output relay is currently energized."""
        relay = self.thermostat.relay_status
        if relay is None:
            return None
        return bool(relay & _HEATING_RELAYS)

    @property
    def built_in_sensor_error(self) -> bool | None:
        """Return whether the built-in air sensor fault flag (ER0) is set."""
        errors = self.thermostat.error_flags
        if errors is None:
            return None
        return ErrorFlags.BUILT_IN_SENSOR in errors

    @property
    def floor_sensor_error(self) -> bool | None:
        """Return whether the external floor sensor fault flag (ER1) is set."""
        errors = self.thermostat.error_flags
        if errors is None:
            return None
        return ErrorFlags.FLOOR_SENSOR in errors

    @property
    def temperature_step(self) -> float:
        """Return active temperature adjustment step in °C (0.5 or 1.0)."""
        step = self.thermostat.temperature_step
        if step is None or step <= 0:
            return DEFAULT_TEMPERATURE_STEP
        return float(step)

    @property
    def min_temperature(self) -> float:
        """Return configured minimum setpoint in °C."""
        value = self.thermostat.min_temperature
        return float(value) if value is not None else DEFAULT_MIN_TEMPERATURE

    @property
    def max_temperature(self) -> float:
        """Return configured maximum setpoint in °C."""
        value = self.thermostat.max_temperature
        return float(value) if value is not None else DEFAULT_MAX_TEMPERATURE

    async def async_update(self) -> None:
        """Refresh all thermostat registers in a single FC 0x03 holding read."""
        await self.thermostat.async_update()

    async def async_read_raw(self, names: Iterable[str] | None = None) -> Raw:
        """Read undecoded holding registers for diagnostics."""
        targets = ("thermostat",) if names is None else tuple(names)
        return await super().async_read_raw(targets)

    async def async_sync_time(self, now: datetime) -> None:
        """Write local date and time to file record ``0x0000`` (FC 0x15)."""
        year = now.year - 2000
        if not 0 <= year <= 99:
            raise ValueError(f"year {now.year} is outside supported range 2000..2099")
        values = [
            now.second,
            now.minute,
            now.hour,
            now.isoweekday(),
            now.day,
            now.month,
            year,
        ]
        await self.modbus_unit.write_file_record(FILE_TIME, 0, values)
