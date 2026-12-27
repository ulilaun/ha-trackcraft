"""Client mit der Sitzung und den Zertifikaten von Home Assistant."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util.ssl import get_default_context

from .api import TrackCraftClient, create_ssl_context


async def async_create_client(hass: HomeAssistant, url: str, token: str, ca: str | None) -> TrackCraftClient:
    """Mit eigener CA gilt nur diese, sonst die öffentlichen; geprüft wird immer (V3)."""
    context = await hass.async_add_executor_job(create_ssl_context, ca) if ca else get_default_context()
    return TrackCraftClient(async_get_clientsession(hass), url, token, context)
