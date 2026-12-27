"""Sensoren aus Statistik, Form, Plan, Gesundheit und Aktivitäten."""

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
from homeassistant.const import PERCENTAGE, UnitOfLength, UnitOfMass, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import StateType

from .const import CONF_SPORTS, DOMAIN, SPORTS
from .coordinator import TrackCraftConfigEntry, TrackCraftCoordinator
from .entity import TrackCraftEntity, async_add_by_area
from .plan import days_until, next_goal, next_unit, planned_minutes

PARALLEL_UPDATES = 0

PERIODS = ("week", "month", "year")


@dataclass(frozen=True, kw_only=True)
class TrackCraftSensorDescription(SensorEntityDescription):
    """Ein Wert aus der Quelle eines Bereichs; `None` heißt unbekannt."""

    area: str
    value: Callable[[Any], StateType | date | datetime]
    # Zeitraum in `GET /stats/dashboard`, mit dessen Beginn der Wert wieder bei 0 anfängt
    period: str | None = None
    # Nur mit dieser gewählten Sportart (Optionen)
    sport: str | None = None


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
        area="statistics",
        period=period,
        value=_total(period, sport, metric),
        device_class=metric.device_class,
        native_unit_of_measurement=metric.unit,
        suggested_unit_of_measurement=metric.suggested_unit,
        suggested_display_precision=metric.precision,
        state_class=SensorStateClass.TOTAL,
        sport=None if sport == "all" else sport,
    )


def _form(key: str, field: str) -> TrackCraftSensorDescription:
    return TrackCraftSensorDescription(
        key=key,
        area="form",
        # Ohne eine einzige Aktivität gibt es keine Form, nicht Form 0.
        value=lambda form: form["current"][field] if form["first_date"] else None,
        suggested_display_precision=0,
        state_class=SensorStateClass.MEASUREMENT,
    )


def _plan(
    key: str,
    pick: Callable[[dict[str, Any]], dict[str, Any] | None],
    value: Callable[[dict[str, Any], dict[str, Any]], StateType | date],
    device_class: SensorDeviceClass | None = None,
    unit: str | None = None,
) -> TrackCraftSensorDescription:
    """Angabe zur nächsten Einheit oder zum nächsten Ziel; ohne ist sie unbekannt."""

    def from_plan(plan: dict[str, Any]) -> StateType | date:
        item = pick(plan)
        return value(plan, item) if item else None

    return TrackCraftSensorDescription(
        key=key, area="plan", value=from_plan, device_class=device_class, native_unit_of_measurement=unit
    )


def _day(plan: dict[str, Any], item: dict[str, Any]) -> date:
    return date.fromisoformat(item["date"])


def _measured(field: str) -> Callable[[list[dict[str, Any]]], StateType]:
    """Wert aus der letzten Messung, die ihn enthält; die Liste beginnt mit der ältesten."""
    return lambda measurements: next((m[field] for m in reversed(measurements) if m[field] is not None), None)


def _health(key: str, field: str, unit: str | None = None) -> TrackCraftSensorDescription:
    """Eine Körpermessung. Massen kommen in Gramm und erscheinen in Kilogramm."""
    mass = unit == UnitOfMass.GRAMS
    return TrackCraftSensorDescription(
        key=key,
        area="health",
        value=_measured(field),
        device_class=SensorDeviceClass.WEIGHT if mass else None,
        native_unit_of_measurement=unit,
        suggested_unit_of_measurement=UnitOfMass.KILOGRAMS if mass else None,
        suggested_display_precision=1,
        state_class=SensorStateClass.MEASUREMENT,
    )


def _activity(
    key: str, value: Callable[[dict[str, Any]], StateType | datetime], **more: Any
) -> TrackCraftSensorDescription:
    """Angabe zur letzten Aktivität; markierte Fahrzeugfahrten wertet auch TrackCraft nicht aus."""

    def from_activities(activities: list[dict[str, Any]]) -> StateType | datetime:
        counted = (a for a in activities if (a["vehicle"] or {}).get("status") != "flagged")
        last = next(counted, None)
        return value(last) if last else None

    return TrackCraftSensorDescription(key=key, area="activities", value=from_activities, **more)


