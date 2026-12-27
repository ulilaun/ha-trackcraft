"""Zugriff auf die REST-API von TrackCraft, nur lesend.

Der Vertrag steht in docs/api/openapi.yaml von TrackCraft. Meldungen enthalten nie das Token.
"""

import asyncio
import base64
import binascii
import json
import re
import ssl
from datetime import date, timedelta
from typing import Any

import aiohttp
from yarl import URL

TIMEOUT = aiohttp.ClientTimeout(total=20)
# Größte Spanne von `GET /plan`
PLAN_DAYS = timedelta(days=400)

SETUP_PREFIX = "tcsetup1."

_PEM = re.compile(r"-----BEGIN CERTIFICATE-----(.+?)-----END CERTIFICATE-----", re.DOTALL)


class TrackCraftError(Exception):
    """Grundklasse; `key` ist der Schlüssel der Fehlermeldung im Einrichtungsdialog."""

    key = "unknown"


class CannotResolveError(TrackCraftError):
    """Der Name lässt sich nicht auflösen."""

    key = "cannot_resolve"


class CannotConnectError(TrackCraftError):
    """TrackCraft antwortet nicht."""

    key = "cannot_connect"


class CertificateError(TrackCraftError):
    """Das Zertifikat gilt nicht für diese Adresse oder diese CA."""

    key = "certificate"


class InvalidTokenError(TrackCraftError):
    """Token falsch oder Zugang widerrufen (401)."""

    key = "invalid_auth"


class HostNotAllowedError(TrackCraftError):
    """Der Name steht nicht in `allowed_origins` (403 host_not_allowed)."""

    key = "host_not_allowed"


class AccessDeniedError(TrackCraftError):
    """Der Bereich ist für den Zugang gesperrt (andere 403)."""


class UnsupportedError(TrackCraftError):
    """Unter der Adresse läuft kein TrackCraft ab 1.5."""

    key = "unsupported"


class InvalidUrlError(ValueError):
    """Keine brauchbare https-Adresse."""


class InvalidCertificateError(ValueError):
    """Der eingefügte Text ist kein Zertifikat."""


class InvalidSetupCodeError(ValueError):
    """Der eingefügte Text ist kein Einrichtungscode dieser Fassung."""


def is_setup_code(text: str) -> bool:
    """Ob der Text ein Einrichtungscode ist, kein Token."""
    return text.strip().startswith(SETUP_PREFIX)


def parse_setup_code(text: str) -> tuple[str, str, str | None]:
    """Adresse, Token und CA aus dem Einrichtungscode von TrackCraft (RFC-0011 dort)."""
    code = "".join(text.split())
    if not code.startswith(SETUP_PREFIX):
        raise InvalidSetupCodeError
    body = code.removeprefix(SETUP_PREFIX)
    try:
        content = json.loads(base64.b64decode(body + "=" * (-len(body) % 4), altchars=b"-_", validate=True))
        url, token, ca = content["url"], content["token"], content["ca"]
    except binascii.Error, ValueError, KeyError, TypeError:
        # Ohne Ursache: Sie könnte Teile des Tokens enthalten.
        raise InvalidSetupCodeError from None
    if not isinstance(url, str) or not isinstance(token, str) or not (ca is None or isinstance(ca, str)):
        raise InvalidSetupCodeError
    return url, token, ca


def normalize_url(text: str) -> str:
    """Adresse auf `https://name[:port]` kürzen; das Token geht nie unverschlüsselt ins Netz."""
    text = text.strip()
    if "://" not in text:
        text = f"https://{text}"
    try:
        url = URL(text)
        if url.scheme != "https" or not url.host or url.user or url.password:
            raise InvalidUrlError
        return str(url.origin())
    except ValueError as err:
        raise InvalidUrlError from err


def normalize_ca(text: str | None) -> str | None:
    """Zertifikate aus dem Text holen, auch wenn beim Einfügen die Zeilenumbrüche verloren gingen."""
    if not text or not text.strip():
        return None
    blocks = _PEM.findall(text)
    if not blocks:
        raise InvalidCertificateError
    pem = ""
    for block in blocks:
        body = "".join(block.split())
        lines = "\n".join(body[i : i + 64] for i in range(0, len(body), 64))
        pem += f"-----BEGIN CERTIFICATE-----\n{lines}\n-----END CERTIFICATE-----\n"
    return pem


