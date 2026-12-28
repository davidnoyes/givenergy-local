"""Home Assistant sensor descriptions."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.util import dt as dt_util

from .battery_totals import lifetime_totals
from .const import Icon
from .coordinator import GivEnergyUpdateCoordinator
from .entity import BatteryEntity, InverterEntity
from .givenergy_modbus.model.inverter import Model
from .givenergy_modbus.model.plant import Plant
from .runtime import get_coordinator


@dataclass(frozen=True)
class MappedSensorEntityDescription(SensorEntityDescription):
    """Sensor description providing a lookup key to obtain the value."""

    ge_modbus_key: str | None = None


_BASIC_INVERTER_SENSORS = [
    SensorEntityDescription(
        key="e_pv_total",
        name="PV Energy Total",
        icon=Icon.PV,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    ),
    SensorEntityDescription(
        key="p_pv1",
        name="PV Power (String 1)",
        icon=Icon.PV,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
    ),
    SensorEntityDescription(
        key="p_pv2",
        name="PV Power (String 2)",
        icon=Icon.PV,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
    ),
    SensorEntityDescription(
        key="e_grid_in_day",
        name="Grid Import Today",
        icon=Icon.GRID_IMPORT,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    ),
    SensorEntityDescription(
        key="e_grid_in_total",
        name="Grid Import Total",
        icon=Icon.GRID_IMPORT,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    ),
    SensorEntityDescription(
        key="e_grid_out_day",
        name="Grid Export Today",
        icon=Icon.GRID_EXPORT,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    ),
    SensorEntityDescription(
        key="e_grid_out_total",
        name="Grid Export Total",
        icon=Icon.GRID_EXPORT,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    ),
    SensorEntityDescription(
        key="e_inverter_out_day",
        name="Inverter Output Today",
        icon=Icon.INVERTER,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    ),
    SensorEntityDescription(
        key="e_inverter_out_total",
        name="Inverter Output Total",
        icon=Icon.INVERTER,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    ),
    SensorEntityDescription(
        key="p_inverter_out",
        name="Inverter Output Power",
        icon=Icon.INVERTER,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
    ),
    SensorEntityDescription(
        key="e_battery_charge_day",
        name="Battery Charge Today",
        icon=Icon.BATTERY_PLUS,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    ),
    SensorEntityDescription(
        key="e_battery_discharge_day",
        name="Battery Discharge Today",
        icon=Icon.BATTERY_MINUS,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    ),
    SensorEntityDescription(
        key="e_battery_throughput_total",
        name="Battery Throughput Total",
        icon=Icon.BATTERY,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    ),
    SensorEntityDescription(
        key="p_load_demand",
        name="Consumption Power",
        icon=Icon.AC,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
    ),
    SensorEntityDescription(
        key="p_grid_out",
        name="Grid Export Power",
        icon=Icon.GRID_EXPORT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
    ),
    SensorEntityDescription(
        key="v_battery",
        name="Battery Voltage",
        icon=Icon.BATTERY,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
    ),
    SensorEntityDescription(
        key="p_battery",
        name="Battery Power",
        icon=Icon.BATTERY,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
    ),
    SensorEntityDescription(
        key="p_eps_backup",
        name="Inverter EPS Backup Power",
        icon=Icon.EPS,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
    ),
    SensorEntityDescription(
        key="battery_percent",
        name="Battery Percent",
        icon=Icon.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        device_class=SensorDeviceClass.BATTERY,
        native_unit_of_measurement=PERCENTAGE,
    ),
    SensorEntityDescription(
        key="temp_battery",
        name="Battery Temperature",
        icon=Icon.BATTERY_TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    ),
    SensorEntityDescription(
        key="v_ac1",
        name="Grid Voltage",
        icon=Icon.AC,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
    ),
    SensorEntityDescription(
        key="f_ac1",
        name="Grid Frequency",
        icon=Icon.AC,
        device_class=SensorDeviceClass.FREQUENCY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
    ),
    SensorEntityDescription(
        key="temp_inverter_heatsink",
        name="Inverter Heatsink Temperature",
        icon=Icon.TEMPERATURE,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    ),
    SensorEntityDescription(
        key="temp_charger",
        name="Inverter Charger Temperature",
        icon=Icon.TEMPERATURE,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    ),
]

_PV_ENERGY_TODAY_SENSOR = SensorEntityDescription(
    key="e_pv_day",
    name="PV Energy Today",
    icon=Icon.PV,
    device_class=SensorDeviceClass.ENERGY,
    state_class=SensorStateClass.TOTAL_INCREASING,
    native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
)

_PV_POWER_SENSOR = SensorEntityDescription(
    key="p_pv",
    name="PV Power",
    icon=Icon.PV,
    device_class=SensorDeviceClass.POWER,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfPower.WATT,
)

_CONSUMPTION_TODAY_SENSOR = SensorEntityDescription(
    key="e_consumption_today",
    name="Consumption Today",
    icon=Icon.AC,
    device_class=SensorDeviceClass.ENERGY,
    state_class=SensorStateClass.TOTAL_INCREASING,
    native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
)

_CONSUMPTION_TOTAL_SENSOR = SensorEntityDescription(
    key="e_consumption_consumption",
    name="Consumption Total",
    icon=Icon.AC,
    device_class=SensorDeviceClass.ENERGY,
    state_class=SensorStateClass.TOTAL_INCREASING,
    native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
)

_BATTERY_MODE_SENSOR = SensorEntityDescription(
    key="battery_mode_description",
    name="Battery Mode",
    icon=Icon.BATTERY,
)

_RECOVERY_STATE_SENSOR = SensorEntityDescription(
    key="recovery_state",
    name="Recovery State",
    icon=Icon.BATTERY_PAUSE,
    entity_category=EntityCategory.DIAGNOSTIC,
)

_INVERTER_CLOCK_SENSOR = SensorEntityDescription(
    key="system_time",
    name="Inverter Clock",
    icon=Icon.CLOCK,
    device_class=SensorDeviceClass.TIMESTAMP,
    entity_category=EntityCategory.DIAGNOSTIC,
)

_INVERTER_CLOCK_DRIFT_SENSOR = SensorEntityDescription(
    key="system_time_drift",
    name="Inverter Clock Drift",
    icon=Icon.CLOCK_DRIFT,
    device_class=SensorDeviceClass.DURATION,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTime.SECONDS,
    entity_category=EntityCategory.DIAGNOSTIC,
)

_BATTERY_LIFETIME_CHARGE_SENSOR = SensorEntityDescription(
    key="e_battery_charge_lifetime",
    name="Battery Lifetime Charge",
    icon=Icon.BATTERY_PLUS,
    device_class=SensorDeviceClass.ENERGY,
    state_class=SensorStateClass.TOTAL_INCREASING,
    native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
)

_BATTERY_LIFETIME_DISCHARGE_SENSOR = SensorEntityDescription(
    key="e_battery_discharge_lifetime",
    name="Battery Lifetime Discharge",
    icon=Icon.BATTERY_MINUS,
    device_class=SensorDeviceClass.ENERGY,
    state_class=SensorStateClass.TOTAL_INCREASING,
    native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
)

_BASIC_BATTERY_SENSORS = [
    MappedSensorEntityDescription(
        key="battery_soc",
        name="Battery Charge",
        icon=Icon.BATTERY,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        ge_modbus_key="soc",
    ),
    MappedSensorEntityDescription(
        key="battery_num_cycles",
        name="Battery Cycles",
        icon=Icon.BATTERY_CYCLES,
        state_class=SensorStateClass.TOTAL_INCREASING,
        ge_modbus_key="num_cycles",
    ),
    MappedSensorEntityDescription(
        key="v_battery_out",
        name="Battery Output Voltage",
        icon=Icon.DC,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        ge_modbus_key="v_out",
    ),
    MappedSensorEntityDescription(
        key="battery_design_capacity_ah",
        name="Battery Design Capacity",
        icon=Icon.BATTERY_CHARGING,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="Ah",
        ge_modbus_key="cap_design2",
    ),
    MappedSensorEntityDescription(
        key="battery_calibrated_capacity_ah",
        name="Battery Calibrated Capacity",
        icon=Icon.BATTERY_CHARGING,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="Ah",
        ge_modbus_key="cap_calibrated",
    ),
    MappedSensorEntityDescription(
        key="battery_remaining_capacity_ah",
        name="Battery Remaining Capacity",
        icon=Icon.BATTERY_CHARGING,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="Ah",
        ge_modbus_key="cap_remaining",
    ),
    MappedSensorEntityDescription(
        key="battery_temperature",
        name="Battery Temperature",
        icon=Icon.BATTERY_TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        ge_modbus_key="t_bms_mosfet",
    ),
    MappedSensorEntityDescription(
        key="battery_e_discharge_total",
        name="Battery Discharge Total",
        icon=Icon.BATTERY_MINUS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        ge_modbus_key="e_discharge_total",
    ),
    MappedSensorEntityDescription(
        key="battery_e_charge_total",
        name="Battery Charge Total",
        icon=Icon.BATTERY_PLUS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        ge_modbus_key="e_charge_total",
    ),
]

_BATTERY_RESERVE_SENSOR_AH = MappedSensorEntityDescription(
    key="battery_reserve_capacity_ah",
    name="Battery Reserve Capacity",
    icon=Icon.BATTERY_CHARGING,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement="Ah",
)

_BATTERY_RESERVE_SENSOR_KWH = MappedSensorEntityDescription(
    key="battery_reserve_capacity",
    name="Battery Reserve Capacity",
    icon=Icon.BATTERY_CHARGING,
    device_class=SensorDeviceClass.ENERGY,
    state_class=SensorStateClass.TOTAL,
    native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
)

_BATTERY_RUNTIME_SENSOR = MappedSensorEntityDescription(
    key="battery_runtime",
    name="Battery Runtime",
    icon=Icon.BATTERY_PAUSE,
    device_class=SensorDeviceClass.DURATION,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfTime.SECONDS,
)

_BATTERY_CAPACITY_SENSORS = [
    MappedSensorEntityDescription(
        key="battery_design_capacity",
        name="Battery Design Capacity",
        icon=Icon.BATTERY_CHARGING,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        ge_modbus_key="cap_design2",
    ),
    MappedSensorEntityDescription(
        key="battery_calibrated_capacity",
        name="Battery Calibrated Capacity",
        icon=Icon.BATTERY_CHARGING,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        ge_modbus_key="cap_calibrated",
    ),
    MappedSensorEntityDescription(
        key="battery_remaining_capacity",
        name="Battery Remaining Capacity",
        icon=Icon.BATTERY_CHARGING,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        ge_modbus_key="cap_remaining",
    ),
]

_BATTERY_CELLS_VOLTAGE_SENSOR = MappedSensorEntityDescription(
    key="v_battery_cells_sum",
    name="Battery Cells Voltage",
    icon=Icon.DC,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfElectricPotential.VOLT,
    ge_modbus_key="v_cells_sum",
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add sensors for passed config_entry in HA."""
    coordinator: GivEnergyUpdateCoordinator = get_coordinator(config_entry)

    entities: list[SensorEntity] = []

    # Add basic inverter sensors that map directly to registers.
    entities.extend(
        [
            InverterBasicSensor(coordinator, config_entry, entity_description)
            for entity_description in _BASIC_INVERTER_SENSORS
        ]
    )

    # Add other inverter sensors that require more customization
    # (e.g. sensors that derive values from several registers).
    entities.extend(
        [
            PVEnergyTodaySensor(
                coordinator, config_entry, entity_description=_PV_ENERGY_TODAY_SENSOR
            ),
            PVPowerSensor(
                coordinator, config_entry, entity_description=_PV_POWER_SENSOR
            ),
            ConsumptionTodaySensor(
                coordinator, config_entry, entity_description=_CONSUMPTION_TODAY_SENSOR
            ),
            ConsumptionTotalSensor(
                coordinator, config_entry, entity_description=_CONSUMPTION_TOTAL_SENSOR
            ),
            BatteryModeSensor(
                coordinator, config_entry, entity_description=_BATTERY_MODE_SENSOR
            ),
            RecoveryStateSensor(
                coordinator, config_entry, entity_description=_RECOVERY_STATE_SENSOR
            ),
            InverterClockSensor(
                coordinator, config_entry, entity_description=_INVERTER_CLOCK_SENSOR
            ),
            InverterClockDriftSensor(
                coordinator,
                config_entry,
                entity_description=_INVERTER_CLOCK_DRIFT_SENSOR,
            ),
        ]
    )

    if _has_lifetime_totals(coordinator.data):
        entities.extend(
            [
                BatteryLifetimeChargeSensor(
                    coordinator, config_entry, _BATTERY_LIFETIME_CHARGE_SENSOR
                ),
                BatteryLifetimeDischargeSensor(
                    coordinator, config_entry, _BATTERY_LIFETIME_DISCHARGE_SENSOR
                ),
            ]
        )

    # Add battery sensors
    for batt_num in range(len(coordinator.data.batteries)):
        entities.extend(
            [
                BatteryBasicSensor(
                    coordinator, config_entry, entity_description, batt_num
                )
                for entity_description in _BASIC_BATTERY_SENSORS
            ]
        )

        entities.extend(
            [
                BatteryReserveSensorAh(
                    coordinator, config_entry, _BATTERY_RESERVE_SENSOR_AH, batt_num
                ),
                BatteryReserveSensorkWh(
                    coordinator, config_entry, _BATTERY_RESERVE_SENSOR_KWH, batt_num
                ),
                BatteryRuntimeSensor(
                    coordinator, config_entry, _BATTERY_RUNTIME_SENSOR, batt_num
                ),
            ]
        )

        entities.extend(
            [
                BatteryCapacitySensor(
                    coordinator, config_entry, entity_description, batt_num
                )
                for entity_description in _BATTERY_CAPACITY_SENSORS
            ]
        )

        entities.extend(
            [
                BatteryCellsVoltageSensor(
                    coordinator,
                    config_entry,
                    entity_description=_BATTERY_CELLS_VOLTAGE_SENSOR,
                    battery_id=batt_num,
                ),
            ]
        )

    async_add_entities(entities)


