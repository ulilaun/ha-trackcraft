"""Kalender: Trainingsplan und Ziele, nur lesend."""

from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import TrackCraftError
from .const import DOMAIN
from .coordinator import TrackCraftConfigEntry, TrackCraftCoordinator
from .entity import TrackCraftEntity, async_add_by_area
from .plan import next_goal, next_unit, planned_minutes

PARALLEL_UPDATES = 0

DONE = "✓ "


async def async_setup_entry(
    hass: HomeAssistant, entry: TrackCraftConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Beide Kalender gehören zum Bereich Plan."""
    coordinator = entry.runtime_data
    async_add_by_area(
        entry,
        async_add_entities,
        lambda areas: [UnitCalendar(coordinator), GoalCalendar(coordinator)] if "plan" in areas else [],
    )


def _event(item: dict[str, Any], summary: str, details: list[str | None]) -> CalendarEvent:
    day = date.fromisoformat(item["date"])
    return CalendarEvent(
        start=day,
        end=day + timedelta(days=1),
        summary=summary,
        description="\n".join(d for d in details if d) or None,
        uid=item["id"],
    )


def unit_event(unit: dict[str, Any]) -> CalendarEvent:
    """Eine Einheit; erledigte sind im Titel gekennzeichnet (O4)."""
    minutes = planned_minutes(unit)
    title = f"{DONE if unit['status'] == 'done' else ''}{unit['title']}"
    return _event(unit, title, [f"{minutes} min" if minutes else None, unit.get("note")])


def goal_event(goal: dict[str, Any]) -> CalendarEvent:
    """Ein Ziel mit seinen Angaben."""
    distance = goal.get("distance_m")
    return _event(
        goal,
        goal["name"],
        [f"{distance / 1000:.0f} km" if distance else None, goal.get("description"), goal.get("url")],
    )


def _within(events: list[CalendarEvent], start: datetime, end: datetime) -> list[CalendarEvent]:
    return [e for e in events if e.start_datetime_local < end and e.end_datetime_local > start]


class UnitCalendar(TrackCraftEntity, CalendarEntity):
    """Geplante und erledigte Einheiten als ganztägige Termine."""

    def __init__(self, coordinator: TrackCraftCoordinator) -> None:
        """Bereich Plan."""
        super().__init__(coordinator, "plan", "plan")

    @property
    def event(self) -> CalendarEvent | None:
        """Nächste offene Einheit; ist die von heute erledigt, geht der Kalender auf „aus“."""
        unit = next_unit(self._source) if self._source else None
        return unit_event(unit) if unit else None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Der gefragte Zeitraum frisch aus TrackCraft, auch weit zurück."""
        first, last = dt_util.as_local(start_date).date(), dt_util.as_local(end_date).date()
        try:
            units = await self.coordinator.client.units(first, last)
        except TrackCraftError as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="plan_unavailable") from err
        return _within([unit_event(u) for u in units if u["status"] != "skipped"], start_date, end_date)


class GoalCalendar(TrackCraftEntity, CalendarEntity):
    """Wettkämpfe und andere Ziele."""

    def __init__(self, coordinator: TrackCraftCoordinator) -> None:
        """Bereich Plan."""
        super().__init__(coordinator, "plan", "goals")

    @property
    def event(self) -> CalendarEvent | None:
        """Nächstes Ziel."""
        goal = next_goal(self._source) if self._source else None
        return goal_event(goal) if goal else None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """TrackCraft liefert in jeder Runde alle Ziele."""
        if self._source is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="plan_unavailable")
        return _within([goal_event(g) for g in self._source["goals"]], start_date, end_date)
