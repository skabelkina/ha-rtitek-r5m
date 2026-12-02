"""Rti-Tek R5M Modbus protocol definitions and typed register model for floor heating."""

from __future__ import annotations

from collections.abc import Callable
from enum import IntEnum, IntFlag

from modbus_connection.model import Component, boolean, enum, flags, gauge, integer

__all__ = [
    "DEFAULT_MAX_TEMPERATURE",
    "DEFAULT_MIN_TEMPERATURE",
    "DEFAULT_TEMPERATURE_STEP",
    "FILE_TIME",
    "MAX_TEMPERATURE_LIMIT",
    "MIN_TEMPERATURE_LIMIT",
    "ErrorFlags",
    "LockStatus",
    "OperatingMode",
    "RelayStatus",
    "SupportedFeatures",
    "Thermostat",
    "WeeklyProgramMode",
]

# Temperature limits from the R5M/S manual (5..35 °C default, adjustable to 95 °C).
MIN_TEMPERATURE_LIMIT = 5.0
MAX_TEMPERATURE_LIMIT = 95.0
DEFAULT_MIN_TEMPERATURE = 5.0
DEFAULT_MAX_TEMPERATURE = 35.0
DEFAULT_TEMPERATURE_STEP = 0.5

# File record number for device RTC clock (FC 0x14 / 0x15).
FILE_TIME = 0x0000


class SupportedFeatures(IntFlag):
    """Supported hardware/firmware features reported in register ``0x0001``."""

    WEEKLY_PROGRAMMING = 1 << 0
    DAILY_PROGRAMMING = 1 << 1
    TOWEL_RACK = 1 << 2
    TIMER_SWITCH = 1 << 3
    ELECTRICITY_STATISTICS = 1 << 4
    TEMP_UNIT_CONVERSION = 1 << 5
    BATTERY = 1 << 6
    ROOM_CARD = 1 << 7
    FROST_PROTECTION = 1 << 8
    AIR_OUTLET_TEMP_CONTROL = 1 << 9
    WIFI = 1 << 10


class RelayStatus(IntFlag):
    """Live relay output bitmask reported in register ``0x0002``."""

    COOL_VALVE = 1 << 0
    HEAT_VALVE = 1 << 1
    FLOOR_HEATING_VALVE = 1 << 2
    DRY_CONTACT = 1 << 3
    FAN_HIGH = 1 << 4
    FAN_MEDIUM = 1 << 5
    FAN_LOW = 1 << 6


class ErrorFlags(IntFlag):
    """Sensor and device error bitmask reported in register ``0x0008``."""

    NONE = 0
    BUILT_IN_SENSOR = 1 << 0  # ER0
    FLOOR_SENSOR = 1 << 1  # ER1
    OUTLET_TEMPERATURE = 1 << 2


class LockStatus(IntEnum):
    """Keypad and remote lock state in register ``0x0012``."""

    UNLOCKED = 0
    LOCKED = 1
    REMOTELY_LOCKED = 2


class OperatingMode(IntEnum):
    """Floor-heating operating mode in register ``0x0013``."""

    AUTO = 0
    MANUAL = 1


class WeeklyProgramMode(IntEnum):
    """Weekly schedule day grouping in register ``0x0014``."""

    FIVE_TWO = 0
    SIX_ONE = 1
    SEVEN_ZERO = 2


def _float_range(low: float, high: float, label: str) -> Callable[[int | float], float]:
    """Build a validator enforcing an inclusive floating-point range."""

    def _validate(value: int | float) -> float:
        coerced = round(float(value), 1)
        if not low <= coerced <= high:
            raise ValueError(f"{label} {value} is outside {low}..{high}")
        return coerced

    return _validate


def _enum_validator[E: IntEnum](
    enum_cls: type[E], label: str
) -> Callable[[E | int], int]:
    """Build a validator coercing a value to a valid ``IntEnum`` member."""

    def _validate(value: E | int) -> int:
        try:
            member = enum_cls(int(value))
        except ValueError:
            raise ValueError(f"invalid {label}: {value!r}") from None
        return int(member)

    return _validate


class Thermostat(Component):
    """Contiguous holding register map (``0x0000``–``0x0014``) for R5M thermostats."""

    register_space = "holding"
    # Merge 0x0000..0x0014 into one FC 0x03 read despite unused fan/Wi-Fi addresses.
    max_gap = 4

    device_address = integer(0x0000, signed=False)
    supported_features = flags(0x0001, SupportedFeatures, signed=False)
    relay_status = flags(0x0002, RelayStatus, signed=False)
    temperature_step = gauge(0x0004, 0.1, signed=False, unit="°C")
    # R5M/S electric floor-heating thermostats report the active floor temperature
    # in 0x0005; register 0x0006 transmits an incorrect value due to a firmware bug.
    floor_temperature = gauge(0x0005, 0.1, signed=True, unit="°C")
    error_flags = flags(0x0008, ErrorFlags, signed=False)
    max_temperature = gauge(0x0009, 0.1, signed=False, unit="°C")
    min_temperature = gauge(0x000A, 0.1, signed=False, unit="°C")
    target_temperature = gauge(
        0x000C,
        0.1,
        signed=False,
        unit="°C",
        writable=_float_range(
            MIN_TEMPERATURE_LIMIT, MAX_TEMPERATURE_LIMIT, "target temperature"
        ),
    )
    power = boolean(0x000D, writable=True)
    frost_protection_temperature = gauge(0x000E, 0.1, signed=False, unit="°C")
    lock_status = enum(
        0x0012,
        LockStatus,
        signed=False,
        writable=_enum_validator(LockStatus, "lock status"),
    )
    operating_mode = enum(
        0x0013,
        OperatingMode,
        signed=False,
        writable=_enum_validator(OperatingMode, "operating mode"),
    )
    weekly_program_mode = enum(
        0x0014,
        WeeklyProgramMode,
        signed=False,
        writable=_enum_validator(WeeklyProgramMode, "weekly program mode"),
    )