class InverterBasicSensor(InverterEntity, SensorEntity):
    """A sensor that derives its value from the register values fetched from the inverter."""

    def __init__(
        self,
        coordinator: GivEnergyUpdateCoordinator,
        config_entry: ConfigEntry,
        entity_description: SensorEntityDescription,
    ) -> None:
        """Initialize a sensor based on an entity description."""
        super().__init__(coordinator, config_entry)
        self._attr_unique_id = f"{self.data.serial_number}_{entity_description.key}"
        self.entity_description = entity_description

    @property
    def native_value(self) -> StateType:
        """Return the register value as referenced by the 'key' property of the associated entity description."""
        return self.data.model_dump().get(self.entity_description.key)  # type: ignore[no-any-return]


class PVEnergyTodaySensor(InverterBasicSensor):
    """Total PV Energy sensor."""

    @property
    def native_value(self) -> StateType:
        """Return the sum of energy generated across both PV strings."""
        e_pv1_day = self.data.e_pv1_day
        e_pv2_day = self.data.e_pv2_day

        if e_pv1_day is None or e_pv2_day is None:
            return None

        return e_pv1_day + e_pv2_day  # type: ignore[no-any-return]


class PVPowerSensor(InverterBasicSensor):
    """Total PV Power sensor."""

    @property
    def native_value(self) -> StateType:
        """Return the sum of power generated across both PV strings."""
        p_pv1 = self.data.p_pv1
        p_pv2 = self.data.p_pv2

        if p_pv1 is None or p_pv2 is None:
            return None

        return p_pv1 + p_pv2  # type: ignore[no-any-return]


