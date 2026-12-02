"""Tests for the Rti-Tek R5M config and reconfigure flows."""

from __future__ import annotations

from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.const import CONF_DEVICE, CONF_HOST, CONF_NAME, CONF_PORT, CONF_TYPE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from modbus_connection import ModbusConnectionError, ModbusSerialParams
from modbus_connection.mock import MockModbusUnit
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.rtitek_r5m.config_flow import connection_params
from custom_components.rtitek_r5m.const import (
    CONF_BAUDRATE,
    CONF_UNIT_ID,
    CONNECTION_RTU_OVER_TCP,
    CONNECTION_SERIAL,
    DOMAIN,
)

from .conftest import patch_modbus_unit


def test_connection_params_mapping() -> None:
    rtu_tcp = connection_params(
        {CONF_TYPE: CONNECTION_RTU_OVER_TCP, CONF_HOST: " 192.0.2.10 ", CONF_PORT: 4002}
    )
    assert isinstance(rtu_tcp, ModbusSerialParams)
    assert rtu_tcp.device == "socket://192.0.2.10:4002"
    assert rtu_tcp.baudrate == 115200

    rtu_tcp_mixed = connection_params(
        {
            CONF_TYPE: CONNECTION_RTU_OVER_TCP,
            CONF_HOST: " R5M-GW.Local ",
            CONF_PORT: 4002,
        }
    )
    assert isinstance(rtu_tcp_mixed, ModbusSerialParams)
    assert rtu_tcp_mixed.device == "socket://r5m-gw.local:4002"

    rtu_tcp_ipv6 = connection_params(
        {
            CONF_TYPE: CONNECTION_RTU_OVER_TCP,
            CONF_HOST: " FE80::1%eth0 ",
            CONF_PORT: 4002,
        }
    )
    assert isinstance(rtu_tcp_ipv6, ModbusSerialParams)
    assert rtu_tcp_ipv6.device == "socket://[fe80::1%eth0]:4002"

    serial = connection_params(
        {
            CONF_TYPE: CONNECTION_SERIAL,
            CONF_DEVICE: "/dev/ttyUSB0",
            CONF_BAUDRATE: 9600,
        }
    )
    assert isinstance(serial, ModbusSerialParams)
    assert serial.device == "/dev/ttyUSB0"
    assert serial.baudrate == 9600


async def test_flow_rtu_over_tcp_success_and_duplicate_abort(
    hass: HomeAssistant,
    mock_r5m_unit: MockModbusUnit,
) -> None:
    _, temp_patch = patch_modbus_unit(mock_r5m_unit)
    with (
        temp_patch,
        patch("custom_components.rtitek_r5m.async_setup_entry", return_value=True),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        assert result["type"] is FlowResultType.MENU

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": CONNECTION_RTU_OVER_TCP}
        )
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == CONNECTION_RTU_OVER_TCP

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_NAME: " Boiler Room R5M ",
                CONF_HOST: "192.0.2.10",
                CONF_PORT: 4002,
                CONF_UNIT_ID: 1,
            },
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert result["title"] == "Boiler Room R5M"
        assert result["data"] == {
            CONF_TYPE: CONNECTION_RTU_OVER_TCP,
            CONF_HOST: "192.0.2.10",
            CONF_PORT: 4002,
            CONF_UNIT_ID: 1,
        }
        assert result["result"].unique_id is None

        # Second attempt with identical connection aborts via _async_abort_entries_match
        dup = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        dup = await hass.config_entries.flow.async_configure(
            dup["flow_id"], {"next_step_id": CONNECTION_RTU_OVER_TCP}
        )
        dup = await hass.config_entries.flow.async_configure(
            dup["flow_id"],
            {
                CONF_NAME: "Another Name",
                CONF_HOST: "192.0.2.10",
                CONF_PORT: 4002,
                CONF_UNIT_ID: 1,
            },
        )
        assert dup["type"] is FlowResultType.ABORT
        assert dup["reason"] == "already_configured"


