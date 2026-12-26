"""Global fixtures for givenergy_local integration."""

import asyncio
from datetime import time
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from custom_components.givenergy_local.givenergy_modbus.client.client import Client
from custom_components.givenergy_local.givenergy_modbus.client.commands import (
    CommandBuilder,
)
from custom_components.givenergy_local.givenergy_modbus.codec import PayloadEncoder
from custom_components.givenergy_local.givenergy_modbus.framer import ServerFramer
from custom_components.givenergy_local.givenergy_modbus.model.inverter import Model
from custom_components.givenergy_local.givenergy_modbus.pdu.write_registers import (
    WriteHoldingRegisterRequest,
)

pytest_plugins = "pytest_homeassistant_custom_component"


# This fixture enables loading custom integrations in all tests.
# Remove to enable selective use of this fixture
@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable loading custom integrations."""
    yield


# This fixture is used to prevent HomeAssistant from attempting to create and dismiss persistent
# notifications. These calls would fail without this fixture since the persistent_notification
# integration is never loaded during a test.
@pytest.fixture(name="skip_notifications", autouse=True)
def skip_notifications_fixture():
    """Skip notification calls."""
    with (
        patch("homeassistant.components.persistent_notification.async_create"),
        patch("homeassistant.components.persistent_notification.async_dismiss"),
    ):
        yield


# Prevent any network requests being made.
@pytest.fixture(name="bypass_get_data")
def bypass_get_data_fixture():
    """Skip calls to get data from API."""
    with patch(
        "custom_components.givenergy_local.givenergy_modbus.client.client.Client.refresh_plant"
    ):
        yield


# Simulate a network request resulting in an Exception.
@pytest.fixture(name="error_on_get_data")
def error_get_data_fixture():
    """Simulate error when retrieving data from API."""
    with patch(
        "custom_components.givenergy_local.givenergy_modbus.client.client.Client.refresh_plant",
        side_effect=Exception,
    ):
        yield


@pytest.fixture(name="mock_plant")
def mock_plant_fixture():
    """Mock enough inverter and battery data to allow platform setup to succeed."""
    with patch("custom_components.givenergy_local.coordinator.Plant") as mock_ge_plant:
        inverter = MagicMock()
        inverter.serial_number = "SD12345678"
        inverter.model = "Mock Inverter"
        inverter.firmware_version = "MOCK"
        inverter.temp_inverter_heatsink = 30
        inverter.temp_battery = 20
        inverter.e_inverter_out_total = 1234
        inverter.charge_slot_1 = [time(0), time(1)]
        inverter.charge_slot_2 = [time(2), time(3)]
        inverter.discharge_slot_1 = [time(16), time(17)]
        inverter.discharge_slot_2 = [time(18), time(19)]
        inverter.battery_charge_limit = 50
        inverter.battery_discharge_limit = 50

        inverter.model_dump = MagicMock(
            return_value={
                "serial_number": "SD12345678",
                "model": "Mock Inverter",
                "firmware_version": "MOCK",
                "temp_inverter_heatsink": 30,
                "temp_battery": 20,
                "e_inverter_out_total": 1234,
                "charge_slot_1": [time(0), time(1)],
                "charge_slot_2": [time(2), time(3)],
                "discharge_slot_1": [time(16), time(17)],
                "discharge_slot_2": [time(18), time(19)],
                "battery_charge_limit": 50,
                "battery_discharge_limit": 50,
            }
        )

        battery1 = MagicMock()
        battery1.serial_number = "BAT01"
        battery1.num_cells = 16
        battery1.model_dump = MagicMock(
            return_value={
                "serial_number": "BAT01",
                "num_cells": 16,
                **{f"v_cell_{i:02d}": 3.2 for i in range(1, 17)},
            }
        )

        battery2 = MagicMock()
        battery2.serial_number = "BAT02"
        battery2.num_cells = 16
        battery2.model_dump = MagicMock(
            return_value={
                "serial_number": "BAT02",
                "num_cells": 16,
                **{f"v_cell_{i:02d}": 3.2 for i in range(1, 17)},
            }
        )

        plant_instance = mock_ge_plant.return_value
        plant_instance.inverter = inverter
        plant_instance.batteries = [battery1, battery2]

        yield mock_ge_plant


def _check(response) -> int:
    """The checksum that the inverter itself puts in a reply."""
    encoder = PayloadEncoder()
    encoder.add_8bit_uint(response.slave_address)
    encoder.add_8bit_uint(response.transparent_function_code)
    encoder.add_string(response.inverter_serial_number, 10)
    encoder.add_16bit_uint(response.base_register)
    encoder.add_16bit_uint(response.register_count)
    for value in response.register_values:
        encoder.add_16bit_uint(value)
    return int.from_bytes(encoder.crc.to_bytes(2, "little"), "big")


class _Dongle:
    """A local server that answers reads, with zeros unless told otherwise, or drops the connection at one of them."""

    def __init__(self) -> None:
        self.drop_at: int | None = None
        self.answers_writes = False
        self.values: dict[int, int] = {}  # holding registers that aren't zero
        self.seen: list[tuple[int, int]] = []

    async def __call__(self, reader, writer) -> None:
        framer = ServerFramer()
        request: Any  # the framer's type also covers errors and other messages
        try:
            while data := await reader.read(300):
                async for request in framer.decode(data):
                    if isinstance(request, WriteHoldingRegisterRequest):
                        self.seen.append((6, request.register))
                        if self.answers_writes:
                            response = request.expected_response()
                            response.inverter_serial_number = "SA1234G567"
                            response.data_adapter_serial_number = "WF1234G567"
                            response.padding = 0x8A
                            writer.write(response.encode())
                        continue
                    self.seen.append(
                        (request.transparent_function_code, request.base_register)
                    )
                    if request.base_register == self.drop_at:
                        return
                    response = request.expected_response()
                    response.inverter_serial_number = "SA1234G567"
                    response.data_adapter_serial_number = "WF1234G567"
                    first = request.base_register
                    holding = request.transparent_function_code == 3
                    response.register_values = [
                        self.values.get(r, 0) if holding else 0
                        for r in range(first, first + request.register_count)
                    ]
                    response.padding = 0x8A
                    response.check = _check(response)
                    writer.write(response.encode())
        finally:
            writer.close()


@pytest.fixture(name="dongle")
async def dongle_fixture(socket_enabled):
    """Serve on this computer only."""
    dongle = _Dongle()
    server = await asyncio.start_server(dongle, "127.0.0.1", 0)
    client = Client("127.0.0.1", server.sockets[0].getsockname()[1])
    client.command_builder = CommandBuilder(Model.HYBRID)
    client.plant.additional_holding_registers = [300]
    await client.connect()
    yield dongle, client
    await client.close()
    server.close()