class ConsumptionTodaySensor(InverterBasicSensor):
    """Consumption Today sensor."""

    @property
    def native_value(self) -> StateType:
        """Calculate consumption based on net inverter output plus net grid import."""
        components = [
            self.data.e_inverter_out_day,
            self.data.e_inverter_in_day,
            self.data.e_grid_in_day,
            self.data.e_grid_out_day,
        ]

        # For AC inverters, PV output doesn't count as part of the inverter output,
        # so we need to add it on.
        if self.data.model == Model.AC:
            components += [self.data.e_pv1_day, self.data.e_pv2_day]

        # A register value can be temporarily missing even when the fetch succeeds.
        # Skip the update rather than emitting a wrong (lower) value that would
        # corrupt this cumulative sensor's long-term statistics.
        if any(component is None for component in components):
            return None

        consumption_today: float = (
            self.data.e_inverter_out_day
            - self.data.e_inverter_in_day
            + self.data.e_grid_in_day
            - self.data.e_grid_out_day
        )
        if self.data.model == Model.AC:
            consumption_today += self.data.e_pv1_day + self.data.e_pv2_day

        return consumption_today


class ConsumptionTotalSensor(InverterBasicSensor):
    """Consumption Total sensor."""

    @property
    def native_value(self) -> StateType:
        """Calculate consumption based on net inverter output plus net grid import."""
        components = [
            self.data.e_inverter_out_total,
            self.data.e_inverter_in_total,
            self.data.e_grid_in_total,
            self.data.e_grid_out_total,
        ]

        # For AC inverters, PV output doesn't count as part of the inverter output,
        # so we need to add it on.
        if self.data.model == Model.AC:
            components.append(self.data.e_pv_total)

        # A register value can be temporarily missing even when the fetch succeeds.
        # Skip the update rather than emitting a wrong (lower) value that would
        # corrupt this cumulative sensor's long-term statistics.
        if any(component is None for component in components):
            return None

        consumption_total: float = (
            self.data.e_inverter_out_total
            - self.data.e_inverter_in_total
            + self.data.e_grid_in_total
            - self.data.e_grid_out_total
        )
        if self.data.model == Model.AC:
            consumption_total += self.data.e_pv_total

        return consumption_total


