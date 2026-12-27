"""Ein Abruf je Runde für alle Entitäten."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import timedelta, tzinfo
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import AccessDeniedError, InvalidTokenError, TrackCraftClient, TrackCraftError
from .const import CONF_INTERVAL, DEFAULT_INTERVAL, DOMAIN, LOGGER, interval

type TrackCraftConfigEntry = ConfigEntry[TrackCraftCoordinator]


@dataclass
class TrackCraftData:
    """Stand einer Runde; eine Quelle fehlt, wenn ihr Bereich gesperrt ist oder der Abruf scheiterte."""

    access: dict[str, Any]
    timezone: tzinfo
    sources: dict[str, Any] = field(default_factory=dict)

    @property
    def areas(self) -> set[str]:
        """Freigegebene Bereiche, deren Modul an ist."""
        return set(self.access["usable_areas"])


class TrackCraftCoordinator(DataUpdateCoordinator[TrackCraftData]):
    """Fragt je Runde den Zugang und danach jede freie Quelle genau einmal ab."""

    config_entry: TrackCraftConfigEntry

    def __init__(self, hass: HomeAssistant, entry: TrackCraftConfigEntry, client: TrackCraftClient) -> None:
        """Abstand aus den Optionen."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=interval(entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL)),
        )
        # Bereich → Abruf; Bereiche ohne Eintrag (Segmente, Strecken) nutzt die Integration nicht.
        self._sources: dict[str, Callable[[], Awaitable[Any]]] = {
            "statistics": client.dashboard,
            "form": client.form,
            "plan": self._plan,
            "health": self._measurements,
            "activities": client.recent_activities,
        }
        self._timezone: tzinfo = dt_util.UTC
        self.client = client
        self._failed: set[str] = set()

    async def _async_update_data(self) -> TrackCraftData:
        try:
            access = await self.client.access()
        except InvalidTokenError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except TrackCraftError as err:
            raise UpdateFailed(str(err)) from err

        timezone = await dt_util.async_get_time_zone(access.get("timezone") or "UTC")
        self._timezone = timezone or dt_util.UTC
        data = TrackCraftData(access, self._timezone)
        wanted = [area for area in self._sources if area in data.areas]
        self._failed &= set(wanted)
        results = await asyncio.gather(*(self._fetch(area) for area in wanted))
        data.sources = {area: value for area, value in zip(wanted, results, strict=True) if value is not None}
        return data

    async def _plan(self) -> dict[str, Any]:
        """Ein Jahr voraus für die nächste Einheit; der Tag davor deckt den Tageswechsel ab."""
        today = dt_util.now(self._timezone).date()
        return await self.client.plan(today - timedelta(days=1), today + timedelta(days=366))

    async def _measurements(self) -> list[dict[str, Any]]:
        """Ein Jahr reicht für die letzten Werte; nicht jede Messung enthält alle."""
        return await self.client.measurements(dt_util.utcnow().date() - timedelta(days=365))

    async def _fetch(self, area: str) -> Any | None:
        """Eine Quelle; ihr Ausfall lässt die anderen weiterlaufen und steht einmal im Protokoll."""
        try:
            value = await self._sources[area]()
        except InvalidTokenError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except AccessDeniedError:
            # Freigabe während der Runde entzogen; die nächste Runde fragt nicht mehr danach.
            return None
        except TrackCraftError as err:
            if area not in self._failed:
                self._failed.add(area)
                LOGGER.warning("TrackCraft area %s not available: %s", area, err)
            return None
        if area in self._failed:
            self._failed.discard(area)
            LOGGER.info("TrackCraft area %s available again", area)
        return value
