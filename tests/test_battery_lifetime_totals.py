"""Tests for the lifetime battery totals, whose source registers restart at 6553.6 kWh."""

from __future__ import annotations

import itertools
from types import SimpleNamespace

import pytest

from custom_components.givenergy_local.battery_totals import lifetime_totals
from custom_components.givenergy_local.givenergy_modbus.model.inverter import Model
from custom_components.givenergy_local import sensor as sensor_platform
from custom_components.givenergy_local.sensor import (
    BatteryLifetimeChargeSensor,
    BatteryLifetimeDischargeSensor,
    BatteryLifetimeSensor,
    _has_lifetime_totals,
)


@pytest.mark.parametrize(
    ("charge", "discharge", "throughput", "expected"),
    [
        # Published recordings (dewet22/givenergy-modbus): an AC inverter with one
        # battery, a Gen 2 hybrid, and an AC inverter with two batteries.
        (3161.3, 2528.5, 5689.8, (3161.3, 2528.5)),
        (3653.2, 3744.5, 7397.7, (3653.2, 3744.5)),
        (3175.0, 2200.3, 18482.5, (9728.6, 8753.9)),
        # A Gen 3 hybrid on firmware 316, each total having restarted once.
        (2237.6, 1921.5, 17266.3, (8791.2, 8475.1)),
        # The first recording's ratio, carried on past one restart of the charge total.
        (446.4, 5598.6, 12598.6, (7000.0, 5598.6)),
        # A new system: nothing taken out yet.
        (4.2, 0.0, 4.2, (4.2, 0.0)),
    ],
)
def test_real_readings(charge, discharge, throughput, expected):
    assert lifetime_totals(charge, discharge, throughput) == expected


def _read(charge, discharge):
    """Return the totals from what the registers would show, all in 0.1 kWh."""
    return lifetime_totals(
        (charge % 65536) / 10, (discharge % 65536) / 10, (charge + discharge) / 10
    )


@pytest.mark.parametrize("efficiency", [0.76, 0.7998, 0.9, 0.96, 1.0, 1.025, 1.04])
def test_exact_through_many_restarts(efficiency):
    """The totals are right at every point up to 38 MWh in."""
    for charge in range(1, 380_000, 37):
        discharge = int(charge * efficiency)
        assert _read(charge, discharge) == (charge / 10, discharge / 10)


@pytest.mark.parametrize("efficiency", [0.76, 0.7998, 0.9, 0.96, 1.0, 1.025, 1.04])
def test_never_wrong_after_very_heavy_use(efficiency):
    """Once two answers look believable, show unknown and never the wrong one."""
    results = set()
    for charge in range(380_000, 3_000_000, 997):
        discharge = int(charge * efficiency)
        result = _read(charge, discharge)
        assert result in (None, (charge / 10, discharge / 10))
        results.add(result is None)
    assert True in results


@pytest.mark.parametrize("late", [-9, 9])
def test_readings_taken_either_side_of_a_restart(late):
    """The throughput may be read just before or after a counter restarts."""
    for charge in range(65536 - 20, 65536 + 20):
        discharge = 62_000
        assert lifetime_totals(
            (charge % 65536) / 10, discharge / 10, (charge + discharge + late) / 10
        ) == (charge / 10, discharge / 10)


@pytest.mark.parametrize(
    ("charge", "discharge", "throughput"),
    [
        (None, 1.0, 1.0),
        (1.0, None, 1.0),
        (1.0, 1.0, None),
        (0.0, 0.0, 29628.5),  # firmware that doesn't fill in the registers
        (0.0, 0.0, 0.0),
        (2237.6, 1921.5, 17268.0),  # more than 1 kWh out of step
        (2237.6, 1921.5, 0.0),  # throughput smaller than its parts
        (2237.6, 100.0, 2237.6 + 100.0 + 6553.6),  # no believable split
    ],
)
def test_unknown_when_the_numbers_do_not_fit(charge, discharge, throughput):
    assert lifetime_totals(charge, discharge, throughput) is None


def test_unknown_when_more_than_one_split_is_believable():
    """After enough use, two different splits can both look reasonable."""
    charge, discharge = 1_500_000, 1_380_000
    assert _read(charge, discharge) is None


def _plant(model=Model.HYBRID, batteries=1, charge=2237.6, discharge=1921.5):
    return SimpleNamespace(
        inverter=SimpleNamespace(model=model, e_battery_throughput_total=17266.3),
        batteries=[
            SimpleNamespace(e_charge_total=charge, e_discharge_total=discharge)
            for _ in range(batteries)
        ],
    )


def _values(plant):
    values = []
    for cls in (BatteryLifetimeChargeSensor, BatteryLifetimeDischargeSensor):
        sensor = cls.__new__(cls)
        sensor.coordinator = SimpleNamespace(data=plant)
        values.append(sensor.native_value)
    return values


def test_sensors_show_the_same_totals_however_many_batteries():
    assert _values(_plant(batteries=1)) == [8791.2, 8475.1]
    assert _values(_plant(batteries=3)) == [8791.2, 8475.1]


def test_sensors_are_unknown_without_a_usable_reading():
    assert _values(_plant(batteries=0)) == [None, None]
    assert _values(_plant(charge=None)) == [None, None]


def test_only_added_where_the_registers_are_known_to_work():
    assert _has_lifetime_totals(_plant())
    assert _has_lifetime_totals(_plant(model=Model.AC))
    assert _has_lifetime_totals(_plant(charge=None, discharge=None))
    assert not _has_lifetime_totals(_plant(batteries=0))
    assert not _has_lifetime_totals(_plant(charge=0.0, discharge=0.0))
    for model in set(Model) - {Model.HYBRID, Model.AC}:
        assert not _has_lifetime_totals(_plant(model=model))


@pytest.mark.parametrize(
    ("counters", "expected"),
    [({}, 2), ({"charge": 0.0, "discharge": 0.0}, 0)],
)
async def test_setup_adds_the_sensors_only_when_supported(
    monkeypatch, counters, expected
):
    plant = _plant(**counters)
    plant.inverter.serial_number = "INVERTER"
    for battery in plant.batteries:
        battery.serial_number = "BATTERY"
        battery.bms_firmware_version = 3022
        battery.cap_design2 = 186.0
    monkeypatch.setattr(
        sensor_platform, "get_coordinator", lambda _: SimpleNamespace(data=plant)
    )
    added = []

    await sensor_platform.async_setup_entry(None, None, added.extend)

    lifetime = [e for e in added if isinstance(e, BatteryLifetimeSensor)]
    assert len(lifetime) == expected
    assert len(added) > len(lifetime)


def test_new_sensors_do_not_reuse_an_existing_identifier():
    keys = [
        d.key
        for d in itertools.chain(
            sensor_platform._BASIC_INVERTER_SENSORS,
            sensor_platform._BASIC_BATTERY_SENSORS,
            sensor_platform._BATTERY_CAPACITY_SENSORS,
            [
                sensor_platform._BATTERY_LIFETIME_CHARGE_SENSOR,
                sensor_platform._BATTERY_LIFETIME_DISCHARGE_SENSOR,
            ],
        )
    ]
    assert len(keys) == len(set(keys))
