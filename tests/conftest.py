"""Erfundene Antworten von TrackCraft; Aufbau wie in dessen docs/api/openapi.yaml."""

import base64
import json
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from homeassistant.const import CONF_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.trackcraft.const import DOMAIN

URL = "https://trackcraft.home.arpa"
API = f"{URL}/api/v1"
TOKEN = "tc_erfundenes_token"
ACCESS_ID = "11111111-1111-4111-8111-111111111111"
SPORTS = ("cycling", "ebike", "running", "skiing", "swimming", "studio", "unknown", "all")


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations: None) -> None:
    """Home Assistant lädt custom_components/ in Tests nur auf Wunsch."""


def access(areas: tuple[str, ...] = ("statistics", "form"), **changes: Any) -> dict[str, Any]:
    return {
        "data": {
            "id": ACCESS_ID,
            "name": "Home Assistant",
            "areas": list(areas),
            "usable_areas": list(areas),
            "heart_rate": False,
            "plan_write": False,
            "modules": {"health": True, "form": True, "plan": True},
            "timezone": "Europe/Berlin",
            **changes,
        }
    }


def summary(sport: str, **values: Any) -> dict[str, Any]:
    return {
        "period": "x",
        "sport_class": sport,
        "count": 0,
        "distance_m": 0.0,
        "total_time_ms": 0,
        "moving_time_ms": 0,
        "elevation_gain_m": 0.0,
        "activities_without_distance": 0,
        "activities_without_elevation": 0,
        **values,
    }


def block(start: str, **by_sport: dict[str, Any]) -> dict[str, Any]:
    return {
        "period": "x",
        "from": start,
        "to": start,
        "summaries": [summary(s, **by_sport.get(s, {})) for s in SPORTS],
        "by_day": [],
    }


def dashboard() -> dict[str, Any]:
    ride = {"count": 2, "distance_m": 45300.0, "moving_time_ms": 5_400_000, "elevation_gain_m": 512.4}
    gym = {"count": 1, "moving_time_ms": 1_800_000, "activities_without_distance": 1, "activities_without_elevation": 1}
    both = {**ride, "count": 3, "moving_time_ms": 7_200_000}
    return {
        "data": {
            "week": block("2026-12-21"),
            "month": block("2026-12-01", cycling=ride, studio=gym, all=both),
            "year": block("2026-01-01", cycling=ride, studio=gym, all=both),
        }
    }


def form(first_date: str | None = "2026-01-02") -> dict[str, Any]:
    return {
        "data": {
            "first_date": first_date,
            "current": {"fitness": 41.2, "fatigue": 55.0, "form": -13.8, "load_7d": 380.0},
        }
    }


def unit(day: str, title: str, status: str = "planned", **values: Any) -> dict[str, Any]:
    return {
        "id": f"unit-{title}",
        "date": day,
        "sport_class": "cycling",
        "title": title,
        "note": None,
        "mode": "zones",
        "duration_min": None,
        "status": status,
        "load": {"total": 50.0, "minutes": 60},
        **values,
    }


def goal(day: str, name: str, **values: Any) -> dict[str, Any]:
    return {
        "id": f"goal-{name}",
        "date": day,
        "sport_class": "cycling",
        "name": name,
        "description": None,
        "url": None,
        "distance_m": None,
        "target_time_s": None,
        **values,
    }


def plan(units: list | None = None, goals: list | None = None, today: str = "2026-12-27") -> dict[str, Any]:
    return {"data": {"today": today, "units": units or [], "goals": goals or [], "zones_configured": True}}


def measurement(day: str, weight_g: int, **values: Any) -> dict[str, Any]:
    empty = dict.fromkeys(("body_fat_pct", "body_water_pct", "muscle_mass_g", "bone_mass_g", "bmi"))
    return {"id": day, "measured_at": f"{day}T06:00:00.000Z", "weight_g": weight_g, **empty, **values}


def activity(title: str, **values: Any) -> dict[str, Any]:
    return {
        "id": title,
        "title": title,
        "sport_class": "cycling",
        "start_time": "2026-12-26T09:30:00.000Z",
        "distance_m": 45300.0,
        "moving_time_ms": 5_400_000,
        "vehicle": None,
        **values,
    }


def error(code: str) -> dict[str, Any]:
    return {"error": {"code": code, "message": "erfunden", "details": {}}}


def mock_api(mocker: AiohttpClientMocker, access_json: dict | None = None, **sources: Any) -> None:
    """Alle Operationen belegen; eine Quelle als (Status, Antwort) überschreibt die Vorgabe."""
    mocker.clear_requests()
    mocker.get(f"{API}/access", json=access_json or access())
    for path, key, default in (
        ("/stats/dashboard", "statistics", dashboard()),
        ("/form", "form", form()),
        ("/plan", "plan", plan()),
        ("/body-measurements", "health", {"data": [], "meta": {"total": 0}}),
        ("/activities", "activities", {"data": [], "meta": {"total": 0}}),
    ):
        status, body = sources.get(key, (200, default))
        mocker.get(f"{API}{path}", status=status, json=body)


def setup_code(url: str = URL, token: str = TOKEN, ca: str | None = None, **more: Any) -> str:
    """Wie ihn TrackCraft beim Anlegen eines Zugangs zeigt."""
    content = json.dumps({"url": url, "token": token, "ca": ca, **more})
    return "tcsetup1." + base64.urlsafe_b64encode(content.encode()).decode().rstrip("=")


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, title="TrackCraft", unique_id=ACCESS_ID, data={CONF_URL: URL, CONF_TOKEN: TOKEN}
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture(scope="session")
def ca_pem() -> str:
    """Eine eben erzeugte CA; Zertifikate liegen nie im Repository."""
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Test CA")])
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .sign(key, hashes.SHA256())
    )
    return cert.public_bytes(serialization.Encoding.PEM).decode()
