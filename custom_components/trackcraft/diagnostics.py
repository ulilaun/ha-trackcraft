"""Diagnosedaten ohne Adresse, Token, Namen und Messwerte (B5)."""

from typing import Any

from homeassistant.core import HomeAssistant

from .const import CONF_CA
from .coordinator import TrackCraftConfigEntry


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: TrackCraftConfigEntry) -> dict[str, Any]:
    """Nur Freigaben und Zustand des Abrufs; aufgezählt statt geschwärzt, damit nichts durchrutscht."""
    coordinator = entry.runtime_data
    data = coordinator.data
    return {
        "own_ca": CONF_CA in entry.data,
        "interval_minutes": coordinator.update_interval.total_seconds() / 60 if coordinator.update_interval else None,
        "last_update_success": coordinator.last_update_success,
        "areas": sorted(data.access.get("areas", [])),
        "usable_areas": sorted(data.areas),
        "modules": data.access.get("modules"),
        "timezone": data.access.get("timezone"),
        "sources_loaded": sorted(data.sources),
    }
