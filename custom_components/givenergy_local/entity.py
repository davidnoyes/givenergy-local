"""Home Assistant entity descriptions."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import MAJOR_VERSION, MINOR_VERSION
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from custom_components.givenergy_local.givenergy_modbus.model.inverter import (
    Generation,
    Model,
)
from custom_components.givenergy_local.givenergy_modbus.model.plant import (
    Battery,
    Inverter,
)

from .const import (
    ALL_IN_ONE_BATTERY_NOMINAL_VOLTAGE,
    BATTERY_NOMINAL_VOLTAGE,
    DOMAIN,
    MANUFACTURER,
)
from .coordinator import GivEnergyUpdateCoordinator

# Maps battery design capacities (as seen under 'cap_design2') to model names.
# Keys should match the values seen in the datasheets.
_BATTERY_CAPACITY_TO_MODEL = {
    51: "Giv-Bat-ECO 2.6",
    102: "Giv-Bat 5.2",
    106: "Giv-Bat 5.12",
    160: "Giv-Bat 8.2",
    186: "Giv-Bat 9.5",
}

# HA 2026.8 deprecated the `via_device` identifier tuple in DeviceInfo in favour of
# `via_device_id`, which takes the parent's device registry ID. Older cores reject an
# unknown `via_device_id` keyword outright, so the two forms are switched at runtime.
_HA_SUPPORTS_VIA_DEVICE_ID = (MAJOR_VERSION, MINOR_VERSION) >= (2026, 8)

# Maps models to human readable descriptions
_MODEL_DESCRIPTIONS = {
    Model.HYBRID: "Hybrid",
    Model.AC: "AC",
    Model.HYBRID_3PH: "Hybrid (3-phase)",
    Model.AC_3PH: "AC (3-phase)",
    Model.EMS: "EMS",
    Model.GATEWAY: "Gateway",
    Model.ALL_IN_ONE: "All In One",
}


class InverterEntity(CoordinatorEntity[GivEnergyUpdateCoordinator]):
    """An entity that derives data from a GivEnergy inverter."""

    def __init__(
        self, coordinator: GivEnergyUpdateCoordinator, config_entry: ConfigEntry
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.config_entry = config_entry

    @property
    def device_info(self) -> DeviceInfo:
        """Inverter device information for the entity."""

        model: Model = self.data.model
        model_name = _MODEL_DESCRIPTIONS[model]
        power_description = ""
        if max_power := self.data.inverter_max_power:
            power_description = f"{max_power / 1000}kW"
        model_description = f"{model_name} {self.data.generation} {power_description}"

        return DeviceInfo(
            identifiers={(DOMAIN, self.data.serial_number)},
            name="Solar Inverter",
            model=model_description,
            manufacturer=MANUFACTURER,
            sw_version=self.data.firmware_version,
            serial_number=self.data.serial_number,
            configuration_url="https://givenergy.cloud",
        )

    @property
    def data(self) -> Inverter:
        """Get inverter data for the entity."""
        return self.coordinator.data.inverter

    @property
    def available(self) -> bool:
        """Return True if the inverter is online."""
        return self.coordinator.last_update_success

    @property
    def inverter_model(self) -> Model:
        """Get the inverter model."""
        return self.data.model  # type: ignore[no-any-return]

    @property
    def battery_nominal_voltage(self) -> float:
        """Get the nominal voltage that the battery capacity (in Ah) is rated at."""
        # Model.ALL_IN_ONE covers every 8xxx device, including high-voltage hybrids whose
        # battery voltage is different, so go by the device type code.
        if (self.data.device_type_code or "").startswith("80"):
            return ALL_IN_ONE_BATTERY_NOMINAL_VOLTAGE
        return BATTERY_NOMINAL_VOLTAGE

    @property
    def inverter_max_battery_power(self) -> int:
        """Get the maximum battery charge/discharge power for this model."""
        if self.data.generation == Generation.GEN1:
            if self.inverter_model == Model.AC:
                return 3000
            if self.inverter_model == Model.ALL_IN_ONE:
                return 6000
            return 2600

        if self.inverter_model == Model.AC:
            return 5000
        return 3600


class BatteryEntity(CoordinatorEntity[GivEnergyUpdateCoordinator]):
    """An entity associated with a battery device connected to the inverter."""

    battery_id: int
    _battery_serial_number: str | None
    _battery_bms_firmware_version: str | None
    _battery_capacity_ah: int | None

    def __init__(
        self,
        coordinator: GivEnergyUpdateCoordinator,
        config_entry: ConfigEntry,
        battery_id: int,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.config_entry = config_entry
        self.battery_id = battery_id
        battery = self._current_battery_data()
        self._battery_serial_number = (
            battery.serial_number if battery is not None else None
        )
        self._battery_bms_firmware_version = (
            str(battery.bms_firmware_version) if battery is not None else None
        )
        self._battery_capacity_ah = (
            int(battery.cap_design2) if battery is not None else None
        )

    def _current_battery_data(self) -> Battery | None:
        """Get current battery data if it still exists."""
        batteries = self.coordinator.data.batteries
        if self.battery_id < len(batteries):
            return batteries[self.battery_id]
        return None

    @property
    def device_info(self) -> DeviceInfo:
        """Battery device information for the entity."""

        device_info = DeviceInfo(
            identifiers={
                (DOMAIN, self._battery_serial_number or f"battery_{self.battery_id}")
            },
            name="Battery",
            manufacturer=MANUFACTURER,
            model=self.battery_model,
            sw_version=self._battery_bms_firmware_version,
            serial_number=self._battery_serial_number,
            configuration_url="https://givenergy.cloud",
        )

        inverter_identifier = (DOMAIN, self.coordinator.data.inverter.serial_number)
        if not _HA_SUPPORTS_VIA_DEVICE_ID:
            device_info["via_device"] = inverter_identifier  # type: ignore[typeddict-unknown-key,unused-ignore]
        elif inverter_device_id := self._inverter_device_id(inverter_identifier):
            device_info["via_device_id"] = inverter_device_id
        # Otherwise the inverter device is not registered yet; leave the link out
        # rather than fail entity setup. It is re-evaluated on the next reload.

        return device_info

    def _inverter_device_id(self, identifier: tuple[str, str]) -> str | None:
        """Look up the inverter's device registry ID, if it has been registered."""
        if getattr(self, "hass", None) is None:
            return None
        inverter_device = dr.async_get(self.hass).async_get_device_by_identifier(
            identifier, self.config_entry.entry_id
        )
        return inverter_device.id if inverter_device is not None else None

    @property
    def data(self) -> Battery:
        """Get battery data for the entity."""
        if battery := self._current_battery_data():
            return battery
        raise RuntimeError(f"Battery index {self.battery_id} is unavailable")

    @property
    def available(self) -> bool:
        """Return True if the inverter is online."""
        return (
            self.coordinator.last_update_success
            and self._current_battery_data() is not None
        )

    @property
    def battery_model(self) -> str:
        """
        Get a battery model name based on the value from 'cap_design2'.

        Unrecognised values are described with a capacity in Ah to allow these to be easily added
        in a future release.
        """
        battery = self._current_battery_data()
        capacity = (
            int(battery.cap_design2)
            if battery is not None
            else self._battery_capacity_ah
        )
        if capacity is None:
            return "Unknown"
        model_name = _BATTERY_CAPACITY_TO_MODEL.get(capacity)

        if model_name is None:
            model_name = f"Unknown ({capacity}Ah)"

        return model_name
