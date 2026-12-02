"""Tests for Rti-Tek R5M sensor, binary sensor, select, and button entities."""

from __future__ import annotations

from unittest.mock import AsyncMock

from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN, SERVICE_PRESS
from homeassistant.components.select import (
    ATTR_OPTION,
    DOMAIN as SELECT_DOMAIN,
    SERVICE_SELECT_OPTION,
)
from homeassistant.const import ATTR_ENTITY_ID, STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from modbus_connection import ModbusConnectionError
from modbus_connection.mock import MockModbusUnit
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.rtitek_r5m.const import DOMAIN
from custom_components.rtitek_r5m.protocol import FILE_TIME, ErrorFlags

from .conftest import patch_modbus_unit


async def test_sensors_binary_sensors_and_unavailability(
    hass: HomeAssistant,
    mock_r5m_unit: MockModbusUnit,
    mock_config_entry: MockConfigEntry,
) -> None:
    mock_config_entry.add_to_hass(hass)
    unit_patch, _ = patch_modbus_unit(mock_r5m_unit)
    with unit_patch:
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

        ent_reg = er.async_get(hass)
        entry_id = mock_config_entry.entry_id

        assert (
            ent_reg.async_get_entity_id(
                "sensor", DOMAIN, f"{entry_id}_room_temperature"
            )
            is None
        )
        floor_temp = ent_reg.async_get_entity_id(
            "sensor", DOMAIN, f"{entry_id}_floor_temperature"
        )
        heating = ent_reg.async_get_entity_id(
            "binary_sensor", DOMAIN, f"{entry_id}_heating"
        )
        er0 = ent_reg.async_get_entity_id(
            "binary_sensor", DOMAIN, f"{entry_id}_built_in_sensor_error"
        )
        er1 = ent_reg.async_get_entity_id(
            "binary_sensor", DOMAIN, f"{entry_id}_floor_sensor_error"
        )
        assert floor_temp is not None
        assert heating is not None
        assert er0 is not None
        assert er1 is not None

        assert hass.states.get(floor_temp).state == "21.5"  # type: ignore[union-attr]
        heating_state = hass.states.get(heating)
        assert heating_state is not None
        assert heating_state.state == STATE_ON
        assert heating_state.attributes.get("device_class") is None
        assert hass.states.get(er0).state == STATE_OFF  # type: ignore[union-attr]
        assert hass.states.get(er1).state == STATE_OFF  # type: ignore[union-attr]

        # Diagnostic limit & frost protection sensors are disabled by default
        for key, expected in (
            ("min_temperature", "5.0"),
            ("max_temperature", "35.0"),
            ("frost_protection_temperature", "5.0"),
        ):
            entity_id = ent_reg.async_get_entity_id(
                "sensor", DOMAIN, f"{entry_id}_{key}"
            )
            assert entity_id is not None
            reg_entry = ent_reg.async_get(entity_id)
            assert reg_entry is not None
            assert reg_entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION
            assert hass.states.get(entity_id) is None

            ent_reg.async_update_entity(entity_id, disabled_by=None)
            await hass.config_entries.async_reload(entry_id)
            await hass.async_block_till_done()
            assert hass.states.get(entity_id).state == expected  # type: ignore[union-attr]

        # Coordinator failure marks entities unavailable, then recovers with updated state
        mock_r5m_unit.fail_requests(ModbusConnectionError("offline"))
        await mock_config_entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(floor_temp).state == STATE_UNAVAILABLE  # type: ignore[union-attr]
        assert hass.states.get(heating).state == STATE_UNAVAILABLE  # type: ignore[union-attr]

        mock_r5m_unit.fail_requests(None)
        mock_r5m_unit.holding[0x0002] = 0
        mock_r5m_unit.holding[0x0005] = 225
        mock_r5m_unit.holding[0x0008] = int(ErrorFlags.FLOOR_SENSOR)
        await mock_config_entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(floor_temp).state == "22.5"  # type: ignore[union-attr]
        assert hass.states.get(heating).state == STATE_OFF  # type: ignore[union-attr]
        assert hass.states.get(er0).state == STATE_OFF  # type: ignore[union-attr]
        assert hass.states.get(er1).state == STATE_ON  # type: ignore[union-attr]


async def test_selects_and_sync_time_button(
    hass: HomeAssistant,
    mock_r5m_unit: MockModbusUnit,
    mock_config_entry: MockConfigEntry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_config_entry.add_to_hass(hass)
    unit_patch, _ = patch_modbus_unit(mock_r5m_unit)
    with unit_patch:
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

        ent_reg = er.async_get(hass)
        entry_id = mock_config_entry.entry_id

        lock_select = ent_reg.async_get_entity_id(
            "select", DOMAIN, f"{entry_id}_lock_status"
        )
        weekly_select = ent_reg.async_get_entity_id(
            "select", DOMAIN, f"{entry_id}_weekly_program_mode"
        )
        sync_btn = ent_reg.async_get_entity_id(
            "button", DOMAIN, f"{entry_id}_sync_time"
        )
        assert lock_select is not None
        assert weekly_select is not None
        assert sync_btn is not None
        assert (
            ent_reg.async_get_entity_id("button", DOMAIN, f"{entry_id}_reboot") is None
        )

        # Verify initial values
        assert hass.states.get(lock_select).state == "unlocked"  # type: ignore[union-attr]
        assert hass.states.get(weekly_select).state == "5_2"  # type: ignore[union-attr]

        # Write selects
        await hass.services.async_call(
            SELECT_DOMAIN,
            SERVICE_SELECT_OPTION,
            {ATTR_ENTITY_ID: lock_select, ATTR_OPTION: "remotely_locked"},
            blocking=True,
        )
        assert mock_r5m_unit.holding[0x0012] == 2

        await hass.services.async_call(
            SELECT_DOMAIN,
            SERVICE_SELECT_OPTION,
            {ATTR_ENTITY_ID: weekly_select, ATTR_OPTION: "6_1"},
            blocking=True,
        )
        assert mock_r5m_unit.holding[0x0014] == 1

        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                SELECT_DOMAIN,
                SERVICE_SELECT_OPTION,
                {ATTR_ENTITY_ID: lock_select, ATTR_OPTION: "invalid"},
                blocking=True,
            )

        # Press sync_time button
        write_file_record = AsyncMock()
        monkeypatch.setattr(mock_r5m_unit, "write_file_record", write_file_record)
        await hass.services.async_call(
            BUTTON_DOMAIN,
            SERVICE_PRESS,
            {ATTR_ENTITY_ID: sync_btn},
            blocking=True,
        )
        write_file_record.assert_awaited_once()
        file_no, record_no, values = write_file_record.await_args.args
        assert file_no == FILE_TIME
        assert record_no == 0
        assert len(values) == 7

        # Write failure on button raises HomeAssistantError
        write_file_record.side_effect = ModbusConnectionError("lost")
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                BUTTON_DOMAIN,
                SERVICE_PRESS,
                {ATTR_ENTITY_ID: sync_btn},
                blocking=True,
            )
