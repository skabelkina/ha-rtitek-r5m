"""Tests for the Rti-Tek R5M climate entity."""

from __future__ import annotations

from homeassistant.components.climate import (
    ATTR_HVAC_ACTION,
    ATTR_HVAC_MODE,
    DOMAIN as CLIMATE_DOMAIN,
    SERVICE_SET_HVAC_MODE,
    SERVICE_SET_TEMPERATURE,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_ENTITY_ID, ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from modbus_connection import ModbusConnectionError
from modbus_connection.mock import MockModbusUnit
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.rtitek_r5m.protocol import OperatingMode

from .conftest import patch_modbus_unit


async def test_climate_reads_modes_and_temperature(
    hass: HomeAssistant,
    mock_r5m_unit: MockModbusUnit,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    mock_config_entry.add_to_hass(hass)
    unit_patch, _ = patch_modbus_unit(mock_r5m_unit)
    with unit_patch:
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

        assert not any(
            record.name == "custom_components.rtitek_r5m.climate"
            and "deprecated" in record.message.lower()
            for record in caplog.records
        )

        entity_id = "climate.r5m"
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == HVACMode.HEAT
        assert state.attributes["temperature_unit"] == UnitOfTemperature.CELSIUS
        assert state.attributes["current_temperature"] == 21.5
        assert state.attributes["temperature"] == 23.0
        assert state.attributes["min_temp"] == 5.0
        assert state.attributes["max_temp"] == 35.0
        assert state.attributes["target_temp_step"] == 0.5
        assert state.attributes[ATTR_HVAC_ACTION] == HVACAction.HEATING

        # Set target temperature (snaps to 0.5 °C step)
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_TEMPERATURE,
            {ATTR_ENTITY_ID: entity_id, ATTR_TEMPERATURE: 24.3},
            blocking=True,
        )
        assert mock_r5m_unit.holding[0x000C] == 245

        # Switch to AUTO (weekly schedule)
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_HVAC_MODE,
            {ATTR_ENTITY_ID: entity_id, ATTR_HVAC_MODE: HVACMode.AUTO},
            blocking=True,
        )
        assert mock_r5m_unit.holding[0x0013] == int(OperatingMode.AUTO)
        assert mock_r5m_unit.holding[0x000D] == 1
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == HVACMode.AUTO

        # Turn off via service
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_TURN_OFF,
            {ATTR_ENTITY_ID: entity_id},
            blocking=True,
        )
        assert mock_r5m_unit.holding[0x000D] == 0
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == HVACMode.OFF
        assert state.attributes[ATTR_HVAC_ACTION] == HVACAction.OFF

        # Turn back on restores last active mode (AUTO)
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_TURN_ON,
            {ATTR_ENTITY_ID: entity_id},
            blocking=True,
        )
        assert mock_r5m_unit.holding[0x000D] == 1
        assert mock_r5m_unit.holding[0x0013] == int(OperatingMode.AUTO)
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == HVACMode.AUTO

        # Turn off, then directly set HEAT -> updates operating_mode and powers on
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_HVAC_MODE,
            {ATTR_ENTITY_ID: entity_id, ATTR_HVAC_MODE: HVACMode.OFF},
            blocking=True,
        )
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_HVAC_MODE,
            {ATTR_ENTITY_ID: entity_id, ATTR_HVAC_MODE: HVACMode.HEAT},
            blocking=True,
        )
        assert mock_r5m_unit.holding[0x0013] == int(OperatingMode.MANUAL)
        assert mock_r5m_unit.holding[0x000D] == 1

        # Relay off while powered on -> IDLE action
        mock_r5m_unit.holding[0x0002] = 0
        await mock_config_entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.attributes[ATTR_HVAC_ACTION] == HVACAction.IDLE

        # Unsupported HVAC mode raises ServiceValidationError
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_SET_HVAC_MODE,
                {ATTR_ENTITY_ID: entity_id, ATTR_HVAC_MODE: HVACMode.COOL},
                blocking=True,
            )

        # Target temperature outside min/max raises ServiceValidationError
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_SET_TEMPERATURE,
                {ATTR_ENTITY_ID: entity_id, ATTR_TEMPERATURE: 40.0},
                blocking=True,
            )

        # Write error raises HomeAssistantError
        mock_r5m_unit.fail_write(0x000C, ModbusConnectionError("lost"))
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_SET_TEMPERATURE,
                {ATTR_ENTITY_ID: entity_id, ATTR_TEMPERATURE: 22.0},
                blocking=True,
            )


async def test_climate_set_temperature_with_hvac_mode(
    hass: HomeAssistant,
    mock_r5m_unit: MockModbusUnit,
    mock_config_entry: MockConfigEntry,
) -> None:
    mock_r5m_unit.holding[0x000D] = 0  # powered off
    mock_config_entry.add_to_hass(hass)
    unit_patch, _ = patch_modbus_unit(mock_r5m_unit)
    with unit_patch:
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

        entity_id = "climate.r5m"
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_TEMPERATURE,
            {
                ATTR_ENTITY_ID: entity_id,
                ATTR_TEMPERATURE: 25.0,
                ATTR_HVAC_MODE: HVACMode.AUTO,
            },
            blocking=True,
        )
        assert mock_r5m_unit.holding[0x000D] == 1
        assert mock_r5m_unit.holding[0x0013] == int(OperatingMode.AUTO)
        assert mock_r5m_unit.holding[0x000C] == 250
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == HVACMode.AUTO
        assert state.attributes["temperature"] == 25.0

        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_TEMPERATURE,
            {
                ATTR_ENTITY_ID: entity_id,
                ATTR_TEMPERATURE: 20.0,
                ATTR_HVAC_MODE: HVACMode.OFF,
            },
            blocking=True,
        )
        assert mock_r5m_unit.holding[0x000D] == 0
        assert mock_r5m_unit.holding[0x000C] == 200
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == HVACMode.OFF


async def test_climate_unit_conversion_fahrenheit(
    hass: HomeAssistant,
    mock_r5m_unit: MockModbusUnit,
    mock_config_entry: MockConfigEntry,
) -> None:
    hass.config.units = US_CUSTOMARY_SYSTEM
    mock_config_entry.add_to_hass(hass)
    unit_patch, _ = patch_modbus_unit(mock_r5m_unit)
    with unit_patch:
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

        entity_id = "climate.r5m"
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.attributes["temperature_unit"] == UnitOfTemperature.FAHRENHEIT
        assert state.attributes["current_temperature"] == pytest.approx(70.7, abs=0.5)
        assert state.attributes["temperature"] == pytest.approx(73.4, abs=0.6)

        # 77.0 °F converts to 25.0 °C natively
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_TEMPERATURE,
            {ATTR_ENTITY_ID: entity_id, ATTR_TEMPERATURE: 77.0},
            blocking=True,
        )
        assert mock_r5m_unit.holding[0x000C] == 250