def _has_lifetime_totals(plant: Plant) -> bool:
    """Return True if this system reports the counters the lifetime totals need."""
    if plant.inverter.model not in (Model.HYBRID, Model.AC) or not plant.batteries:
        return False
    battery = plant.batteries[0]
    # Some firmware always reports zero for both. A missing value may still arrive.
    return not (battery.e_charge_total == 0 and battery.e_discharge_total == 0)


class BatteryLifetimeSensor(InverterBasicSensor):
    """Base for the lifetime totals, which belong to the inverter and not to a battery."""

    def _lifetime_totals(self) -> tuple[float, float] | None:
        """Return the lifetime (charge, discharge) in kWh."""
        batteries = self.coordinator.data.batteries
        if not batteries:
            return None
        # Every battery reports the same inverter-wide counters, so use the first.
        return lifetime_totals(
            batteries[0].e_charge_total,
            batteries[0].e_discharge_total,
            self.data.e_battery_throughput_total,
        )


class BatteryLifetimeChargeSensor(BatteryLifetimeSensor):
    """Energy put into the batteries over the inverter's lifetime."""

    @property
    def native_value(self) -> StateType:
        """Return the lifetime charge, or None if it can't be worked out."""
        totals = self._lifetime_totals()
        return None if totals is None else totals[0]


