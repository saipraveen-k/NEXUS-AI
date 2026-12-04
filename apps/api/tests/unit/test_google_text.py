"""Gmail message bodies become plain text; HTML is never passed through as markup."""

import base64

from app.integrations import oauth
from app.tools.google import _text


def _b64(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")


def test_prefers_plain_text_parts() -> None:
    payload = {
        "mimeType": "multipart/alternative",
        "parts": [
            {"mimeType": "text/plain", "body": {"data": _b64("Hello Ana")}},
            {"mimeType": "text/html", "body": {"data": _b64("<p>Hello <b>Ana</b></p>")}},
        ],
    }
    assert _text(payload) == "Hello Ana"


def test_strips_html_scripts_and_tags() -> None:
    html = "<style>p{}</style><p>Total &amp; due</p><script>alert(1)</script>"
    payload = {"mimeType": "text/html", "body": {"data": _b64(html)}}
    assert _text(payload) == "Total & due"


def test_pkce_challenge_is_s256() -> None:
    # RFC 7636 appendix B example.
    verifier = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
    assert oauth.challenge(verifier) == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"
