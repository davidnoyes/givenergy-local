"""What happens to requests and connections when the link to the dongle is lost."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from homeassistant.exceptions import HomeAssistantError
import pytest

from custom_components.givenergy_local.coordinator import (
    GivEnergyUpdateCoordinator,
    RecoveryState,
    RecoveryStateInfo,
)
from custom_components.givenergy_local.givenergy_modbus.client.commands import (
    RegisterMap,
)
from custom_components.givenergy_local.givenergy_modbus.exceptions import (
    CommunicationError,
)
from custom_components.givenergy_local.givenergy_modbus.pdu.read_registers import (
    ReadHoldingRegistersRequest,
)
from custom_components.givenergy_local.givenergy_modbus.pdu.write_registers import (
    WriteHoldingRegisterRequest,
)

WRITE = WriteHoldingRegisterRequest(RegisterMap.CHARGE_TARGET_SOC, 80)
WRITTEN = (6, RegisterMap.CHARGE_TARGET_SOC)


def _read(base: int) -> ReadHoldingRegistersRequest:
    return ReadHoldingRegistersRequest(
        slave_address=0x32, base_register=base, register_count=60
    )


async def _refresh(client) -> None:
    await client.refresh_plant(True, max_batteries=1, timeout=0.5, retries=0)


async def test_a_slow_close_leaves_a_new_connection_alone(dongle, monkeypatch):
    _, client = dongle
    release = asyncio.Event()
    monkeypatch.setattr(client.writer, "wait_closed", release.wait)
    closing = asyncio.create_task(client.close())
    await asyncio.sleep(0)
    assert not client.connected

    await client.connect()
    refreshing = asyncio.create_task(_refresh(client))
    await asyncio.sleep(0.1)
    release.set()
    await closing
    await refreshing

    assert client.connected
    assert not client.network_producer_task.done()
    assert not client.network_consumer_task.done()


async def test_a_failed_close_does_not_get_in_the_way_of_a_new_connection(
    dongle, monkeypatch
):
    _, client = dongle

    async def broken():
        raise ConnectionResetError

    monkeypatch.setattr(client.writer, "wait_closed", broken)
    await client.close()

    await client.connect()
    await _refresh(client)


async def test_a_connection_that_the_dongle_ends_is_cleaned_up(dongle):
    """The reader notices this and closes the client, so it must not cancel itself."""
    server, client = dongle
    reader, sender = client.network_consumer_task, client.network_producer_task
    server.drop_at = 0
    with pytest.raises(asyncio.TimeoutError):
        await client.execute([_read(0)], timeout=0.2, retries=0)

    assert not client.connected
    assert reader.done() and not reader.cancelled() and reader.exception() is None
    assert sender.done()


async def test_a_waiting_request_fails_clearly_when_the_connection_is_lost(dongle):
    server, client = dongle
    server.drop_at = 60
    first = asyncio.create_task(client.execute([_read(60)], timeout=0.5, retries=0))
    await asyncio.sleep(0)
    write = asyncio.create_task(client.execute([WRITE], timeout=0.5, retries=0))

    with pytest.raises(CommunicationError, match="closed"):
        await write
    with pytest.raises(asyncio.TimeoutError):
        await first
    assert WRITTEN not in server.seen


async def test_once_one_request_fails_the_rest_are_not_sent_later(dongle):
    """Otherwise a change could reach the inverter after it was reported as failed."""
    server, client = dongle
    server.drop_at = 60
    # Sent and never answered, the first would be tried again on the next connection.
    with pytest.raises(CommunicationError):
        await client.execute([_read(60), WRITE], timeout=0.5, retries=3)

    server.drop_at = None
    server.seen.clear()
    await client.connect()
    await asyncio.sleep(1)

    assert server.seen == []


async def test_a_request_that_was_given_up_on_is_not_sent(dongle):
    server, client = dongle
    first = asyncio.create_task(client.execute([_read(0)], timeout=0.5, retries=0))
    await asyncio.sleep(0)
    write = asyncio.create_task(client.execute([WRITE], timeout=0.5, retries=0))
    await asyncio.sleep(0.1)
    write.cancel()

    await first
    await client.execute([_read(60)], timeout=0.5, retries=0)

    assert server.seen == [(3, 0), (3, 60)]


async def test_commands_that_overlap_are_all_sent_in_order(dongle):
    """Two commands may write the same setting, and neither may cost the other its writes."""
    server, client = dongle
    server.answers_writes = True
    coordinator = GivEnergyUpdateCoordinator.__new__(GivEnergyUpdateCoordinator)
    coordinator.client = client
    coordinator.recovery = RecoveryStateInfo(state=RecoveryState.HEALTHY)
    coordinator.command_lock = asyncio.Lock()
    coordinator._shutdown_requested = False
    coordinator.async_request_refresh = AsyncMock()
    first = [
        WriteHoldingRegisterRequest(RegisterMap.ENABLE_CHARGE, 1),
        WriteHoldingRegisterRequest(RegisterMap.ENABLE_CHARGE_TARGET, 1),
        WRITE,
    ]
    second = [WriteHoldingRegisterRequest(RegisterMap.ENABLE_CHARGE, 0)]

    await asyncio.gather(coordinator.execute(first), coordinator.execute(second))

    assert server.seen == [
        (6, RegisterMap.ENABLE_CHARGE),
        (6, RegisterMap.ENABLE_CHARGE_TARGET),
        WRITTEN,
        (6, RegisterMap.ENABLE_CHARGE),
    ]


async def test_a_command_that_waited_is_not_sent_if_the_inverter_was_lost_meanwhile():
    coordinator = GivEnergyUpdateCoordinator.__new__(GivEnergyUpdateCoordinator)
    coordinator.client = SimpleNamespace(connected=True, execute=AsyncMock())
    coordinator.recovery = RecoveryStateInfo(state=RecoveryState.HEALTHY)
    coordinator.command_lock = asyncio.Lock()
    coordinator._shutdown_requested = False
    async with coordinator.command_lock:
        waiting = asyncio.create_task(coordinator.execute([WRITE]))
        await asyncio.sleep(0)
        coordinator.recovery.state = RecoveryState.UNAVAILABLE

    with pytest.raises(HomeAssistantError, match="Cannot execute"):
        await waiting
    coordinator.client.execute.assert_not_called()


async def test_a_replaced_request_fails_clearly(dongle):
    _, client = dongle
    first = asyncio.create_task(client.execute([WRITE], timeout=0.5, retries=0))
    await asyncio.sleep(0.1)
    second = asyncio.create_task(client.execute([WRITE], timeout=0.1, retries=0))

    with pytest.raises(CommunicationError, match="newer"):
        await first
    with pytest.raises(asyncio.TimeoutError):  # this dongle ignores writes
        await second


async def test_a_socket_that_will_not_close_is_cut_off(dongle, monkeypatch):
    """The dongle has few connection slots, so an abandoned socket must not keep one."""
    _, client = dongle
    transport = client.writer.transport
    monkeypatch.setattr(client.writer, "wait_closed", asyncio.Event().wait)
    abort = MagicMock(wraps=transport.abort)
    monkeypatch.setattr(
        client.writer, "_transport", MagicMock(wraps=transport, abort=abort)
    )

    with pytest.raises(TimeoutError):
        async with asyncio.timeout(0.05):
            await client.close()

    abort.assert_called_once()


async def test_replacing_a_request_that_nobody_waits_for_is_quiet(dongle):
    """Home Assistant logs an error for every exception that is never looked at."""
    _, client = dongle
    first = asyncio.create_task(client.execute([_read(0)], timeout=0.5, retries=0))
    await asyncio.sleep(0)
    given_up = asyncio.create_task(client.execute([WRITE], timeout=0.5, retries=0))
    await asyncio.sleep(0.1)
    given_up.cancel()  # while it is still waiting to be sent
    await first
    key = WRITE.expected_response().shape_hash()
    left_over = client.expected_responses[key]
    assert not left_over.done()

    with pytest.raises(asyncio.TimeoutError):
        await client.execute([WRITE], timeout=0.1, retries=0)

    assert left_over.done()
    assert not left_over._log_traceback  # what asyncio goes by


async def test_a_new_connection_starts_without_the_rest_of_an_old_frame(dongle):
    server, client = dongle
    # The start of a 158 byte frame, cut off by the end of the connection.
    async for _ in client.framer.decode(
        bytes.fromhex("59590001009e0102") + b"WF1234G567" + bytes(20)
    ):
        pass
    await client.close()

    await client.connect()
    await _refresh(client)

    assert len(server.seen) == len(set(server.seen))


@pytest.mark.parametrize("lost", ["shut down", "disconnected"])
async def test_waiting_commands_are_refused_at_once_when_there_is_no_connection(lost):
    coordinator = GivEnergyUpdateCoordinator.__new__(GivEnergyUpdateCoordinator)
    coordinator.client = SimpleNamespace(
        execute=AsyncMock(), connected=lost != "disconnected"
    )
    coordinator.recovery = RecoveryStateInfo(state=RecoveryState.HEALTHY)
    coordinator.command_lock = asyncio.Lock()
    coordinator._shutdown_requested = lost == "shut down"

    with pytest.raises(HomeAssistantError, match="not connected"):
        await coordinator.execute([WRITE])
    coordinator.client.execute.assert_not_called()
