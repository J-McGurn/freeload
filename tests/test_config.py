import pytest

from freeload.config import ConfigError, load_app_config, load_smtp_config

ENV = {
    "SMTP_HOST": "smtp.example.com",
    "SMTP_USERNAME": "sender@example.com",
    "SMTP_PASSWORD": "test-password",
    "EMAIL_TO": "player@example.org",
}


def test_defaults_apply_to_unset_and_empty_values():
    config = load_app_config({"EPIC_LOCALE": "", "TIMEZONE": ""})
    assert (config.epic_locale, config.epic_country) == ("en-GB", "GB")
    assert str(config.timezone) == "Europe/London"
    smtp = load_smtp_config({**ENV, "SMTP_PORT": "", "SMTP_FROM": ""})
    assert (smtp.port, smtp.security) == (587, "starttls")
    assert smtp.sender == "sender@example.com"


def test_recipient_can_differ_from_sender_and_there_can_be_several():
    smtp = load_smtp_config({**ENV, "EMAIL_TO": "a@example.org, b@example.org"})
    assert smtp.recipients == ("a@example.org", "b@example.org")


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
        {"EMAIL_TO": "not-an-address"},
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
