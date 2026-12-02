"""Unit tests for Rti-Tek R5M protocol models and device logic."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

from modbus_connection import ModbusConnectionError
from modbus_connection.mock import MockModbusUnit
import pytest

from custom_components.rtitek_r5m.const import MESSAGE_SPACING
from custom_components.rtitek_r5m.device import R5mDevice
from custom_components.rtitek_r5m.protocol import (
    FILE_TIME,
    ErrorFlags,
    LockStatus,
    OperatingMode,
    RelayStatus,
    SupportedFeatures,
    WeeklyProgramMode,
)


async def test_single_block_read_span_and_typed_decoding(
    mock_r5m_unit: MockModbusUnit,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spacing_calls: list[float] = []
    monkeypatch.setattr(mock_r5m_unit, "set_message_spacing", spacing_calls.append)

    device = R5mDevice(mock_r5m_unit)
    assert spacing_calls == [MESSAGE_SPACING]

    await device.async_update()

    spans = [(e.register_type, e.address, e.count) for e in mock_r5m_unit.read_events]
    assert spans == [("holding", 0, 21)]

    thermostat = device.thermostat
    assert thermostat.device_address == 1
    assert thermostat.supported_features == (
        SupportedFeatures.WEEKLY_PROGRAMMING | SupportedFeatures.FROST_PROTECTION
    )
    assert thermostat.relay_status == RelayStatus.FLOOR_HEATING_VALVE
    assert thermostat.temperature_step == 0.5
    assert thermostat.floor_temperature == 21.5
    assert thermostat.error_flags == ErrorFlags.NONE
    assert thermostat.max_temperature == 35.0
    assert thermostat.min_temperature == 5.0
    assert thermostat.target_temperature == 23.0
    assert thermostat.power is True
    assert thermostat.frost_protection_temperature == 5.0
    assert thermostat.lock_status is LockStatus.UNLOCKED
    assert thermostat.operating_mode is OperatingMode.MANUAL
    assert thermostat.weekly_program_mode is WeeklyProgramMode.FIVE_TWO
    assert device.heating_active is True
    assert device.built_in_sensor_error is False
    assert device.floor_sensor_error is False


async def test_negative_temperatures_and_error_flags(
    mock_r5m_unit: MockModbusUnit,
) -> None:
    mock_r5m_unit.holding[0x0002] = int(RelayStatus.HEAT_VALVE)
    mock_r5m_unit.holding[0x0005] = 0xFFCE  # -5.0 °C
    mock_r5m_unit.holding[0x0008] = int(
        ErrorFlags.BUILT_IN_SENSOR | ErrorFlags.FLOOR_SENSOR
    )

    device = R5mDevice(mock_r5m_unit)
    await device.async_update()

    assert device.thermostat.floor_temperature == -5.0
    assert device.heating_active is True
    assert device.built_in_sensor_error is True
    assert device.floor_sensor_error is True


async def test_write_validators_and_error_propagation(
    mock_r5m_unit: MockModbusUnit,
) -> None:
    device = R5mDevice(mock_r5m_unit)
    await device.async_update()

    await device.thermostat.write("target_temperature", 24.5)
    assert mock_r5m_unit.holding[0x000C] == 245

    await device.thermostat.write("lock_status", LockStatus.REMOTELY_LOCKED)
    assert mock_r5m_unit.holding[0x0012] == 2

    await device.thermostat.write("operating_mode", OperatingMode.AUTO)
    assert mock_r5m_unit.holding[0x0013] == 0

    await device.thermostat.write("weekly_program_mode", WeeklyProgramMode.SEVEN_ZERO)
    assert mock_r5m_unit.holding[0x0014] == 2

    with pytest.raises(ValueError):
        await device.thermostat.write("target_temperature", 120.0)

    with pytest.raises(ValueError):
        await device.thermostat.write("lock_status", 9)

    with pytest.raises(AttributeError):
        await device.thermostat.write("frost_protection_temperature", 0.0)

    mock_r5m_unit.fail_read(0, ModbusConnectionError("down"), register_type="holding")
    with pytest.raises(ModbusConnectionError):
        await device.async_update()


async def test_sync_time_command(
    mock_r5m_unit: MockModbusUnit,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    device = R5mDevice(mock_r5m_unit)

    write_file_record = AsyncMock()
    monkeypatch.setattr(mock_r5m_unit, "write_file_record", write_file_record)

    # 2026-12-01 is a Tuesday (isoweekday = 2)
    now = datetime(2026, 12, 1, 14, 35, 22, tzinfo=UTC)
    await device.async_sync_time(now)
    write_file_record.assert_awaited_once_with(FILE_TIME, 0, [22, 35, 14, 2, 1, 12, 26])

    with pytest.raises(ValueError):
        await device.async_sync_time(datetime(1999, 12, 31, 23, 59, 59, tzinfo=UTC))
