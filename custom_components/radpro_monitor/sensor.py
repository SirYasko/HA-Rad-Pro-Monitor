"""Sensors for Rad Pro."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfFrequency,
    UnitOfElectricPotential,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import UNIT_CPM, UNIT_CPS, UNIT_SENSITIVITY, UNIT_USV, UNIT_USV_H
from .coordinator import RadProConfigEntry, RadProCoordinator, RadProData
from .entity import RadProEntity


@dataclass(frozen=True, kw_only=True)
class RadProSensorDescription(SensorEntityDescription):
    """Describes a Rad Pro sensor."""

    value_fn: Callable[[RadProData], float | int | str | None]


SENSORS: tuple[RadProSensorDescription, ...] = (
    RadProSensorDescription(
        key="dose_rate",
        translation_key="dose_rate",
        native_unit_of_measurement=UNIT_USV_H,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        value_fn=lambda d: d.dose_rate,
    ),
    RadProSensorDescription(
        key="instant_dose_rate",
        translation_key="instant_dose_rate",
        native_unit_of_measurement=UNIT_USV_H,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        value_fn=lambda d: d.instant_dose_rate,
    ),
    RadProSensorDescription(
        key="count_rate_precision",
        translation_key="count_rate_precision",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda d: d.count_rate_precision,
    ),
    RadProSensorDescription(
        key="instant_precision",
        translation_key="instant_precision",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda d: d.instant_precision,
    ),
    RadProSensorDescription(
        key="count_rate",
        translation_key="count_rate",
        native_unit_of_measurement=UNIT_CPM,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda d: d.count_rate,
    ),
    RadProSensorDescription(
        key="count_rate_cps",
        translation_key="count_rate_cps",
        native_unit_of_measurement=UNIT_CPS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda d: None if d.count_rate is None else d.count_rate / 60,
    ),
    RadProSensorDescription(
        key="instant_count_rate_cps",
        translation_key="instant_count_rate_cps",
        native_unit_of_measurement=UNIT_CPS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda d: (
            None if d.instant_count_rate is None else d.instant_count_rate / 60
        ),
    ),
    RadProSensorDescription(
        key="instant_count_rate",
        translation_key="instant_count_rate",
        native_unit_of_measurement=UNIT_CPM,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.instant_count_rate,
    ),
    RadProSensorDescription(
        key="average_dose_rate",
        translation_key="average_dose_rate",
        native_unit_of_measurement=UNIT_USV_H,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        value_fn=lambda d: d.average_dose_rate,
    ),
    RadProSensorDescription(
        key="average_count_rate",
        translation_key="average_count_rate",
        native_unit_of_measurement=UNIT_CPM,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda d: d.average_count_rate,
    ),
    RadProSensorDescription(
        key="average_count_rate_cps",
        translation_key="average_count_rate_cps",
        native_unit_of_measurement=UNIT_CPS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        value_fn=lambda d: (
            None if d.average_count_rate is None else d.average_count_rate / 60
        ),
    ),
    RadProSensorDescription(
        key="average_precision",
        translation_key="average_precision",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda d: d.average_precision,
    ),
    RadProSensorDescription(
        key="accumulated_dose",
        translation_key="accumulated_dose",
        native_unit_of_measurement=UNIT_USV,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=2,
        value_fn=lambda d: d.accumulated_dose,
    ),
    RadProSensorDescription(
        key="pulse_count",
        translation_key="pulse_count",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.pulse_count,
    ),
    RadProSensorDescription(
        key="battery",
        translation_key="battery",
        device_class=SensorDeviceClass.BATTERY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.battery_level,
    ),
    RadProSensorDescription(
        key="battery_voltage",
        translation_key="battery_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.battery_voltage,
    ),
    RadProSensorDescription(
        key="tube_time",
        translation_key="tube_time",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        suggested_unit_of_measurement=UnitOfTime.HOURS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=0,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.tube_time,
    ),
    RadProSensorDescription(
        key="sensitivity",
        translation_key="sensitivity",
        native_unit_of_measurement=UNIT_SENSITIVITY,
        suggested_display_precision=1,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.sensitivity,
    ),
    RadProSensorDescription(
        key="time_zone",
        translation_key="time_zone",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.time_zone,
    ),
    RadProSensorDescription(
        key="clock_offset",
        translation_key="clock_offset",
        native_unit_of_measurement=UnitOfTime.SECONDS,
        suggested_display_precision=0,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.clock_offset,
    ),
)

OPTIONAL_SENSORS: tuple[RadProSensorDescription, ...] = (
    RadProSensorDescription(
        key="electric_field",
        translation_key="electric_field",
        native_unit_of_measurement="V/m",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda d: d.extra.get("electric_field"),
    ),
    RadProSensorDescription(
        key="magnetic_field",
        translation_key="magnetic_field",
        native_unit_of_measurement="µT",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        value_fn=lambda d: (
            None if (v := d.extra.get("magnetic_field")) is None else v * 1e6
        ),
    ),
    RadProSensorDescription(
        key="dead_time",
        translation_key="dead_time",
        native_unit_of_measurement="µs",
        suggested_display_precision=1,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: (
            None if (v := d.extra.get("dead_time")) is None else v * 1e6
        ),
    ),
    RadProSensorDescription(
        key="dead_time_compensation",
        translation_key="dead_time_compensation",
        native_unit_of_measurement="µs",
        suggested_display_precision=1,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: (
            None
            if (v := d.extra.get("dead_time_compensation")) is None
            else v * 1e6
        ),
    ),
    RadProSensorDescription(
        key="hv_frequency",
        translation_key="hv_frequency",
        device_class=SensorDeviceClass.FREQUENCY,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        suggested_display_precision=0,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.extra.get("hv_frequency"),
    ),
    RadProSensorDescription(
        key="hv_duty_cycle",
        translation_key="hv_duty_cycle",
        native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=2,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: (
            None if (v := d.extra.get("hv_duty_cycle")) is None else v * 100
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RadProConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add sensors for a config entry."""
    coordinator = entry.runtime_data
    descriptions = list(SENSORS) + [
        d for d in OPTIONAL_SENSORS if d.key in coordinator.supported_extra
    ]
    entities: list[SensorEntity] = [
        RadProSensor(coordinator, d) for d in descriptions
    ]
    entities.append(RadProTubeTypeSensor(coordinator))
    async_add_entities(entities)


class RadProSensor(RadProEntity, SensorEntity):
    """A numeric Rad Pro reading."""

    entity_description: RadProSensorDescription

    def __init__(
        self, coordinator: RadProCoordinator, description: RadProSensorDescription
    ) -> None:
        super().__init__(coordinator, "sensor", description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | int | str | None:
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, str] | None:
        if self.entity_description.key in (
            "accumulated_dose",
            "average_dose_rate",
            "average_count_rate",
            "average_count_rate_cps",
            "average_precision",
        ):
            return {"since": self.coordinator.dose_reset_at or "tube start"}
        if self.entity_description.key == "instant_precision":
            return {"averaging": self.coordinator.data.instant_mode or "unknown"}
        return None


class RadProTubeTypeSensor(RadProEntity, SensorEntity):
    """Geiger tube model (static)."""

    _attr_translation_key = "tube_type"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: RadProCoordinator) -> None:
        super().__init__(coordinator, "sensor", "tube_type")
        self._attr_native_value = coordinator.tube_type
