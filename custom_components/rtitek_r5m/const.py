"""Constants for the Rti-Tek R5M integration."""

from __future__ import annotations

import logging

DOMAIN = "rtitek_r5m"
MANUFACTURER = "Rti-Tek"
MODEL = "R5M"
LOGGER = logging.getLogger(__package__)

CONF_BAUDRATE = "baudrate"
CONF_UNIT_ID = "unit_id"

CONNECTION_RTU_OVER_TCP = "rtu_over_tcp"
CONNECTION_SERIAL = "serial"

DEFAULT_NAME = "R5M"
DEFAULT_RTU_OVER_TCP_PORT = 4002
DEFAULT_BAUDRATE = 9600
DEFAULT_SOCKET_BAUDRATE = 115200
DEFAULT_UNIT_ID = 1
SUPPORTED_BAUDRATES: tuple[int, ...] = (
    1200,
    2400,
    4800,
    9600,
    19200,
    38400,
    57600,
    115200,
)

# Per R5M Modbus specification: 9600 8N1, 300 ms minimum frame interval.
MESSAGE_SPACING = 0.3

SCAN_INTERVAL = 10
