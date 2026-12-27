"""Kalender und Sensoren aus dem Trainingsplan."""

import itertools
from datetime import date, datetime
from typing import Any

import pytest
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from .conftest import access, error, goal, mock_api, plan, unit

ACCESS = access(("plan",))
PLAN = "calendar.trackcraft_training_plan"
GOALS = "calendar.trackcraft_goals"

UNITS = [
    unit("2026-12-26", "Gestern", "done"),
    unit("2026-12-27", "Heute erledigt", "done"),
    unit("2026-12-28", "Ausgelassen", "skipped"),
    unit("2026-12-30", "Lange Runde", note="locker", load={"total": 90.0, "minutes": 150}),
    unit("2026-12-29", "Laufen"),
]


@pytest.fixture(autouse=True)
async def _now(hass: HomeAssistant, freezer: Any) -> None:
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to("2026-12-27T12:00:00+01:00")


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def events(hass: HomeAssistant, entity_id: str, start: str, end: str) -> list[dict[str, Any]]:
    """Wie eine Automation: über die Aktion calendar.get_events."""
    result = await hass.services.async_call(
        "calendar",
        "get_events",
        {"entity_id": entity_id, "start_date_time": f"{start} 00:00:00", "end_date_time": f"{end} 00:00:00"},
        blocking=True,
        return_response=True,
    )
    return result[entity_id]["events"]


def value(hass: HomeAssistant, name: str) -> str:
    return hass.states.get(f"sensor.trackcraft_{name}").state


async def test_next_unit_and_goal(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    goals = [goal("2026-05-01", "Vorbei"), goal("2027-02-05", "Radmarathon"), goal("2027-06-01", "Später")]
    mock_api(aioclient_mock, ACCESS, plan=(200, plan(UNITS, goals)))
    await setup(hass, entry)
    # Die Antwort ist nicht nach Datum sortiert, und die Einheit von heute ist erledigt.
    assert value(hass, "next_session") == "Laufen"
    assert value(hass, "next_session_on") == "2026-12-29"
    assert value(hass, "next_session_duration") == "60"
    assert value(hass, "next_goal") == "Radmarathon"
    assert value(hass, "next_goal_on") == "2027-02-05"
    assert value(hass, "days_until_goal") == "40"
    assert hass.states.get(PLAN).state == "off"
    assert hass.states.get(PLAN).attributes["message"] == "Laufen"
    assert hass.states.get(GOALS).attributes["message"] == "Radmarathon"


async def test_open_unit_today_switches_calendar_on(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    mock_api(aioclient_mock, ACCESS, plan=(200, plan([unit("2026-12-27", "Heute")])))
    await setup(hass, entry)
    assert hass.states.get(PLAN).state == "on"

    mock_api(aioclient_mock, ACCESS, plan=(200, plan([unit("2026-12-27", "Heute", "done")])))
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(PLAN).state == "off"


async def test_empty_plan(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry) -> None:
    mock_api(aioclient_mock, ACCESS)
    await setup(hass, entry)
    for name in ("next_session", "next_session_on", "next_session_duration", "next_goal", "days_until_goal"):
        assert value(hass, name) == STATE_UNKNOWN
    assert hass.states.get(PLAN).state == "off"
    assert await events(hass, PLAN, "2026-12-01", "2027-01-01") == []


async def test_unit_without_duration(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    only_load = unit("2026-12-28", "Nur Belastung", mode="target", load={"total": 80.0, "minutes": 0})
    mock_api(aioclient_mock, ACCESS, plan=(200, plan([only_load])))
    await setup(hass, entry)
    assert value(hass, "next_session_duration") == STATE_UNKNOWN


async def test_events(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry) -> None:
    race = goal("2027-02-05", "Radmarathon", distance_m=200_000.0, url="https://rennen.home.arpa")
    mock_api(aioclient_mock, ACCESS, plan=(200, plan(UNITS, [race])))
    await setup(hass, entry)
    found = await events(hass, PLAN, "2026-12-27", "2026-12-31")
    # Der Vortag liegt außerhalb, Ausgelassenes fehlt, Erledigtes ist gekennzeichnet.
    assert sorted(e["summary"] for e in found) == ["Lange Runde", "Laufen", "✓ Heute erledigt"]
    long_ride = next(e for e in found if e["summary"] == "Lange Runde")
    assert long_ride == {
        "start": "2026-12-30",
        "end": "2026-12-31",
        "summary": "Lange Runde",
        "description": "150 min\nlocker",
    }
    assert await events(hass, GOALS, "2027-02-01", "2027-03-01") == [
        {
            "start": "2027-02-05",
            "end": "2027-02-06",
            "summary": "Radmarathon",
            "description": "200 km\nhttps://rennen.home.arpa",
        }
    ]
    assert await events(hass, GOALS, "2026-12-01", "2027-02-05") == []


async def test_long_range_in_parts(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    """TrackCraft nimmt höchstens 400 Tage; kein Tag fehlt und keiner kommt doppelt."""
    mock_api(aioclient_mock, ACCESS)
    await setup(hass, entry)
    aioclient_mock.mock_calls.clear()
    await entry.runtime_data.client.units(date(2024, 1, 1), date(2026, 12, 31))
    spans = [
        (date.fromisoformat(c[1].query["from"]), date.fromisoformat(c[1].query["to"]))
        for c in aioclient_mock.mock_calls
    ]
    assert all((to - first).days <= 400 for first, to in spans)
    assert spans[0][0] == date(2024, 1, 1)
    assert spans[-1][1] == date(2026, 12, 31)
    assert all((b[0] - a[1]).days == 1 for a, b in itertools.pairwise(spans))


async def test_plan_not_available(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    """Ein Ausfall ist ein Fehler, kein leerer Kalender."""
    mock_api(aioclient_mock, access(("plan", "form")))
    await setup(hass, entry)
    entities = hass.data["calendar"]
    mock_api(aioclient_mock, access(("plan", "form")), plan=(500, error("internal_error")))
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(PLAN).state == STATE_UNAVAILABLE
    assert value(hass, "fitness") == "41.2"
    start, end = (dt_util.as_local(datetime.fromisoformat(d)) for d in ("2026-12-01", "2027-01-01"))
    for entity_id in (PLAN, GOALS):
        with pytest.raises(HomeAssistantError):
            await entities.get_entity(entity_id).async_get_events(hass, start, end)
