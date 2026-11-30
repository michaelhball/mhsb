"""Tests for the redirect from the site's other addresses to its main address."""

import pytest

from app.config import Config

REDIRECT_HOSTS = sorted(Config.REDIRECT_HOSTS)


@pytest.mark.parametrize("host", REDIRECT_HOSTS)
def test_other_addresses_redirect_to_the_main_address(client, host):
    response = client.get("/mixes?tags=house", base_url=f"https://{host}")
    assert response.status_code == 301
    assert response.headers["Location"] == "https://agiantbunny.com/mixes?tags=house"


def test_redirect_keeps_a_path_without_a_query(client):
    response = client.get("/work", base_url="https://mhsb.me")
    assert response.headers["Location"] == "https://agiantbunny.com/work"


def test_redirect_ignores_the_port_and_the_case_of_the_host(client):
    response = client.get("/", base_url="http://MHSB.me:8080")
    assert response.status_code == 301
    assert response.headers["Location"] == "https://agiantbunny.com/"


def test_redirect_target_stays_on_the_main_address(client):
    response = client.get("//example.org/x", base_url="https://mhsb.me")
    assert response.headers["Location"].startswith("https://agiantbunny.com/")


def test_redirects_carry_the_security_headers(client):
    headers = client.get("/", base_url="https://mhsb.me").headers
    assert headers["Strict-Transport-Security"] == "max-age=63072000; includeSubDomains"
    assert headers["X-Content-Type-Options"] == "nosniff"


@pytest.mark.parametrize("host", ["agiantbunny.com", "localhost", "127.0.0.1:5000"])
def test_main_address_and_local_addresses_serve_the_page(client, host):
    assert client.get("/", base_url=f"http://{host}").status_code == 200