def create_ssl_context(ca: str) -> ssl.SSLContext:
    """TLS nur mit der angegebenen CA; Name und Kette werden immer geprüft."""
    try:
        return ssl.create_default_context(cadata=ca)
    except (ssl.SSLError, ValueError) as err:
        raise InvalidCertificateError from err


class TrackCraftClient:
    """Liest einzelne Operationen mit dem Token eines Zugangs."""

    def __init__(self, session: aiohttp.ClientSession, url: str, token: str, context: ssl.SSLContext) -> None:
        """`url` ist eine Adresse aus `normalize_url`."""
        self._session = session
        self._base = f"{url}/api/v1"
        self._token = token
        self._ssl = context

    async def access(self) -> dict[str, Any]:
        """Der eigene Zugang: Bereiche, Module, Zeitzone."""
        data = await self._get("/access")
        if not isinstance(data.get("id"), str) or not isinstance(data.get("usable_areas"), list):
            raise UnsupportedError("GET /access: unexpected response")
        return data

    async def dashboard(self) -> dict[str, Any]:
        """Woche, Monat und Jahr."""
        return await self._get("/stats/dashboard")

    async def form(self) -> dict[str, Any]:
        """Fitness, Ermüdung und Form heute."""
        return await self._get("/form?forecast_days=0")

    async def plan(self, first: date, last: date) -> dict[str, Any]:
        """Einheiten von `first` bis `last` (höchstens `PLAN_DAYS`) und alle Ziele."""
        return await self._get(f"/plan?from={first}&to={last}")

    async def units(self, first: date, last: date) -> list[dict[str, Any]]:
        """Einheiten eines beliebig langen Zeitraums."""
        units: list[dict[str, Any]] = []
        while first <= last:
            until = min(last, first + PLAN_DAYS)
            units += (await self.plan(first, until))["units"]
            first = until + timedelta(days=1)
        return units

    async def recent_activities(self) -> list[dict[str, Any]]:
        """Die jüngsten Aktivitäten, neueste zuerst; mehrere, weil markierte Fahrzeugfahrten nicht zählen."""
        return await self._get("/activities?sort=-start_time&limit=10", list)

    async def measurements(self, since: date) -> list[dict[str, Any]]:
        """Messungen ab `since`, älteste zuerst; gibt es keine, alle."""
        recent = await self._get(f"/body-measurements?from={since}T00:00:00Z", list)
        return recent or await self._get("/body-measurements", list)

    async def _get[T: (dict[str, Any], list[dict[str, Any]])](self, path: str, kind: type[T] = dict) -> T:
        operation = f"GET {path.partition('?')[0]}"
        try:
            # Keine Weiterleitungen: Das Token geht nur an die eingerichtete Adresse.
            async with self._session.get(
                f"{self._base}{path}",
                headers={"Authorization": f"Bearer {self._token}"},
                ssl=self._ssl,
                timeout=TIMEOUT,
                allow_redirects=False,
            ) as response:
                status = response.status
                body = await _json(response)
        except aiohttp.ClientConnectorDNSError as err:
            raise CannotResolveError(f"{operation}: name cannot be resolved") from err
        except (aiohttp.ClientSSLError, ssl.SSLError) as err:
            raise CertificateError(f"{operation}: certificate check failed") from err
        except (aiohttp.ClientError, TimeoutError, asyncio.IncompleteReadError, OSError) as err:
            raise CannotConnectError(f"{operation}: {type(err).__name__}") from err

        if status == 200 and isinstance(body.get("data"), kind):
            return body["data"]
        error = body.get("error")
        code = error.get("code") if isinstance(error, dict) else None
        message = f"{operation}: {status} {code or ''}".rstrip()
        if status == 401:
            raise InvalidTokenError(message)
        if status == 403 and code == "host_not_allowed":
            raise HostNotAllowedError(message)
        if status == 403 and code:
            raise AccessDeniedError(message)
        if status >= 500:
            raise CannotConnectError(message)
        raise UnsupportedError(message)


async def _json(response: aiohttp.ClientResponse) -> dict[str, Any]:
    """Antwort als Objekt; leer, wenn es kein JSON-Objekt ist."""
    try:
        body = await response.json(content_type=None)
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}
