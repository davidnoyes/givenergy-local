"""Replies the client can't decode must not stop it reading the ones that follow."""

from __future__ import annotations

import asyncio
import logging

import pytest

from custom_components.givenergy_local.givenergy_modbus import framer
from custom_components.givenergy_local.givenergy_modbus.client.client import Client
from custom_components.givenergy_local.givenergy_modbus.exceptions import InvalidFrame
from custom_components.givenergy_local.givenergy_modbus.framer import ClientFramer
from custom_components.givenergy_local.givenergy_modbus.model.register import HR
from custom_components.givenergy_local.givenergy_modbus.pdu import (
    WriteHoldingRegisterRequest,
    WriteHoldingRegisterResponse,
)

# Replies as seen in an emulator, with made-up serial numbers
ENVELOPE = "595900010026010254423030303054303030000000000000001211"
SERIAL = "58585858585858585858"
REFUSED_116_AIO = bytes.fromhex(f"{ENVELOPE}90{SERIAL}0074006506ed")
REFUSED_116_HYBRID = bytes.fromhex(f"{ENVELOPE}86{SERIAL}0074006590e3")
REFUSED_110_AIO = bytes.fromhex(f"{ENVELOPE}90{SERIAL}006e0065272a")
REFUSED_5000_AIO = bytes.fromhex(f"{ENVELOPE}90{SERIAL}13880001c3b2")
ACCEPTED_110 = bytes.fromhex(f"{ENVELOPE}06{SERIAL}006e003270ba")

FUNCTION_CODE_OFFSET = 27


def _with_function_code(code: int) -> bytes:
    frame = bytearray(ACCEPTED_110)
    frame[FUNCTION_CODE_OFFSET] = code
    return bytes(frame)


def _cut_short() -> bytes:
    """Return a reply that ends early, with a header length to match."""
    frame = bytearray(ACCEPTED_110[:-4])
    frame[4:6] = (len(frame) - 6).to_bytes(2, "big")
    return bytes(frame)


def _dongle_status() -> bytes:
    """Return a status text that some dongles send every few minutes, unasked.

    It has the same main function code as the inverter's replies, but plain text inside,
    so the byte where a reply has its function code is a digit, such as "0" (0x30).
    """
    text = b",192.0.2.10,255.255.255.0,192.0.2.1\r\n\r\n"
    body = b"\x01\x02" + b"WF1234G567" + bytes(7) + text + b"\x12\x34"
    return b"\x59\x59\x00\x01" + len(body).to_bytes(2, "big") + body


# Not meant for us, so not worth a warning each time
IGNORED = {
    "dongle_status": _dongle_status(),
    "unknown_code": _with_function_code(0x55),
    "multiple_write": _with_function_code(0x10),
}
REPORTED = {
    "unknown_refusal": _with_function_code(0xD5),
    "cut_short": _cut_short(),
}
UNDECODABLE = {**IGNORED, **REPORTED}


async def _decode(data: bytes) -> list:
    return [message async for message in ClientFramer().decode(data)]


@pytest.mark.parametrize(
    ("frame", "register", "value"),
    [
        (REFUSED_116_AIO, 116, 101),
        (REFUSED_116_HYBRID, 116, 101),
        (REFUSED_110_AIO, 110, 101),
        (REFUSED_5000_AIO, 5000, 1),
    ],
)
async def test_refused_write_is_understood(frame, register, value):
    [message] = await _decode(frame)
    assert isinstance(message, WriteHoldingRegisterResponse)
    assert message.error
    assert (message.register, message.value) == (register, value)


@pytest.mark.parametrize("frame", IGNORED.values(), ids=IGNORED.keys())
async def test_unknown_frame_is_ignored_quietly(frame, caplog):
    caplog.set_level(logging.DEBUG)
    [message] = await _decode(frame + ACCEPTED_110)
    assert isinstance(message, WriteHoldingRegisterResponse)
    assert (message.register, message.value) == (110, 50)
    assert "Skipping a frame of an unknown type" in caplog.text
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_dongle_status_contents_are_not_logged(caplog):
    """The text holds the dongle's serial number and network addresses."""
    caplog.set_level(logging.DEBUG, logger=framer.__name__)
    asyncio.run(_decode(_dongle_status()))
    assert "192.0.2" not in caplog.text
    assert b"192.0.2".hex() not in caplog.text
    assert "WF1234G567" not in caplog.text


@pytest.mark.parametrize("frame", REPORTED.values(), ids=REPORTED.keys())
async def test_undecodable_frame_is_reported(frame):
    skipped, message = await _decode(frame + ACCEPTED_110)
    assert isinstance(skipped, InvalidFrame)
    assert skipped.frame == frame
    assert isinstance(message, WriteHoldingRegisterResponse)
    assert not message.error
    assert (message.register, message.value) == (110, 50)


@pytest.mark.parametrize(
    "first_reply",
    [REFUSED_110_AIO, *UNDECODABLE.values()],
    ids=["refused", *UNDECODABLE.keys()],
)
async def test_client_keeps_reading(first_reply, socket_enabled):
    """A bad first reply costs one retry, on the same connection."""
    connections = 0
    requests = 0

    async def serve(reader, writer):
        nonlocal connections, requests
        connections += 1
        while await reader.read(300):
            requests += 1
            writer.write(first_reply if requests == 1 else ACCEPTED_110)
            await writer.drain()
        writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    client = Client("127.0.0.1", server.sockets[0].getsockname()[1])
    await client.connect()
    try:
        response = await client.send_request_and_await_response(
            WriteHoldingRegisterRequest(110, 50), timeout=0.5, retries=1
        )
        assert not response.error
        assert not client.network_consumer_task.done()
        assert (connections, requests) == (1, 2)
        assert client.plant.register_caches[0x32][HR(110)] == 50
    finally:
        await client.close()
        server.close()


async def test_refused_value_is_not_stored(socket_enabled):
    """A refusal repeats the value that was asked for, which is not what the inverter holds."""

    async def serve(reader, writer):
        while await reader.read(300):
            writer.write(REFUSED_116_AIO)
            await writer.drain()
        writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    client = Client("127.0.0.1", server.sockets[0].getsockname()[1])
    await client.connect()
    try:
        with pytest.raises(asyncio.TimeoutError):
            await client.send_request_and_await_response(
                WriteHoldingRegisterRequest(116, 101), timeout=0.5, retries=1
            )
        assert not client.network_consumer_task.done()
        assert all(HR(116) not in c for c in client.plant.register_caches.values())
    finally:
        await client.close()
        server.close()
