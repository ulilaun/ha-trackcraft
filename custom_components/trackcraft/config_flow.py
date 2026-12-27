"""Einrichtung, erneute Anmeldung, Änderung und Optionen."""

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.const import CONF_TOKEN, CONF_URL
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import InvalidCertificateError, InvalidUrlError, TrackCraftError, normalize_ca, normalize_url
from .client import async_create_client
from .const import CONF_CA, CONF_INTERVAL, DEFAULT_INTERVAL, DOMAIN, LOGGER, MAX_INTERVAL, MIN_INTERVAL

# hassfest erlaubt in Übersetzungen keine Adressen.
EXAMPLE_URL = "https://trackcraft.home.arpa"

URL = TextSelector(TextSelectorConfig(type=TextSelectorType.URL))
TOKEN = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="off"))
CA = TextSelector(TextSelectorConfig(multiline=True))

USER_SCHEMA = vol.Schema({vol.Required(CONF_URL): URL, vol.Required(CONF_TOKEN): TOKEN, vol.Optional(CONF_CA): CA})
# Beim Ändern bleibt das Token stehen, wenn das Feld leer ist; angezeigt wird es nie.
RECONFIGURE_SCHEMA = vol.Schema(
    {vol.Required(CONF_URL): URL, vol.Optional(CONF_TOKEN): TOKEN, vol.Optional(CONF_CA): CA}
)
REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_TOKEN): TOKEN})


class TrackCraftConfigFlow(ConfigFlow, domain=DOMAIN):
    """Dialoge der Integration."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlowWithReload:
        """Abfrageabstand."""
        return TrackCraftOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Adresse, Token und CA."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data, access_id = await self._check(user_input, errors)
            if access_id:
                await self.async_set_unique_id(access_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="TrackCraft", data=data)
        return self._form("user", USER_SCHEMA, user_input, errors)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Das Token gilt nicht mehr."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Neues Token eingeben."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data, access_id = await self._check({**entry.data, **user_input}, errors)
            if access_id:
                return await self._save(entry, access_id, data)
        return self.async_show_form(step_id="reauth_confirm", data_schema=REAUTH_SCHEMA, errors=errors)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Adresse, Token oder CA ändern."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            token = user_input.get(CONF_TOKEN) or entry.data[CONF_TOKEN]
            data, access_id = await self._check({**user_input, CONF_TOKEN: token}, errors)
            if access_id:
                return await self._save(entry, access_id, data)
        # Eben Eingegebenes bleibt nach einem Fehler stehen, das gespeicherte Token zeigt der Dialog nie.
        stored = {k: v for k, v in entry.data.items() if k != CONF_TOKEN}
        return self._form("reconfigure", RECONFIGURE_SCHEMA, user_input or stored, errors)

    def _form(
        self, step: str, schema: vol.Schema, values: Mapping[str, Any] | None, errors: dict[str, str]
    ) -> ConfigFlowResult:
        """Formular mit den bisherigen Werten."""
        return self.async_show_form(
            step_id=step,
            data_schema=self.add_suggested_values_to_schema(schema, values),
            errors=errors,
            description_placeholders={"example_url": EXAMPLE_URL},
        )

    async def _save(self, entry: ConfigEntry, access_id: str, data: dict[str, Any]) -> ConfigFlowResult:
        """Nach einem Widerruf gehört das neue Token zu einem neuen Zugang; der Eintrag und seine Entitäten bleiben."""
        other = self.hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, access_id)
        if other and other.entry_id != entry.entry_id:
            return self.async_abort(reason="already_configured")
        return self.async_update_reload_and_abort(entry, unique_id=access_id, data=data)

    async def _check(self, values: Mapping[str, Any], errors: dict[str, str]) -> tuple[dict[str, Any], str | None]:
        """Eingaben prüfen und den Zugang lesen; bei Fehlern keine Kennung."""
        data: dict[str, Any] = {CONF_TOKEN: values[CONF_TOKEN].strip()}
        try:
            data[CONF_URL] = normalize_url(values[CONF_URL])
        except InvalidUrlError:
            errors[CONF_URL] = "invalid_url"
        try:
            if ca := normalize_ca(values.get(CONF_CA)):
                data[CONF_CA] = ca
        except InvalidCertificateError:
            errors[CONF_CA] = "invalid_certificate"
        if errors:
            return data, None
        try:
            client = await async_create_client(self.hass, data[CONF_URL], data[CONF_TOKEN], data.get(CONF_CA))
            access = await client.access()
        except InvalidCertificateError:
            errors[CONF_CA] = "invalid_certificate"
        except TrackCraftError as err:
            LOGGER.debug("Setup check failed: %s", err)
            errors["base"] = err.key
        except Exception:
            LOGGER.exception("Unexpected error while checking the connection")
            errors["base"] = "unknown"
        else:
            return data, access["id"]
        return data, None


class TrackCraftOptionsFlow(OptionsFlowWithReload):
    """Abfrageabstand in Minuten."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Einzige Seite."""
        if user_input is not None:
            return self.async_create_entry(data={CONF_INTERVAL: int(user_input[CONF_INTERVAL])})
        number = NumberSelector(
            NumberSelectorConfig(
                min=MIN_INTERVAL, max=MAX_INTERVAL, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="min"
            )
        )
        current = self.config_entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL)
        return self.async_show_form(
            step_id="init", data_schema=vol.Schema({vol.Required(CONF_INTERVAL, default=current): number})
        )
