"""Charge/discharge slot 1 time entities: one register per end, write-safe, HHMM encoded.

Predbat drives timed charge and discharge by writing each slot end as its own time entity
(alongside the enable_charge / enable_discharge switches), so each write must touch only
its own register and leave the other end of the slot unchanged.
"""

from datetime import time
from types import SimpleNamespace

import pytest

from custom_components.givenergy_local.givenergy_modbus.client.commands import (
    CommandBuilder,
)
from custom_components.givenergy_local.givenergy_modbus.model import TimeSlot
from custom_components.givenergy_local.givenergy_modbus.pdu.write_registers import (
    WRITE_SAFE_REGISTERS,
    WriteHoldingRegisterRequest,
)
from custom_components.givenergy_local.time import (
    _GENERIC_ENTITIES,
    InverterTimeslotSensor,
)


def _sensor(description, inverter):
    sensor = InverterTimeslotSensor.__new__(InverterTimeslotSensor)
    sensor.entity_description = description
    sensor.coordinator = SimpleNamespace(data=SimpleNamespace(inverter=inverter))
    return sensor


@pytest.mark.parametrize(
    ("command", "register"),
    [
        (CommandBuilder.set_charge_slot_1_start, 94),
        (CommandBuilder.set_charge_slot_1_end, 95),
        (CommandBuilder.set_discharge_slot_1_start, 56),
        (CommandBuilder.set_discharge_slot_1_end, 57),
    ],
    ids=["charge_start", "charge_end", "discharge_start", "discharge_end"],
)
def test_slot_time_writes_one_safe_register(command, register):
    requests = command(time(23, 30))
    assert len(requests) == 1
    request = requests[0]
    assert isinstance(request, WriteHoldingRegisterRequest)
    assert request.register == register
    assert request.register in WRITE_SAFE_REGISTERS
    assert request.value == 2330
    request.ensure_valid_state()

    cleared = command(None)[0]
    assert (cleared.register, cleared.value) == (register, 0)


def test_slot_time_entities_read_each_end():
    by_key = {d.key: d for d in _GENERIC_ENTITIES}
    assert set(by_key) == {
        "charge_slot_1_start",
        "charge_slot_1_end",
        "discharge_slot_1_start",
        "discharge_slot_1_end",
    }
    data = SimpleNamespace(
        charge_slot_1=TimeSlot(start=time(4, 0), end=time(7, 0)),
        discharge_slot_1=TimeSlot(start=time(16, 0), end=time(19, 0)),
    )
    expected = {
        "charge_slot_1_start": time(4, 0),
        "charge_slot_1_end": time(7, 0),
        "discharge_slot_1_start": time(16, 0),
        "discharge_slot_1_end": time(19, 0),
    }
    for key, value in expected.items():
        sensor = _sensor(by_key[key], data)
        assert sensor.native_value == value


def test_slot_time_entity_unknown_when_slot_invalid():
    """An out-of-range slot decodes as None (v2.7.1); the entity is unknown, not an error."""
    sensor = _sensor(_GENERIC_ENTITIES[0], SimpleNamespace(charge_slot_1=None))
    assert sensor.native_value is None