class BatteryLifetimeDischargeSensor(BatteryLifetimeSensor):
    """Energy taken out of the batteries over the inverter's lifetime."""

    @property
    def native_value(self) -> StateType:
        """Return the lifetime discharge, or None if it can't be worked out."""
        totals = self._lifetime_totals()
        return None if totals is None else totals[1]


class BatteryModeSensor(InverterBasicSensor):
    """Battery mode sensor."""

    @property
    def native_value(self) -> StateType:
        """Determine the mode based on various settings."""

        # battery_power_mode:
        # 0: export/max
        # 1: demand/self-consumption
        battery_power_mode = self.data.battery_power_mode
        enable_discharge = self.data.enable_discharge

        if battery_power_mode == 1 and enable_discharge is False:
            return "Eco"

        if enable_discharge is True:
            if battery_power_mode == 1:
                return "Timed Discharge"
            else:
                return "Timed Export"
        return "Unknown"


class RecoveryStateSensor(InverterBasicSensor):
    """Diagnostic sensor that exposes coordinator recovery state."""

    @property
    def native_value(self) -> StateType:
        """Expose the coordinator recovery state."""
        return self.coordinator.recovery_state

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """Expose recovery diagnostics to help with support and debugging."""
        last_failure = self.coordinator.last_failure_category
        return {
            "status_summary": self.coordinator.recovery_status_summary,
            "recommended_action": self.coordinator.recovery_recommended_action,
            "last_failure_category": last_failure.value if last_failure else None,
            "consecutive_failures": self.coordinator.consecutive_failures,
            "failure_category_counts": self.coordinator.failure_category_counts,
            "trusted_snapshot_age_seconds": self.coordinator.trusted_snapshot_age_seconds,
            "trusted_snapshot_available": self.coordinator.trusted_snapshot_available,
        }