async def test_flow_serial_success(
    hass: HomeAssistant,
    mock_r5m_unit: MockModbusUnit,
) -> None:
    _, temp_patch = patch_modbus_unit(mock_r5m_unit)
    with (
        temp_patch,
        patch("custom_components.rtitek_r5m.async_setup_entry", return_value=True),
    ):
        serial_flow = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        serial_flow = await hass.config_entries.flow.async_configure(
            serial_flow["flow_id"], {"next_step_id": CONNECTION_SERIAL}
        )
        serial_flow = await hass.config_entries.flow.async_configure(
            serial_flow["flow_id"],
            {
                CONF_NAME: "Main R5M",
                CONF_DEVICE: "/dev/ttyUSB0",
                CONF_BAUDRATE: "9600",
                CONF_UNIT_ID: 1,
            },
        )
        assert serial_flow["type"] is FlowResultType.CREATE_ENTRY
        assert serial_flow["title"] == "Main R5M"
        assert serial_flow["data"] == {
            CONF_TYPE: CONNECTION_SERIAL,
            CONF_DEVICE: "/dev/ttyUSB0",
            CONF_BAUDRATE: 9600,
            CONF_UNIT_ID: 1,
        }


async def test_flow_validation_errors(hass: HomeAssistant) -> None:
    tcp_flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    tcp_flow = await hass.config_entries.flow.async_configure(
        tcp_flow["flow_id"], {"next_step_id": CONNECTION_RTU_OVER_TCP}
    )
    tcp_flow = await hass.config_entries.flow.async_configure(
        tcp_flow["flow_id"],
        {
            CONF_NAME: "   ",
            CONF_HOST: "   ",
            CONF_PORT: 4002,
            CONF_UNIT_ID: 1,
        },
    )
    assert tcp_flow["type"] is FlowResultType.FORM
    assert tcp_flow["errors"] == {
        CONF_NAME: "invalid_name",
        CONF_HOST: "invalid_host",
    }

    serial_flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    serial_flow = await hass.config_entries.flow.async_configure(
        serial_flow["flow_id"], {"next_step_id": CONNECTION_SERIAL}
    )
    serial_flow = await hass.config_entries.flow.async_configure(
        serial_flow["flow_id"],
        {
            CONF_NAME: "R5M",
            CONF_DEVICE: "   ",
            CONF_BAUDRATE: "19200",
            CONF_UNIT_ID: 1,
        },
    )
    assert serial_flow["type"] is FlowResultType.FORM
    assert serial_flow["errors"] == {CONF_DEVICE: "invalid_device"}


async def test_flow_cannot_connect_then_recovers(
    hass: HomeAssistant,
    mock_r5m_unit: MockModbusUnit,
) -> None:
    mock_r5m_unit.fail_requests(ModbusConnectionError("refused"))
    _, temp_patch = patch_modbus_unit(mock_r5m_unit)
    with (
        temp_patch,
        patch("custom_components.rtitek_r5m.async_setup_entry", return_value=True),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": CONNECTION_RTU_OVER_TCP}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_NAME: "R5M",
                CONF_HOST: "192.0.2.10",
                CONF_PORT: 4002,
                CONF_UNIT_ID: 1,
            },
        )
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": "cannot_connect"}

        mock_r5m_unit.fail_requests(None)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_NAME: "R5M",
                CONF_HOST: "192.0.2.10",
                CONF_PORT: 4002,
                CONF_UNIT_ID: 1,
            },
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert result["title"] == "R5M"


async def test_reconfigure_updates_name_and_host_preserving_entry_id(
    hass: HomeAssistant,
    mock_r5m_unit: MockModbusUnit,
    mock_config_entry: MockConfigEntry,
) -> None:
    mock_config_entry.add_to_hass(hass)
    original_entry_id = mock_config_entry.entry_id
    _, temp_patch = patch_modbus_unit(mock_r5m_unit)
    with (
        temp_patch,
        patch("custom_components.rtitek_r5m.async_setup_entry", return_value=True),
    ):
        result = await mock_config_entry.start_reconfigure_flow(hass)
        assert result["type"] is FlowResultType.MENU
        assert result["step_id"] == "user"

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": CONNECTION_RTU_OVER_TCP}
        )
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == CONNECTION_RTU_OVER_TCP

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_NAME: "Renamed R5M",
                CONF_HOST: "192.0.2.20",
                CONF_PORT: 4002,
                CONF_UNIT_ID: 1,
            },
        )
        assert result["type"] is FlowResultType.ABORT
        assert result["reason"] == "reconfigure_successful"
        assert mock_config_entry.entry_id == original_entry_id
        assert mock_config_entry.data[CONF_HOST] == "192.0.2.20"
        assert mock_config_entry.title == "Renamed R5M"


