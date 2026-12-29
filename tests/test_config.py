import pytest

from freeload.config import (
    ConfigError,
    load_app_config,
    load_site_config,
    load_smtp_config,
)

ENV = {
    "SMTP_HOST": "smtp.example.com",
    "SMTP_USERNAME": "sender@example.com",
    "SMTP_PASSWORD": "test-password",
}


def test_defaults_apply_to_unset_and_empty_values():
    config = load_app_config({"EPIC_LOCALE": "", "TIMEZONE": ""})
    assert (config.epic_locale, config.epic_country) == ("en-GB", "GB")
    assert str(config.timezone) == "Europe/London"
    smtp = load_smtp_config({**ENV, "SMTP_PORT": "", "SMTP_FROM": ""})
    assert (smtp.port, smtp.security) == (587, "starttls")
    assert smtp.sender == "sender@example.com"


SITE = {"SITE_URL": "https://get.example.workers.dev/", "SITE_API_KEY": "test-key"}


def test_the_site_address_is_tidied_and_the_key_stays_out_of_the_repr():
    site = load_site_config(SITE)
    assert site.url == "https://get.example.workers.dev"
    assert "test-key" not in repr(site)
    assert load_site_config({**SITE, "SITE_URL": "http://127.0.0.1:8787"}).url


@pytest.mark.parametrize("url", ["http://example.com", "example.com", "ftp://x"])
def test_the_site_must_be_encrypted(url):
    with pytest.raises(ConfigError):
        load_site_config({**SITE, "SITE_URL": url})


def test_a_missing_site_setting_is_named():
    with pytest.raises(ConfigError, match="SITE_URL, SITE_API_KEY"):
        load_site_config({})


def test_port_465_uses_implicit_tls():
    assert load_smtp_config({**ENV, "SMTP_PORT": "465"}).security == "ssl"


def test_every_missing_setting_is_named():
    with pytest.raises(ConfigError) as caught:
        load_smtp_config({})
    for name in ENV:
        assert name in str(caught.value)


@pytest.mark.parametrize(
    "changes",
    [
        {"SMTP_PORT": "abc"},
        {"SMTP_PORT": "70000"},
        {"SMTP_SECURITY": "none"},
        {"SMTP_USERNAME": "apikey"},  # not an address and no SMTP_FROM
    ],
)
def test_invalid_email_settings_are_rejected(changes):
    with pytest.raises(ConfigError):
        load_smtp_config({**ENV, **changes})


@pytest.mark.parametrize(
    "env",
    [
        {"EPIC_LOCALE": "en-GB/../x"},
        {"EPIC_COUNTRY": "Britain"},
        {"TIMEZONE": "Mars/Olympus"},
    ],
)
def test_invalid_region_settings_are_rejected(env):
    with pytest.raises(ConfigError):
        load_app_config(env)


def test_password_is_not_in_the_repr():
    assert "test-password" not in repr(load_smtp_config(ENV))
