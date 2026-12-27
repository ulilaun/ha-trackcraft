"""TrackCraft: Werte aus dem eigenen Heimnetz, nur lesend."""

from homeassistant.const import CONF_TOKEN, CONF_URL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError

from .api import InvalidCertificateError
from .client import async_create_client
from .const import CONF_CA
from .coordinator import TrackCraftConfigEntry, TrackCraftCoordinator

PLATFORMS = [Platform.CALENDAR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: TrackCraftConfigEntry) -> bool:
    """Verbinden, erste Runde abfragen, Entitäten anlegen."""
    try:
        client = await async_create_client(hass, entry.data[CONF_URL], entry.data[CONF_TOKEN], entry.data.get(CONF_CA))
    except InvalidCertificateError as err:
        raise ConfigEntryError("The stored CA certificate cannot be read") from err
    coordinator = TrackCraftCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TrackCraftConfigEntry) -> bool:
    """Entitäten entfernen."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