async def test_reconfigure_switch_transport_clears_stale_keys(
    hass: HomeAssistant,
    mock_r5m_unit: MockModbusUnit,
    mock_config_entry: MockConfigEntry,
) -> None:
    mock_config_entry.add_to_hass(hass)
    original_entry_id = mock_config_entry.entry_id
    _, temp_patch = patch_modbus_unit(mock_r5m_unit)
    with (
        temp_patch,
        patch("custom_components.rtitek_r5m.async_setup_entry", return_value=True),
    ):
        result = await mock_config_entry.start_reconfigure_flow(hass)
        assert result["type"] is FlowResultType.MENU

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": CONNECTION_SERIAL}
        )
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == CONNECTION_SERIAL

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_NAME: "Serial R5M",
                CONF_DEVICE: "/dev/ttyUSB0",
                CONF_BAUDRATE: "19200",
                CONF_UNIT_ID: 1,
            },
        )
        assert result["type"] is FlowResultType.ABORT
        assert result["reason"] == "reconfigure_successful"
        assert mock_config_entry.entry_id == original_entry_id
        assert mock_config_entry.title == "Serial R5M"
        assert mock_config_entry.data == {
            CONF_TYPE: CONNECTION_SERIAL,
            CONF_DEVICE: "/dev/ttyUSB0",
            CONF_BAUDRATE: 19200,
            CONF_UNIT_ID: 1,
        }
        assert CONF_HOST not in mock_config_entry.data
        assert CONF_PORT not in mock_config_entry.data


async def test_flow_normalizes_host_and_handles_unknown_error(
    hass: HomeAssistant,
    mock_r5m_unit: MockModbusUnit,
) -> None:
    _, temp_patch = patch_modbus_unit(mock_r5m_unit)
    with (
        temp_patch,
        patch("custom_components.rtitek_r5m.async_setup_entry", return_value=True),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": CONNECTION_RTU_OVER_TCP}
        )
        with patch(
            "custom_components.rtitek_r5m.config_flow.R5mConfigFlow._async_probe",
            side_effect=RuntimeError("boom"),
        ):
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {
                    CONF_NAME: "R5M",
                    CONF_HOST: " R5M-GW.Local ",
                    CONF_PORT: 4002,
                    CONF_UNIT_ID: 1,
                },
            )
            assert result["type"] is FlowResultType.FORM
            assert result["errors"] == {"base": "unknown"}

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_NAME: "R5M",
                CONF_HOST: " R5M-GW.Local ",
                CONF_PORT: 4002,
                CONF_UNIT_ID: 1,
            },
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert result["data"][CONF_HOST] == "r5m-gw.local"


async def test_reconfigure_serial_baudrate_without_self_abort(
    hass: HomeAssistant,
    mock_r5m_unit: MockModbusUnit,
) -> None:
    serial_entry = MockConfigEntry(
        domain=DOMAIN,
        title="R5M",
        data={
            CONF_TYPE: CONNECTION_SERIAL,
            CONF_DEVICE: "/dev/ttyUSB0",
            CONF_BAUDRATE: 9600,
            CONF_UNIT_ID: 1,
        },
    )
    serial_entry.add_to_hass(hass)
    _, temp_patch = patch_modbus_unit(mock_r5m_unit)
    with (
        temp_patch,
        patch("custom_components.rtitek_r5m.async_setup_entry", return_value=True),
    ):
        result = await serial_entry.start_reconfigure_flow(hass)
        assert result["type"] is FlowResultType.MENU
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": CONNECTION_SERIAL}
        )
        assert result["type"] is FlowResultType.FORM
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_NAME: "R5M",
                CONF_DEVICE: " /dev/ttyUSB0 ",
                CONF_BAUDRATE: "19200",
                CONF_UNIT_ID: 1,
            },
        )
        assert result["type"] is FlowResultType.ABORT
        assert result["reason"] == "reconfigure_successful"
        assert serial_entry.data[CONF_DEVICE] == "/dev/ttyUSB0"
        assert serial_entry.data[CONF_BAUDRATE] == 19200
