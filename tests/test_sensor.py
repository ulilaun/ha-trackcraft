"""Entitäten, fehlende Werte und Ausfälle."""

import json
from pathlib import Path

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.trackcraft.const import CONF_INTERVAL, CONF_SPORTS, DOMAIN
from custom_components.trackcraft.diagnostics import async_get_config_entry_diagnostics
from custom_components.trackcraft.sensor import SENSORS

from .conftest import API, TOKEN, URL, access, error, form, measurement, mock_api


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def state(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> str | None:
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{key}")
    found = hass.states.get(entity_id) if entity_id else None
    return found.state if found else None


async def test_values(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry) -> None:
    mock_api(aioclient_mock)
    await setup(hass, entry)
    assert float(state(hass, entry, "distance_month")) == 45.3
    assert float(state(hass, entry, "moving_time_month")) == 2
    assert float(state(hass, entry, "elevation_gain_month")) == 512.4
    assert state(hass, entry, "activities_month") == "3"
    assert state(hass, entry, "form") == "-13.8"
    assert state(hass, entry, "load_7d") == "380.0"
    # Woche ohne Training: wirklich 0
    assert float(state(hass, entry, "distance_week")) == 0
    assert state(hass, entry, "activities_week") == "0"

    month = hass.states.get("sensor.trackcraft_distance_this_month")
    assert month.attributes["last_reset"] == "2026-12-01T00:00:00+01:00"
    assert month.attributes["unit_of_measurement"] == "km"
    # Je Runde jede Quelle einmal
    assert aioclient_mock.call_count == 3


async def choose(hass: HomeAssistant, entry: MockConfigEntry, *sports: str) -> None:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(result["flow_id"], {CONF_SPORTS: list(sports), CONF_INTERVAL: 15})
    await hass.async_block_till_done()


async def test_sports_are_chosen_in_the_options(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    mock_api(aioclient_mock)
    await setup(hass, entry)

    def entities() -> list[er.RegistryEntry]:
        return er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)

    totals = 4 * 3 + 4
    assert len(entities()) == totals
    await choose(hass, entry, "studio", "cycling")
    assert len(entities()) == totals + 2 * 4 * 3
    assert not [e for e in entities() if e.disabled]
    assert float(state(hass, entry, "cycling_distance_month")) == 45.3

    # Abgewählt: weg, statt dauerhaft „nicht verfügbar“
    await choose(hass, entry, "studio")
    assert len(entities()) == totals + 4 * 3
    assert state(hass, entry, "cycling_distance_month") is None


async def test_missing_values_are_unknown(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    """Im Studio gibt es keine Distanz; ohne Aktivitäten gibt es keine Form."""
    mock_api(aioclient_mock, form=(200, form(first_date=None)))
    await setup(hass, entry)
    await choose(hass, entry, "studio")
    assert state(hass, entry, "studio_distance_month") == STATE_UNKNOWN
    assert float(state(hass, entry, "studio_moving_time_month")) == 0.5
    assert state(hass, entry, "fitness") == STATE_UNKNOWN


async def test_areas_decide(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry) -> None:
    mock_api(aioclient_mock, access(("statistics", "health")))
    await setup(hass, entry)
    assert state(hass, entry, "fitness") is None
    assert not [c for c in aioclient_mock.mock_calls if c[1].path.endswith("/form")]

    # Freigabe kommt dazu, ohne neue Einrichtung
    mock_api(aioclient_mock)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert state(hass, entry, "fitness") == "41.2"

    # und fällt wieder weg
    mock_api(aioclient_mock, access(("statistics",)))
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert state(hass, entry, "fitness") == STATE_UNAVAILABLE
    assert float(state(hass, entry, "distance_month")) == 45.3


async def test_one_source_fails(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    mock_api(aioclient_mock, form=(500, error("internal_error")))
    await setup(hass, entry)
    await entry.runtime_data.async_refresh()
    assert state(hass, entry, "fitness") == STATE_UNAVAILABLE
    assert float(state(hass, entry, "distance_month")) == 45.3
    assert caplog.text.count("area form not available") == 1

    mock_api(aioclient_mock)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert state(hass, entry, "fitness") == "41.2"


async def test_unreachable_is_logged_once(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    mock_api(aioclient_mock)
    await setup(hass, entry)
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/access", exc=TimeoutError())
    await entry.runtime_data.async_refresh()
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert state(hass, entry, "distance_month") == STATE_UNAVAILABLE
    assert len([r for r in caplog.records if r.levelname in ("WARNING", "ERROR") and "GET /access" in r.message]) == 1
    assert TOKEN not in caplog.text


async def test_start_without_trackcraft_and_unload(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    aioclient_mock.get(f"{API}/access", exc=TimeoutError())
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    mock_api(aioclient_mock)
    await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_diagnostics_hold_nothing_private(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    health = {"data": [measurement("2026-12-26", 79_930)]}
    mock_api(aioclient_mock, access(("statistics", "form", "health")), health=(200, health))
    await setup(hass, entry)
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["sources_loaded"] == ["form", "health", "statistics"]
    text = json.dumps(diagnostics)
    for private in (TOKEN, URL, "45300", "41.2", "79930", "Home Assistant"):
        assert private not in text


def test_translations_are_complete() -> None:
    folder = Path(__file__).parent.parent / "custom_components/trackcraft/translations"
    de, en = (json.loads((folder / f"{lang}.json").read_text(encoding="utf-8")) for lang in ("de", "en"))

    def keys(node: object, path: str = "") -> set[str]:
        if not isinstance(node, dict):
            return {path}
        return {k for name, child in node.items() for k in keys(child, f"{path}.{name}")}

    assert keys(de) == keys(en)
    assert set(de["entity"]["sensor"]) == {d.key for d in SENSORS}
