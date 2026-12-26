"""The slot sensors must be on for the whole slot, also when it reaches midnight."""

from __future__ import annotations

from datetime import UTC, datetime, time
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest

from custom_components.givenergy_local import binary_sensor
from custom_components.givenergy_local.binary_sensor import (
    InverterChargeSlotBinarySensor,
)
from custom_components.givenergy_local.givenergy_modbus.model import TimeSlot


@pytest.fixture(name="sensor")
def sensor_fixture():
    """A sensor with a slot that each test can set."""
    data = SimpleNamespace(serial_number="SA1234G567", charge_slot_1=None)
    with patch.object(InverterChargeSlotBinarySensor, "data", data):
        sensor = InverterChargeSlotBinarySensor.__new__(InverterChargeSlotBinarySensor)
        sensor.hass = None
        sensor.entity_description = binary_sensor._CHARGE_SLOT_BINARY_SENSORS[0]
        yield sensor


def _at(clock: str) -> datetime:
    return datetime.fromisoformat(f"2026-12-24T{clock}")


@pytest.mark.parametrize(
    ("start", "end", "clock", "is_on", "next_change"),
    [
        # Within one day
        ("04:00", "07:00", "03:59:59", False, "24 04:00"),
        ("04:00", "07:00", "04:00:00", True, "24 07:00"),
        ("04:00", "07:00", "06:59:59", True, "24 07:00"),
        ("04:00", "07:00", "07:00:00", False, "25 04:00"),
        ("00:00", "05:00", "00:00:00", True, "24 05:00"),
        ("00:00", "05:00", "23:59:59", False, "25 00:00"),
        # Up to midnight
        ("22:00", "00:00", "21:59:59", False, "24 22:00"),
        ("22:00", "00:00", "22:00:00", True, "25 00:00"),
        ("22:00", "00:00", "23:59:59", True, "25 00:00"),
        ("22:00", "00:00", "00:00:00", False, "24 22:00"),
        # Past midnight
        ("23:30", "05:30", "12:00:00", False, "24 23:30"),
        ("23:30", "05:30", "23:30:00", True, "25 05:30"),
        ("23:30", "05:30", "00:00:00", True, "24 05:30"),
        ("23:30", "05:30", "05:29:59", True, "24 05:30"),
        ("23:30", "05:30", "05:30:00", False, "24 23:30"),
    ],
)
def test_state_and_next_change(sensor, start, end, clock, is_on, next_change):
    sensor.data.charge_slot_1 = TimeSlot(
        time.fromisoformat(start), time.fromisoformat(end)
    )
    with (
        patch.object(binary_sensor.dt, "now", return_value=_at(clock)),
        patch.object(binary_sensor, "async_track_point_in_time") as track,
    ):
        assert sensor.is_on is is_on
        sensor._schedule_next_update()

    assert track.call_args.args[2].strftime("%d %H:%M") == next_change


@pytest.mark.parametrize(
    ("now_utc", "next_change_utc"),
    [
        ("2026-10-24T23:10", "2026-10-25T00:30"),  # 00:10 BST, before the first 01:30
        (
            "2026-10-25T01:10",
            "2026-10-25T01:30",
        ),  # 01:10 GMT, the hour that comes twice
        ("2026-10-25T01:30", "2026-10-25T23:30"),  # 01:30 GMT
        ("2026-03-29T00:10", "2026-03-29T01:30"),  # 01:30 is skipped, so 02:30 BST
        ("2026-03-29T01:30", "2026-03-29T22:30"),  # 02:30 BST
    ],
)
def test_the_next_change_is_in_the_future_when_the_clocks_change(
    sensor, now_utc, next_change_utc
):
    sensor.data.charge_slot_1 = TimeSlot(time(23, 30), time(1, 30))
    now = datetime.fromisoformat(f"{now_utc}+00:00").astimezone(
        ZoneInfo("Europe/London")
    )
    with (
        patch.object(binary_sensor.dt, "now", return_value=now),
        patch.object(binary_sensor, "async_track_point_in_time") as track,
    ):
        sensor._schedule_next_update()

    assert track.call_args.args[2].astimezone(UTC) == datetime.fromisoformat(
        f"{next_change_utc}+00:00"
    )


@pytest.mark.parametrize("slot", [None, TimeSlot(time(0), time(0))])
def test_no_slot_is_off_and_needs_no_timer(sensor, slot):
    sensor.data.charge_slot_1 = slot
    with patch.object(binary_sensor, "async_track_point_in_time") as track:
        assert sensor.is_on is False
        sensor._schedule_next_update()

    track.assert_not_called()
