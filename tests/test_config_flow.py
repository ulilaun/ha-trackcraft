"""Einrichtung mit allen Fehlerfällen (V1 bis V7)."""

import ssl
from types import SimpleNamespace
from typing import Any

import aiohttp
import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.const import CONF_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.trackcraft.const import CONF_CA, CONF_INTERVAL, CONF_SETUP_CODE, CONF_SPORTS, DOMAIN

from .conftest import API, TOKEN, URL, access, error, mock_api, setup_code

INPUT = {CONF_URL: f"{URL}/", CONF_TOKEN: f" {TOKEN} "}
KEY = SimpleNamespace(host="trackcraft.home.arpa", port=443, ssl=True, is_ssl=True)


async def start(hass: HomeAssistant, values: dict[str, Any] = INPUT) -> dict[str, Any]:
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert flow["type"] is FlowResultType.MENU
    step = "code" if CONF_SETUP_CODE in values else "manual"
    flow = await hass.config_entries.flow.async_configure(flow["flow_id"], {"next_step_id": step})
    assert flow["type"] is FlowResultType.FORM
    return await hass.config_entries.flow.async_configure(flow["flow_id"], values)


async def test_setup(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, ca_pem: str) -> None:
    mock_api(aioclient_mock)
    result = await start(hass, {**INPUT, CONF_CA: ca_pem.replace("\n", " ")})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_URL: URL, CONF_TOKEN: TOKEN, CONF_CA: ca_pem}
    assert result["result"].state is ConfigEntryState.LOADED
    assert {call[3]["Authorization"] for call in aioclient_mock.mock_calls} == {f"Bearer {TOKEN}"}


@pytest.mark.parametrize(
    ("response", "key"),
    [
        ({"exc": aiohttp.ClientConnectorDNSError(KEY, OSError(-2, "x"))}, "cannot_resolve"),
        ({"exc": aiohttp.ClientConnectorError(KEY, ConnectionRefusedError())}, "cannot_connect"),
        ({"exc": TimeoutError()}, "cannot_connect"),
        ({"exc": aiohttp.ClientConnectorCertificateError(KEY, ssl.SSLCertVerificationError())}, "certificate"),
        ({"exc": aiohttp.ClientConnectorSSLError(KEY, ssl.SSLError())}, "certificate"),
        ({"status": 401, "json": error("invalid_token")}, "invalid_auth"),
        ({"status": 403, "json": error("host_not_allowed")}, "host_not_allowed"),
        # TrackCraft vor 1.5 kennt /access nicht
        ({"status": 404, "json": error("not_found")}, "unsupported"),
        ({"text": "<html>etwas anderes</html>"}, "unsupported"),
        ({"json": {"data": {}}}, "unsupported"),
        ({"status": 302}, "unsupported"),
        ({"status": 502}, "cannot_connect"),
        ({"exc": RuntimeError()}, "unknown"),
    ],
)
async def test_each_cause_has_its_message(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
    response: dict[str, Any],
    key: str,
) -> None:
    aioclient_mock.get(f"{API}/access", **response)
    result = await start(hass)
    assert result["errors"] == {"base": key}
    # TrackCraft zeigt das Token nur einmal; die Eingabe geht bei einem Fehler nicht verloren.
    suggested = {str(k): (k.description or {}).get("suggested_value") for k in result["data_schema"].schema}
    assert suggested[CONF_TOKEN] == INPUT[CONF_TOKEN]
    assert TOKEN not in caplog.text

    # Danach lässt sich derselbe Dialog zu Ende führen.
    mock_api(aioclient_mock)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_bad_fields_are_marked_without_request(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    result = await start(hass, {CONF_URL: "http://x.home.arpa", CONF_TOKEN: TOKEN, CONF_CA: "nein"})
    assert result["errors"] == {CONF_URL: "invalid_url", CONF_CA: "invalid_certificate"}
    broken = "-----BEGIN CERTIFICATE-----AAAA-----END CERTIFICATE-----"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**INPUT, CONF_CA: broken})
    assert result["errors"] == {CONF_CA: "invalid_certificate"}
    assert aioclient_mock.call_count == 0


