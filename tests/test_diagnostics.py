"""Tests for Rti-Tek R5M diagnostics download."""

from __future__ import annotations

from homeassistant.components.diagnostics import REDACTED
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from modbus_connection import ModbusConnectionError
from modbus_connection.mock import MockModbusUnit
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.rtitek_r5m.const import MODEL
from custom_components.rtitek_r5m.diagnostics import async_get_config_entry_diagnostics

from .conftest import patch_modbus_unit


async def test_diagnostics_payload_and_redaction(
    hass: HomeAssistant,
    mock_r5m_unit: MockModbusUnit,
    mock_config_entry: MockConfigEntry,
) -> None:
    mock_config_entry.add_to_hass(hass)
    unit_patch, _ = patch_modbus_unit(mock_r5m_unit)
    with unit_patch:
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

        diag = await async_get_config_entry_diagnostics(hass, mock_config_entry)
        assert diag["config_entry"][CONF_HOST] == REDACTED
        assert diag["model"] == MODEL
        assert diag["supported_features"] == ["weekly_programming", "frost_protection"]
        assert diag["read_error"] is None
        assert diag["raw"]["holding"][0x0000] == 1
        assert diag["raw"]["holding"][0x0005] == 215
        assert diag["raw"]["holding"][0x0014] == 0
        assert "input" not in diag["raw"]
        assert diag["connected"] is True

        # Raw read error is captured instead of crashing diagnostics download
        mock_r5m_unit.fail_requests(ModbusConnectionError("disconnected"))
        diag_err = await async_get_config_entry_diagnostics(hass, mock_config_entry)
        assert diag_err["raw"] is None
        assert diag_err["read_error"] == "disconnected"