def _inverter_clock(data: Any) -> datetime | None:
    """Return the inverter's clock as an aware datetime.

    The inverter keeps local wall-clock time with no zone (the sync_clock service writes
    Home Assistant's local time), so interpret it in Home Assistant's time zone.
    """
    system_time = getattr(data, "system_time", None)
    if system_time is None:
        return None
    if system_time.tzinfo is None:
        system_time = system_time.replace(tzinfo=dt_util.get_default_time_zone())
    return system_time  # type: ignore[no-any-return]


class InverterClockSensor(InverterBasicSensor):
    """The inverter's own clock, as of its last read (full refresh or relayed cloud read)."""

    @property
    def native_value(self) -> datetime | None:  # type: ignore[override]
        """Return the inverter clock as a timestamp."""
        return _inverter_clock(self.data)


class InverterClockDriftSensor(InverterBasicSensor):
    """How far the inverter clock is from real time, in seconds (positive = inverter ahead).

    The clock registers are not re-read on every poll: they arrive on our full refreshes and
    whenever the dongle relays a GivEnergy cloud or app read. Compare them with the moment
    they arrived (the coordinator's clock_read_at) rather than with the current time or the
    last full refresh; either would report false drift of up to several minutes.
    """

    @property
    def native_value(self) -> StateType:
        """Return the drift of the inverter clock when it was last read."""
        clock = _inverter_clock(self.data)
        read_at: datetime | None = getattr(self.coordinator, "clock_read_at", None)
        if clock is None or read_at is None:
            # No clock reading noted yet
            return None
        return round((clock - read_at).total_seconds())


class BatteryBasicSensor(BatteryEntity, SensorEntity):
    """
    A battery sensor that derives its value from the register values fetched from the inverter.

    Values are as reported from the BMS in each battery. Sometimes there are differences in
    values as reported by the inverter itself and the BMS.
    """

    entity_description: MappedSensorEntityDescription

    def __init__(
        self,
        coordinator: GivEnergyUpdateCoordinator,
        config_entry: ConfigEntry,
        entity_description: MappedSensorEntityDescription,
        battery_id: int,
    ) -> None:
        """Initialize a sensor based on an entity description."""
        super().__init__(coordinator, config_entry, battery_id)
        self._attr_unique_id = f"{self.data.serial_number}_{entity_description.key}"
        self.entity_description = entity_description

    @property
    def native_value(self) -> StateType:
        """Get the register value whose name matches the entity key."""
        battery = self._current_battery_data()
        if battery is None:
            return None
        return battery.model_dump().get(self.entity_description.ge_modbus_key)  # type: ignore[no-any-return]


