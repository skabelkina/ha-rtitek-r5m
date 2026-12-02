"""Shared pytest fixtures for Rti-Tek R5M integration tests."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from unittest.mock import patch

from homeassistant.const import CONF_HOST, CONF_PORT, CONF_TYPE
from modbus_connection.mock import MockModbusUnit
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.rtitek_r5m.const import (
    CONF_UNIT_ID,
    CONNECTION_RTU_OVER_TCP,
    DOMAIN,
)
from custom_components.rtitek_r5m.protocol import (
    ErrorFlags,
    LockStatus,
    OperatingMode,
    RelayStatus,
    SupportedFeatures,
    WeeklyProgramMode,
)

# Realistic holding register map (0x0000..0x0014) for an R5M/S electric floor-heating unit.
DEFAULT_HOLDING: dict[int, int] = {
    0x0000: 1,  # 485 device address
    0x0001: int(
        SupportedFeatures.WEEKLY_PROGRAMMING | SupportedFeatures.FROST_PROTECTION
    ),
    0x0002: int(RelayStatus.FLOOR_HEATING_VALVE),  # floor heating active
    0x0003: 0,  # unused (Wi-Fi)
    0x0004: 5,  # 0.5 °C step
    0x0005: 215,  # 21.5 °C floor temperature
    0x0006: 245,  # unused (buggy floor register on R5M/S)
    0x0007: 0,  # unused (room card)
    0x0008: int(ErrorFlags.NONE),
    0x0009: 350,  # 35.0 °C max temperature
    0x000A: 50,  # 5.0 °C min temperature
    0x000B: 0,  # °C
    0x000C: 230,  # 23.0 °C target temperature
    0x000D: 1,  # power on
    0x000E: 50,  # 5.0 °C frost protection
    0x000F: 0x0803,  # floor heating work mode
    0x0010: 0,  # unused (fan speed)
    0x0011: 2,  # floor heating control mode
    0x0012: int(LockStatus.UNLOCKED),
    0x0013: int(OperatingMode.MANUAL),
    0x0014: int(WeeklyProgramMode.FIVE_TWO),
}


def seed_r5m_unit(unit: MockModbusUnit) -> MockModbusUnit:
    unit.holding.update(DEFAULT_HOLDING)
    return unit


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(
    enable_custom_integrations: None,
) -> None:
    """Enable loading custom integrations in all HA tests."""
    del enable_custom_integrations


@pytest.fixture
def mock_r5m_unit(mock_modbus_unit: MockModbusUnit) -> MockModbusUnit:
    return seed_r5m_unit(mock_modbus_unit)


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="R5M",
        data={
            CONF_TYPE: CONNECTION_RTU_OVER_TCP,
            CONF_HOST: "192.0.2.10",
            CONF_PORT: 4002,
            CONF_UNIT_ID: 1,
        },
    )


def patch_modbus_unit(unit: MockModbusUnit) -> Any:
    """Patch both async_get_unit and async_get_temporary_unit to hand out ``unit``."""

    @asynccontextmanager
    async def _temp_unit(*_args: Any, **_kwargs: Any) -> AsyncIterator[MockModbusUnit]:
        yield unit

    return (
        patch("custom_components.rtitek_r5m.async_get_unit", return_value=unit),
        patch(
            "custom_components.rtitek_r5m.config_flow.async_get_temporary_unit",
            side_effect=_temp_unit,
        ),
    )