SENSORS = (
    *(_statistics(s, m, p) for s in ("all", *SPORTS) for m in METRICS for p in PERIODS),
    _form("fitness", "fitness"),
    _form("fatigue", "fatigue"),
    _form("form", "form"),
    _form("load_7d", "load_7d"),
    _plan("next_unit", next_unit, lambda _, unit: unit["title"]),
    _plan("next_unit_date", next_unit, _day, SensorDeviceClass.DATE),
    _plan(
        "next_unit_duration",
        next_unit,
        lambda _, unit: planned_minutes(unit),
        SensorDeviceClass.DURATION,
        UnitOfTime.MINUTES,
    ),
    _plan("next_goal", next_goal, lambda _, goal: goal["name"]),
    _plan("next_goal_date", next_goal, _day, SensorDeviceClass.DATE),
    _plan(
        "days_to_goal",
        next_goal,
        lambda plan, goal: days_until(plan, goal["date"]),
        SensorDeviceClass.DURATION,
        UnitOfTime.DAYS,
    ),
    _health("weight", "weight_g", UnitOfMass.GRAMS),
    _health("body_fat", "body_fat_pct", PERCENTAGE),
    _health("body_water", "body_water_pct", PERCENTAGE),
    _health("muscle_mass", "muscle_mass_g", UnitOfMass.GRAMS),
    _health("bone_mass", "bone_mass_g", UnitOfMass.GRAMS),
    _health("bmi", "bmi", "kg/m²"),
    TrackCraftSensorDescription(
        key="last_measurement",
        area="health",
        value=lambda measurements: datetime.fromisoformat(measurements[-1]["measured_at"]),
        device_class=SensorDeviceClass.TIMESTAMP,
    ),
    # Ein Zustand hat höchstens 255 Zeichen, ein Titel darf länger sein.
    _activity("last_activity", lambda a: a["title"][:255]),
    _activity(
        "last_activity_sport",
        lambda a: a["sport_class"] if a["sport_class"] in SPORTS else None,
        device_class=SensorDeviceClass.ENUM,
        options=list(SPORTS),
    ),
    _activity(
        "last_activity_start",
        lambda a: datetime.fromisoformat(a["start_time"]),
        device_class=SensorDeviceClass.TIMESTAMP,
    ),
    _activity(
        "last_activity_distance",
        lambda a: a["distance_m"],
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.METERS,
        suggested_unit_of_measurement=UnitOfLength.KILOMETERS,
        suggested_display_precision=1,
    ),
    _activity(
        "last_activity_moving_time",
        lambda a: a["moving_time_ms"],
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MILLISECONDS,
        suggested_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_display_precision=0,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: TrackCraftConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Sensoren der freien Bereiche, je Sportart nur für die gewählten."""
    coordinator = entry.runtime_data
    chosen = entry.options.get(CONF_SPORTS, [])
    wanted = [d for d in SENSORS if d.sport is None or d.sport in chosen]
    registry = er.async_get(hass)
    for description in SENSORS:
        # Abgewählte Sportarten sollen nicht als „nicht verfügbar“ stehen bleiben.
        if description.sport and description.sport not in chosen:
            unique_id = f"{entry.entry_id}_{description.key}"
            if entity_id := registry.async_get_entity_id("sensor", DOMAIN, unique_id):
                registry.async_remove(entity_id)
    async_add_by_area(
        entry, async_add_entities, lambda areas: [TrackCraftSensor(coordinator, d) for d in wanted if d.area in areas]
    )


class TrackCraftSensor(TrackCraftEntity, SensorEntity):
    """Ein Wert aus TrackCraft."""

    entity_description: TrackCraftSensorDescription

    def __init__(self, coordinator: TrackCraftCoordinator, description: TrackCraftSensorDescription) -> None:
        """Bereich und Kennung stehen in der Beschreibung."""
        super().__init__(coordinator, description.area, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> StateType | date | datetime:
        """Wert aus der letzten Runde."""
        return self.entity_description.value(self._source) if self._source else None

    @property
    def last_reset(self) -> datetime | None:
        """Beginn des Zeitraums in der Zeitzone von TrackCraft."""
        if not self._source or not (period := self.entity_description.period):
            return None
        start = date.fromisoformat(self._source[period]["from"])
        return datetime.combine(start, time(), self.coordinator.data.timezone)