async def test_same_access_only_once(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    mock_api(aioclient_mock)
    result = await start(hass)
    assert result["reason"] == "already_configured"


async def test_revoked_token_keeps_entities(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    mock_api(aioclient_mock)
    await hass.config_entries.async_setup(entry.entry_id)
    before = {e.unique_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)}

    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/access", status=401, json=error("invalid_token"))
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == ["reauth"]

    # Widerrufen lässt sich nicht zurücknehmen: das neue Token gehört zu einem anderen Zugang.
    mock_api(aioclient_mock, access(id="22222222-2222-4222-8222-222222222222"))
    result = await hass.config_entries.flow.async_configure(flows[0]["flow_id"], {CONF_TOKEN: "tc_neu"})
    await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful"
    assert entry.data == {CONF_URL: URL, CONF_TOKEN: "tc_neu"}
    assert entry.unique_id == "22222222-2222-4222-8222-222222222222"
    assert entry.state is ConfigEntryState.LOADED
    assert {e.unique_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)} == before


async def test_reconfigure_keeps_token(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry, ca_pem: str
) -> None:
    mock_api(aioclient_mock)
    result = await entry.start_reconfigure_flow(hass)
    assert TOKEN not in str([k.description for k in result["data_schema"].schema])
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_URL: URL, CONF_CA: ca_pem})
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {CONF_URL: URL, CONF_TOKEN: TOKEN, CONF_CA: ca_pem}

    # Geleertes CA-Feld: wieder die öffentlichen Stellen
    result = await entry.start_reconfigure_flow(hass)
    await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_URL: URL})
    await hass.async_block_till_done()
    assert entry.data == {CONF_URL: URL, CONF_TOKEN: TOKEN}


async def test_reconfigure_to_an_access_already_in_use(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    other = MockConfigEntry(domain=DOMAIN, unique_id="anderer", data={CONF_URL: URL, CONF_TOKEN: "tc_anderes"})
    other.add_to_hass(hass)
    mock_api(aioclient_mock)
    result = await other.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
    assert result["reason"] == "already_configured"
    assert other.data[CONF_TOKEN] == "tc_anderes"


async def test_interval(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry) -> None:
    mock_api(aioclient_mock)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.runtime_data.update_interval.total_seconds() == 15 * 60
    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(result["flow_id"], {CONF_SPORTS: [], CONF_INTERVAL: 30})
    await hass.async_block_till_done()
    assert entry.runtime_data.update_interval.total_seconds() == 30 * 60


async def test_setup_with_code(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, ca_pem: str) -> None:
    mock_api(aioclient_mock)
    result = await start(hass, {CONF_SETUP_CODE: f" {setup_code(ca=ca_pem)}\n"})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_URL: URL, CONF_TOKEN: TOKEN, CONF_CA: ca_pem}


@pytest.mark.parametrize(
    "code", [TOKEN, "tcsetup1.abc", setup_code(url="http://x.home.arpa"), setup_code(ca="kein Zertifikat")]
)
async def test_unusable_code(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, code: str) -> None:
    result = await start(hass, {CONF_SETUP_CODE: code})
    assert list(result["errors"].values()) == ["invalid_setup_code"]
    assert aioclient_mock.call_count == 0

    mock_api(aioclient_mock)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_SETUP_CODE: setup_code()})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_code_with_connection_error(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get(f"{API}/access", status=401, json=error("token_invalid"))
    result = await start(hass, {CONF_SETUP_CODE: setup_code()})
    assert result["errors"] == {"base": "invalid_auth"}


async def test_reauth_with_code_also_updates_the_ca(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry, ca_pem: str
) -> None:
    """Nach `cert --new-ca` und neuem Zugang genügt der neue Code."""
    mock_api(aioclient_mock)
    result = await entry.start_reauth_flow(hass)
    code = setup_code(token="tc_neu", ca=ca_pem)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_TOKEN: code})
    await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful"
    assert entry.data == {CONF_URL: URL, CONF_TOKEN: "tc_neu", CONF_CA: ca_pem}
