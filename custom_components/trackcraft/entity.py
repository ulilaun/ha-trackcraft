"""Gemeinsames der Entitäten: Gerät, Kennung, Verfügbarkeit, Bereiche."""

from collections.abc import Callable, Iterable
from typing import Any

from homeassistant.const import CONF_URL
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import TrackCraftConfigEntry, TrackCraftCoordinator


@callback
def async_add_by_area(
    entry: TrackCraftConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    create: Callable[[set[str]], Iterable[Entity]],
) -> None:
    """Entitäten der freien Bereiche; kommt ein Bereich dazu, folgen seine ohne neue Einrichtung."""
    coordinator = entry.runtime_data
    added: set[str] = set()

    @callback
    def add_areas() -> None:
        new = coordinator.data.areas - added
        added.update(new)
        async_add_entities(create(new))

    add_areas()
    entry.async_on_unload(coordinator.async_add_listener(add_areas))


class TrackCraftEntity(CoordinatorEntity[TrackCraftCoordinator]):
    """Eine Entität aus der Quelle eines Bereichs."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TrackCraftCoordinator, area: str, key: str) -> None:
        """Kennungen hängen am Eintrag, damit sie einen Wechsel des Zugangs überstehen."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._area = area
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="TrackCraft",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=entry.data[CONF_URL],
        )

    @property
    def _source(self) -> dict[str, Any] | None:
        return self.coordinator.data.sources.get(self._area)

    @property
    def available(self) -> bool:
        """Nicht verfügbar, wenn der Bereich gesperrt ist oder seine Quelle ausfiel."""
        return super().available and self._source is not None
