"""Charge slot 2 is kept in different registers on newer inverters."""

from __future__ import annotations

from datetime import time

import pytest

from custom_components.givenergy_local.givenergy_modbus.model import TimeSlot
from custom_components.givenergy_local.givenergy_modbus.model.inverter import Inverter
from custom_components.givenergy_local.givenergy_modbus.model.register import HR
from custom_components.givenergy_local.givenergy_modbus.model.register_cache import (
    RegisterCache,
)

OLD = {HR(31): 1, HR(32): 4}  # what Gen 3 firmware 316 always holds there
NEW = {HR(243): 200, HR(244): 500}
OLD_SLOT = TimeSlot(start=time(0, 1), end=time(0, 4))
NEW_SLOT = TimeSlot(start=time(2), end=time(5))


def _slot(device_type: int, firmware: int, *registers: dict) -> TimeSlot | None:
    cache = RegisterCache({HR(0): device_type, HR(21): firmware})
    for values in registers:
        cache.update(values)
    return Inverter.from_registers(cache).charge_slot_2


@pytest.mark.parametrize(
    ("device_type", "firmware"),
    [
        (0x2001, 303),
        (0x2001, 316),
        (0x2003, 399),
        (0x8001, 600),  # All-in-One
        (0x8101, 100),  # high-voltage Gen 3
        (0x8301, 100),  # Gen 4
    ],
)
def test_newer_inverters_use_the_ten_slot_block(device_type, firmware):
    assert _slot(device_type, firmware, OLD, NEW) == NEW_SLOT


@pytest.mark.parametrize(
    ("device_type", "firmware"),
    [
        (0x2001, 302),  # Gen 3 before the ten slots
        (0x2001, 449),  # Gen 1
        (0x2001, 912),  # Gen 2
        (0x3001, 316),  # AC coupled
        (0x7001, 316),  # Gateway
        (0x8201, 316),  # three-phase, which keeps slot 2 elsewhere
    ],
)
def test_other_inverters_stay_as_they_were(device_type, firmware):
    assert _slot(device_type, firmware, OLD, NEW) == OLD_SLOT


@pytest.mark.parametrize("read", [{}, {HR(243): 200}, {HR(244): 500}])
def test_no_times_until_the_block_has_been_read(read):
    assert _slot(0x2001, 316, OLD, read) is None


def test_an_invalid_time_is_no_slot():
    assert _slot(0x2001, 316, OLD, {HR(243): 60, HR(244): 2359}) is None


async def test_slot_2_is_read_from_the_inverter(dongle):
    server, client = dongle
    clock = {35: 26, 36: 12, 37: 26}
    slots = {31: 1, 32: 4, 243: 200, 244: 500}
    server.values = {0: 0x2001, 21: 316, **clock, **slots}

    await client.detect_plant()
    assert client.plant.inverter.charge_slot_2 == NEW_SLOT

    server.values[243] = 130
    await client.refresh_plant(True, max_batteries=1)
    assert client.plant.inverter.charge_slot_2 == TimeSlot(
        start=time(1, 30), end=time(5)
    )


def test_nothing_read_yet():
    assert Inverter.from_registers(RegisterCache()).charge_slot_2 is None
