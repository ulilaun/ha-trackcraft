"""Sensoren aus Statistik und Form."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfLength, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import TrackCraftConfigEntry, TrackCraftCoordinator

PARALLEL_UPDATES = 0

PERIODS = ("week", "month", "year")
SPORTS = ("cycling", "ebike", "running", "skiing", "swimming", "studio")


@dataclass(frozen=True, kw_only=True)
class TrackCraftSensorDescription(SensorEntityDescription):
    """Ein Wert aus der Quelle eines Bereichs; `None` heißt unbekannt."""

    area: str
    value: Callable[[dict[str, Any]], float | int | None]
    # Zeitraum in `GET /stats/dashboard`, mit dessen Beginn der Wert wieder bei 0 anfängt
    period: str | None = None


@dataclass(frozen=True)
class Metric:
    """Eine Summe je Zeitraum und Sportklasse."""

    key: str
    field: str
    # Zähler der Aktivitäten ohne diesen Wert
    missing: str | None = None
    device_class: SensorDeviceClass | None = None
    unit: str | None = None
    suggested_unit: str | None = None
    precision: int = 0


METRICS = (
    Metric(
        "distance",
        "distance_m",
        "activities_without_distance",
        SensorDeviceClass.DISTANCE,
        UnitOfLength.METERS,
        UnitOfLength.KILOMETERS,
        1,
    ),
    Metric(
        "moving_time", "moving_time_ms", None, SensorDeviceClass.DURATION, UnitOfTime.MILLISECONDS, UnitOfTime.HOURS, 1
    ),
    Metric(
        "elevation_gain",
        "elevation_gain_m",
        "activities_without_elevation",
        SensorDeviceClass.DISTANCE,
        UnitOfLength.METERS,
    ),
    Metric("activities", "count"),
)


def _total(period: str, sport: str, metric: Metric) -> Callable[[dict[str, Any]], float | int | None]:
    def value(stats: dict[str, Any]) -> float | int | None:
        row = next((s for s in stats[period]["summaries"] if s["sport_class"] == sport), None)
        if row is None:
            return None
        # Hat keine der Aktivitäten den Wert, ist er unbekannt; ganz ohne Aktivität ist er wirklich 0.
        if metric.missing and row["count"] and row[metric.missing] == row["count"]:
            return None
        return row[metric.field]

    return value


def _statistics(sport: str, metric: Metric, period: str) -> TrackCraftSensorDescription:
    key = f"{metric.key}_{period}"
    if sport != "all":
        key = f"{sport}_{key}"
    return TrackCraftSensorDescription(
        key=key,
        translation_key=key,
        area="statistics",
        period=period,
        value=_total(period, sport, metric),
        device_class=metric.device_class,
        native_unit_of_measurement=metric.unit,
        suggested_unit_of_measurement=metric.suggested_unit,
        suggested_display_precision=metric.precision,
        state_class=SensorStateClass.TOTAL,
        entity_registry_enabled_default=sport == "all",
    )


def _form(key: str, field: str) -> TrackCraftSensorDescription:
    return TrackCraftSensorDescription(
        key=key,
        translation_key=key,
        area="form",
        # Ohne eine einzige Aktivität gibt es keine Form, nicht Form 0.
        value=lambda form: form["current"][field] if form["first_date"] else None,
        suggested_display_precision=0,
        state_class=SensorStateClass.MEASUREMENT,
    )


SENSORS = (
    *(_statistics(s, m, p) for s in ("all", *SPORTS) for m in METRICS for p in PERIODS),
    _form("fitness", "fitness"),
    _form("fatigue", "fatigue"),
    _form("form", "form"),
    _form("load_7d", "load_7d"),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: TrackCraftConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Sensoren der freien Bereiche; kommt ein Bereich dazu, folgen seine ohne neue Einrichtung."""
    coordinator = entry.runtime_data
    added: set[str] = set()

    @callback
    def add_areas() -> None:
        new = coordinator.data.areas - added
        added.update(new)
        async_add_entities(TrackCraftSensor(coordinator, d) for d in SENSORS if d.area in new)

    add_areas()
    entry.async_on_unload(coordinator.async_add_listener(add_areas))


class TrackCraftSensor(CoordinatorEntity[TrackCraftCoordinator], SensorEntity):
    """Ein Wert aus TrackCraft."""

    _attr_has_entity_name = True
    entity_description: TrackCraftSensorDescription

    def __init__(self, coordinator: TrackCraftCoordinator, description: TrackCraftSensorDescription) -> None:
        """Kennungen hängen am Eintrag, damit sie einen Wechsel des Zugangs überstehen."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="TrackCraft",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=entry.data["url"],
        )

    @property
    def _source(self) -> dict[str, Any] | None:
        return self.coordinator.data.sources.get(self.entity_description.area)

    @property
    def available(self) -> bool:
        """Nicht verfügbar, wenn der Bereich gesperrt ist oder seine Quelle ausfiel."""
        return super().available and self._source is not None

    @property
    def native_value(self) -> float | int | None:
        """Wert aus der letzten Runde."""
        return self.entity_description.value(self._source) if self._source else None

    @property
    def last_reset(self) -> datetime | None:
        """Beginn des Zeitraums in der Zeitzone von TrackCraft."""
        if not self._source or not (period := self.entity_description.period):
            return None
        start = date.fromisoformat(self._source[period]["from"])
        return datetime.combine(start, time(), self.coordinator.data.timezone)
