"""Körpermessungen und letzte Aktivität."""

from typing import Any

import pytest
from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from .conftest import API, access, activity, measurement, mock_api

HEALTH = access(("health",))
ACTIVITIES = access(("activities",))


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def value(hass: HomeAssistant, name: str) -> str:
    return hass.states.get(f"sensor.trackcraft_{name}").state


async def test_latest_value_of_each_field(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    """Die jüngste Messung hat nur ein Gewicht; Körperfett kommt aus der davor."""
    scale = measurement("2026-12-20", 80_450, body_fat_pct=17.8, muscle_mass_g=38_200, bone_mass_g=3_400, bmi=23.8)
    body = {"data": [scale, measurement("2026-12-26", 79_930)]}
    mock_api(aioclient_mock, HEALTH, health=(200, body))
    await setup(hass, entry)
    weight = hass.states.get("sensor.trackcraft_weight")
    assert float(weight.state) == 79.93
    assert weight.attributes["unit_of_measurement"] == "kg"
    assert value(hass, "body_fat") == "17.8"
    assert float(value(hass, "muscle_mass")) == 38.2
    assert float(value(hass, "bone_mass")) == 3.4
    assert value(hass, "bmi") == "23.8"
    assert value(hass, "body_water") == STATE_UNKNOWN
    assert value(hass, "last_measurement") == "2026-12-26T06:00:00+00:00"
    # Nicht der ganze Verlauf, sondern ein Jahr
    calls = [c[1] for c in aioclient_mock.mock_calls if c[1].path.endswith("/body-measurements")]
    assert [set(c.query) for c in calls] == [{"from"}]


async def test_old_measurement_is_still_found(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry, freezer: Any
) -> None:
    freezer.move_to("2026-12-27T12:00:00Z")
    aioclient_mock.get(f"{API}/access", json=HEALTH)
    aioclient_mock.get(f"{API}/body-measurements?from=2025-12-27T00:00:00Z", json={"data": []})
    aioclient_mock.get(f"{API}/body-measurements", json={"data": [measurement("2024-03-01", 82_000)]})
    await setup(hass, entry)
    assert float(value(hass, "weight")) == 82


async def test_last_activity(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry) -> None:
    listed = [activity("Zugfahrt", vehicle={"status": "flagged"}), activity("Runde"), activity("Davor")]
    mock_api(aioclient_mock, ACTIVITIES, activities=(200, {"data": listed}))
    await setup(hass, entry)
    assert value(hass, "last_activity") == "Runde"
    assert value(hass, "last_activity_sport") == "cycling"
    assert value(hass, "last_activity_start") == "2026-12-26T09:30:00+00:00"
    assert float(value(hass, "last_activity_distance")) == 45.3
    assert float(value(hass, "last_activity_moving_time")) == 90


async def test_activity_with_gaps(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    odd = activity("x" * 300, sport_class="unknown", distance_m=None, vehicle={"status": "confirmed"})
    mock_api(aioclient_mock, ACTIVITIES, activities=(200, {"data": [odd]}))
    await setup(hass, entry)
    assert value(hass, "last_activity") == "x" * 255
    assert value(hass, "last_activity_sport") == STATE_UNKNOWN
    assert value(hass, "last_activity_distance") == STATE_UNKNOWN


@pytest.mark.parametrize(
    ("areas", "names"),
    [(HEALTH, ("weight", "last_measurement")), (ACTIVITIES, ("last_activity", "last_activity_start"))],
)
async def test_nothing_recorded_yet(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    entry: MockConfigEntry,
    areas: dict[str, Any],
    names: tuple[str, ...],
) -> None:
    mock_api(aioclient_mock, areas)
    await setup(hass, entry)
    for name in names:
        assert value(hass, name) == STATE_UNKNOWN


async def test_health_only_when_granted(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    mock_api(aioclient_mock)
    await setup(hass, entry)
    assert hass.states.get("sensor.trackcraft_weight") is None
    assert not [c for c in aioclient_mock.mock_calls if "body-measurements" in c[1].path]
