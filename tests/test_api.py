"""Adresse, Zertifikat und Fehlerursachen."""

import ssl

import pytest

from custom_components.trackcraft import api


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("https://trackcraft.home.arpa", "https://trackcraft.home.arpa"),
        (" trackcraft.home.arpa/ ", "https://trackcraft.home.arpa"),
        ("https://trackcraft.home.arpa:8443/statistik?x=1#y", "https://trackcraft.home.arpa:8443"),
        ("trackcraft.home.arpa:8443", "https://trackcraft.home.arpa:8443"),
    ],
)
def test_url_is_shortened(text: str, expected: str) -> None:
    assert api.normalize_url(text) == expected


@pytest.mark.parametrize(
    "text", ["", "http://trackcraft.home.arpa", "https://", "https://a:b@x.home.arpa", "https://x:y"]
)
def test_unusable_url(text: str) -> None:
    with pytest.raises(api.InvalidUrlError):
        api.normalize_url(text)


def test_ca_survives_pasting(ca_pem: str) -> None:
    """Einzeilige Felder machen aus Zeilenumbrüchen Leerzeichen."""
    assert api.normalize_ca(ca_pem.replace("\n", " ")) == ca_pem
    assert api.normalize_ca(ca_pem.replace("\n", "\r\n")) == ca_pem
    assert api.normalize_ca(ca_pem + ca_pem) == ca_pem + ca_pem
    assert api.normalize_ca("  ") is None


def test_ca_is_the_only_trust_and_always_checked(ca_pem: str) -> None:
    context = api.create_ssl_context(ca_pem)
    assert len(context.get_ca_certs()) == 1
    assert context.verify_mode is ssl.CERT_REQUIRED
    assert context.check_hostname


def test_no_certificate() -> None:
    with pytest.raises(api.InvalidCertificateError):
        api.normalize_ca("kein Zertifikat")
    with pytest.raises(api.InvalidCertificateError):
        api.create_ssl_context(api.normalize_ca("-----BEGIN CERTIFICATE-----AAAA-----END CERTIFICATE-----"))
