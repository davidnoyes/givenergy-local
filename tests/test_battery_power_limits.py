"""Battery power limits: watts shown to the user, percentage of battery capacity written."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.givenergy_local.givenergy_modbus.model.inverter import (
    Generation,
    Model,
)
from custom_components.givenergy_local.number import (
    InverterBatteryChargeLimitNumber,
    InverterBatteryDischargeLimitNumber,
)

ENTITIES = [
    (InverterBatteryChargeLimitNumber, "battery_charge_limit", 111),
    (InverterBatteryDischargeLimitNumber, "battery_discharge_limit", 112),
]

ALL_IN_ONE = ("8001", 620)
ALL_IN_ONE_5KW = ("8003", 620)
GEN1_HYBRID = ("2001", 449)
GEN3_HYBRID = ("2001", 316)
HV_GEN3_HYBRID = ("8102", 316)


def _number(cls, key, device, capacity=52, raw=50):
    device_type_code, firmware = device
    inverter = MagicMock(
        serial_number="AB1234C567",
        device_type_code=device_type_code,
        model=Model(device_type_code or "2001"),
        generation=Generation(firmware),
        battery_capacity=capacity,
    )
    inverter.model_dump.return_value = {key: raw}
    coordinator = SimpleNamespace(
        data=SimpleNamespace(inverter=inverter), execute=AsyncMock()
    )
    return cls(coordinator, MagicMock())


@pytest.mark.parametrize(("cls", "key", "register"), ENTITIES)
@pytest.mark.parametrize(
    ("device", "max_watts"),
    [
        (ALL_IN_ONE, 6000),
        (GEN1_HYBRID, 1331),
        (GEN3_HYBRID, 1331),
        (HV_GEN3_HYBRID, 1331),
        ((None, 316), 1331),
    ],
)
def test_maximum(cls, key, register, device, max_watts):
    number = _number(cls, key, device)
    assert number.native_max_value == max_watts
    assert number.native_value == max_watts  # raw 50 is the most the battery allows


@pytest.mark.parametrize(("cls", "key", "register"), ENTITIES)
@pytest.mark.parametrize(
    ("device", "capacity", "watts", "raw"),
    [
        (ALL_IN_ONE, 52, 0, 0),
        (ALL_IN_ONE, 52, 100, 0),  # less than one step
        (ALL_IN_ONE, 52, 1000, 6),
        (ALL_IN_ONE, 52, 1331, 8),  # the maximum offered up to 2.9.0, which wrote 49
        (ALL_IN_ONE_5KW, 52, 1000, 6),
        (ALL_IN_ONE, 52, 3000, 18),
        (ALL_IN_ONE, 52, 6000, 50),
        (GEN3_HYBRID, 186, 0, 0),
        (GEN3_HYBRID, 186, 1000, 10),
        (GEN3_HYBRID, 186, 3600, 50),
    ],
)
async def test_written_value(cls, key, register, device, capacity, watts, raw):
    number = _number(cls, key, device, capacity)
    await number.async_set_native_value(watts)
    [request] = number.coordinator.execute.await_args.args[0]
    assert (request.register, request.value) == (register, raw)


def test_all_in_one_reads_back_close_to_what_was_set():
    cls, key, _ = ENTITIES[0]
    number = _number(cls, key, ALL_IN_ONE)
    for watts in range(200, 6001, 100):
        raw = number.watts_to_api_value(watts)
        shown = _number(cls, key, ALL_IN_ONE, raw=raw).native_value
        assert 0 <= watts - shown <= number.battery_power_step + 1