class BatteryCapacitySensor(BatteryBasicSensor):
    """Battery capacity sensors."""

    @property
    def native_value(self) -> StateType:
        """Map the low-level Ah value to energy in kWh."""
        battery = self._current_battery_data()
        if battery is None:
            return None
        raw_capacity = battery.model_dump().get(self.entity_description.ge_modbus_key)
        if raw_capacity is None:
            return None
        battery_capacity = float(raw_capacity) * float(battery.v_cells_sum) / 1000
        # Raw value is in Ah (Amp Hour)
        # Convert to KWh using formula Ah * V / 1000
        return round(battery_capacity, 3)


class BatteryCellsVoltageSensor(BatteryBasicSensor):
    """Battery cell voltage sensor."""

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """Expose individual cell voltages."""
        battery = self._current_battery_data()
        if battery is None:
            return None
        num_cells = battery.num_cells
        return battery.model_dump(  # type: ignore[no-any-return]
            include={f"v_cell_{i:02d}" for i in range(1, num_cells + 1)}
        )


class BatteryReserveSensorAh(BatteryBasicSensor):
    """Battery Reserve Capacity in Ah."""

    @property
    def native_value(self) -> StateType:
        battery = self._current_battery_data()
        if battery is None:
            return None
        battery_soc_reserve = self.coordinator.data.inverter.battery_soc_reserve
        cap_calibrated = battery.cap_calibrated
        if battery_soc_reserve is None or cap_calibrated is None:
            return None
        return round((float(battery_soc_reserve) / 100) * float(cap_calibrated), 2)


class BatteryReserveSensorkWh(BatteryBasicSensor):
    """Battery Reserve Capacity in kWh."""

    @property
    def native_value(self) -> StateType:
        battery = self._current_battery_data()
        if battery is None:
            return None
        battery_soc_reserve = self.coordinator.data.inverter.battery_soc_reserve
        cap_calibrated = battery.cap_calibrated
        v_cells_sum = battery.v_cells_sum
        if battery_soc_reserve is None or cap_calibrated is None or v_cells_sum is None:
            return None
        reserve_capacity_kwh = (
            (float(battery_soc_reserve) / 100)
            * float(cap_calibrated)
            * float(v_cells_sum)
            / 1000
        )
        return round(reserve_capacity_kwh, 3)


class BatteryRuntimeSensor(BatteryBasicSensor):
    """Battery Remaining Charge/Discharge Time."""

    @property
    def native_value(self) -> StateType:
        battery = self._current_battery_data()
        if battery is None:
            return None
        cap_calibrated = battery.cap_calibrated
        cap_remaining = battery.cap_remaining
        v_cells_sum = battery.v_cells_sum
        battery_soc_reserve = self.coordinator.data.inverter.battery_soc_reserve
        rate = self.coordinator.data.inverter.p_battery
        if (
            cap_calibrated is None
            or cap_remaining is None
            or v_cells_sum is None
            or battery_soc_reserve is None
            or rate is None
        ):
            return None

        cap_total_wh = float(cap_calibrated) * float(v_cells_sum)
        cap_remaining_wh = float(cap_remaining) * float(v_cells_sum)
        cap_reserve_wh = (float(battery_soc_reserve) / 100) * cap_total_wh
        rate_watts = float(rate)

        if cap_remaining_wh < cap_total_wh and rate_watts < 0:
            # charging
            return round((cap_total_wh - cap_remaining_wh) / abs(rate_watts) * 3600)

        if cap_remaining_wh > cap_reserve_wh and rate_watts > 0:
            # discharging
            return round((cap_remaining_wh - cap_reserve_wh) / rate_watts * 3600)

        # idle
        return 0
