"""Settings outside the core blocks, such as battery pause, must be read again (HR 300-359)."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock

import pytest

from custom_components.givenergy_local.givenergy_modbus.client.client import Client
from custom_components.givenergy_local.givenergy_modbus.client.commands import (
    CommandBuilder,
    RegisterMap,
)
from custom_components.givenergy_local.givenergy_modbus.codec import PayloadEncoder
from custom_components.givenergy_local.givenergy_modbus.framer import ServerFramer
from custom_components.givenergy_local.givenergy_modbus.model.inverter import Model
from custom_components.givenergy_local.givenergy_modbus.pdu.read_registers import (
    ReadHoldingRegistersRequest,
)
from custom_components.givenergy_local.givenergy_modbus.pdu.write_registers import (
    WriteHoldingRegisterRequest,
)


def _client(additional: list[int], unanswered: tuple[int, ...] = ()) -> Client:
    client = Client("127.0.0.1", 8899)
    client.connected = True
    client.command_builder = CommandBuilder(Model.HYBRID)
    client.plant.additional_holding_registers = additional

    async def execute(requests, timeout, retries, return_exceptions=False):
        if any(r.base_register in unanswered for r in requests):
            raise asyncio.TimeoutError

    client.execute = AsyncMock(side_effect=execute)  # type: ignore[method-assign]
    return client


def _holding_reads(client: Client) -> list[int]:
    return [
        request.base_register
        for call in client.execute.await_args_list  # type: ignore[attr-defined]
        for request in call.args[0]
        if isinstance(request, ReadHoldingRegistersRequest)
    ]


async def test_full_refresh_reads_supported_additional_registers():
    client = _client([300])

    await client.refresh_plant(full_refresh=True)

    assert _holding_reads(client) == [0, 60, 300]


async def test_quick_refresh_does_not_read_additional_registers():
    client = _client([300])

    await client.refresh_plant(full_refresh=False)

    assert _holding_reads(client) == []


async def test_additional_registers_are_not_read_unless_detected():
    client = _client([])

    await client.refresh_plant(full_refresh=True)

    assert _holding_reads(client) == [0, 60]


async def test_a_missed_additional_read_does_not_fail_the_refresh():
    client = _client([300], unanswered=(300,))

    assert await client.refresh_plant(full_refresh=True) is client.plant
    assert client.plant.additional_holding_registers == [300]


async def test_a_missed_core_read_still_fails_the_refresh():
    client = _client([300], unanswered=(60,))

    with pytest.raises(asyncio.TimeoutError):
        await client.refresh_plant(full_refresh=True)


async def test_only_a_missed_reply_is_forgiven():
    """The coordinator's own time limit arrives as a cancellation and must get through."""
    client = _client([300])
    client.execute.side_effect = [None, asyncio.CancelledError]

    with pytest.raises(asyncio.CancelledError):
        await client.refresh_plant(full_refresh=True)


@pytest.mark.parametrize("known", [[], [300]], ids=["first time", "reconnect"])
async def test_detection_lists_supported_registers_once(monkeypatch, known):
    client = _client(known)
    monkeypatch.setattr(type(client.plant), "detect_batteries", lambda self: None)
    monkeypatch.setattr(
        type(client.plant),
        "inverter",
        property(lambda self: type("Inverter", (), {"model": Model.HYBRID})()),
    )

    await client.detect_plant()

    assert client.plant.additional_holding_registers == [300]
    # Only the probe itself reads the block while connecting.
    assert _holding_reads(client).count(300) == 1


async def test_additional_registers_are_asked_for_only_once():
    """The coordinator allows 10 s for a whole refresh, so retries go to the core reads."""
    client = _client([300], unanswered=(300,))

    await client.refresh_plant(full_refresh=True, retries=2)

    assert [c.kwargs["retries"] for c in client.execute.await_args_list] == [2, 0]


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
    """A local server that answers reads with zeros, or drops the connection at one of them."""

    def __init__(self) -> None:
        self.drop_at: int | None = None
        self.seen: list[tuple[int, int]] = []

    async def __call__(self, reader, writer) -> None:
        framer = ServerFramer()
        request: Any  # the framer's type also covers errors and other messages
        try:
            while data := await reader.read(300):
                async for request in framer.decode(data):
                    if isinstance(request, WriteHoldingRegisterRequest):
                        self.seen.append((6, request.register))
                        continue
                    self.seen.append(
                        (request.transparent_function_code, request.base_register)
                    )
                    if request.base_register == self.drop_at:
                        return
                    response = request.expected_response()
                    response.inverter_serial_number = "SA1234G567"
                    response.data_adapter_serial_number = "WF1234G567"
                    response.register_values = [0] * request.register_count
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


async def test_losing_the_connection_at_an_additional_read_allows_a_reconnect(dongle):
    server, client = dongle
    server.drop_at = 300
    await client.refresh_plant(True, max_batteries=1, timeout=0.5, retries=2)
    assert (3, 300) in server.seen
    assert not client.connected

    server.drop_at = None
    server.seen.clear()
    await client.connect()
    await client.refresh_plant(True, max_batteries=1, timeout=0.5, retries=0)

    assert server.seen.count((3, 300)) == 1
    assert not client.network_producer_task.done()


async def test_requests_from_a_lost_connection_are_never_sent_later(dongle):
    server, client = dongle
    await client.close()
    write = WriteHoldingRegisterRequest(RegisterMap.CHARGE_TARGET_SOC, 80)
    with pytest.raises(asyncio.TimeoutError):
        await client.send_request_and_await_response(write, timeout=0.1, retries=0)

    await client.connect()
    await client.refresh_plant(True, max_batteries=1, timeout=0.5, retries=0)

    assert (6, RegisterMap.CHARGE_TARGET_SOC) not in server.seen
    assert not client.network_producer_task.done()
