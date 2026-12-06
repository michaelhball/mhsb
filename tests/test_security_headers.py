"""Tests for the response headers that create_app() adds to every response."""

import re

import pytest

from app import create_app
from app.config import Config

HTML_PATHS = [
    "/",
    "/mixes",
    "/mixes?tags=house",
    "/work",
    "/discogs-alert",
    "/pods",
    "/pods/privacy",
    "/does-not-exist",
]


def _csp_directives(response) -> dict[str, str]:
    """Split a Content-Security-Policy header into {directive name: sources}."""
    directives = {}
    for part in response.headers["Content-Security-Policy"].split(";"):
        name, _, sources = part.strip().partition(" ")
        directives[name] = sources
    return directives


@pytest.mark.parametrize(
    "path", [*HTML_PATHS, "/cv", "/static/favicon.ico", "/static/favicon.svg", "/robots.txt", "/sitemap.xml"]
)
def test_every_response_carries_the_baseline_headers(client, path):
    headers = client.get(path).headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert headers["Strict-Transport-Security"] == "max-age=63072000; includeSubDomains"
    assert headers["Cross-Origin-Opener-Policy"] == "same-origin"
    assert headers["Cross-Origin-Resource-Policy"] == "same-origin"
    assert "camera=()" in headers["Permissions-Policy"]
    assert "microphone=()" in headers["Permissions-Policy"]
    assert "geolocation=()" in headers["Permissions-Policy"]


@pytest.mark.parametrize("path", HTML_PATHS)
def test_html_pages_carry_a_strict_content_security_policy(client, path):
    csp = _csp_directives(client.get(path))
    assert csp["default-src"] == "'none'"
    assert csp["img-src"] == "'self'"
    assert csp["font-src"] == "'self'"
    assert csp["frame-src"] == "https://w.soundcloud.com"
    assert csp["base-uri"] == "'none'"
    assert csp["form-action"] == "'none'"
    assert csp["frame-ancestors"] == "'none'"
    assert re.fullmatch(r"'self' 'nonce-[A-Za-z0-9_-]{16,}'", csp["style-src"])
    assert "script-src" not in csp  # default-src 'none' blocks every script
    assert "unsafe" not in client.get(path).headers["Content-Security-Policy"]


def test_pdf_responses_carry_no_content_security_policy(client):
    assert "Content-Security-Policy" not in client.get("/cv").headers


def test_csp_nonce_changes_on_every_response(client):
    first = _csp_directives(client.get("/mixes"))["style-src"]
    second = _csp_directives(client.get("/mixes"))["style-src"]
    assert first != second


def test_music_style_block_uses_the_nonce_from_the_header(client):
    response = client.get("/mixes")
    nonce = re.search(r"'nonce-([^']+)'", response.headers["Content-Security-Policy"]).group(1)
    assert f'<style nonce="{nonce}">' in response.get_data(as_text=True)


@pytest.mark.parametrize("path", HTML_PATHS)
def test_pages_use_no_inline_styles_scripts_or_event_handlers(client, path):
    html = client.get(path).get_data(as_text=True)
    assert " style=" not in html
    assert "<script" not in html
    assert not re.search(r"\son[a-z]+=", html)
    # Every <style> block carries a nonce.
    assert len(re.findall(r"<style\b", html)) == len(re.findall(r"<style nonce=", html))


def test_soundcloud_frames_are_sandboxed(client):
    html = client.get("/mixes").get_data(as_text=True)
    frames = re.findall(r"<iframe\b[^>]*>", html)
    assert frames
    for frame in frames:
        sandbox = re.search(r'sandbox="([^"]*)"', frame).group(1).split()
        assert "allow-top-navigation" not in sandbox
        assert 'src="https://w.soundcloud.com/player/' in frame


def test_new_tab_links_drop_the_opener(client):
    for path in ["/", "/mixes", "/work", "/discogs-alert"]:
        html = client.get(path).get_data(as_text=True)
        for link in re.findall(r"<a\b[^>]*target=\"_blank\"[^>]*>", html):
            assert "noopener" in link, link


def test_app_starts_without_a_secret_key(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)

    class NoKeyConfig(Config):
        SECRET_KEY = None

    assert create_app(NoKeyConfig).test_client().get("/").status_code == 200
