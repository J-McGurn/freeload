"""Configuration read from environment variables.

Empty values count as unset, because GitHub Actions passes an empty string for
a secret that has not been created.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from email.utils import parseaddr
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT_LOCALE = "en-GB"
DEFAULT_COUNTRY = "GB"
DEFAULT_TIMEZONE = "Europe/London"
DEFAULT_SMTP_PORT = 587
SECURITY_MODES = ("auto", "starttls", "ssl")


class ConfigError(Exception):
    """The configuration is missing or invalid."""


@dataclass(frozen=True)
class AppConfig:
    epic_locale: str
    epic_country: str
    timezone: ZoneInfo


@dataclass(frozen=True)
class SMTPConfig:
    host: str
    port: int
    username: str
    password: str = field(repr=False)
    sender: str
    security: str  # "starttls" or "ssl"


@dataclass(frozen=True)
class SiteConfig:
    url: str  # no trailing slash
    api_key: str = field(repr=False)


def _get(env: Mapping[str, str], name: str, default: str = "") -> str:
    return env.get(name, "").strip() or default


def load_app_config(env: Mapping[str, str] | None = None) -> AppConfig:
    env = os.environ if env is None else env

    locale = _get(env, "EPIC_LOCALE", DEFAULT_LOCALE)
    if not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z]{2,4})?", locale):
        raise ConfigError(f"EPIC_LOCALE {locale!r} is not valid (example: en-GB).")

    country = _get(env, "EPIC_COUNTRY", DEFAULT_COUNTRY).upper()
    if not re.fullmatch(r"[A-Z]{2}", country):
        raise ConfigError(f"EPIC_COUNTRY {country!r} is not valid (example: GB).")

    zone_name = _get(env, "TIMEZONE", DEFAULT_TIMEZONE)
    try:
        zone = ZoneInfo(zone_name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ConfigError(
            f"TIMEZONE {zone_name!r} is not a known time zone "
            "(example: Europe/London)."
        ) from error

    return AppConfig(epic_locale=locale, epic_country=country, timezone=zone)


def _is_address(value: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+", value))


def load_smtp_config(env: Mapping[str, str] | None = None) -> SMTPConfig:
    env = os.environ if env is None else env

    missing = [
        name
        for name in ("SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD")
        if not _get(env, name)
    ]
    if missing:
        raise ConfigError(
            "Missing email configuration: " + ", ".join(missing) + ". Set these "
            "in your .env file, or as GitHub Actions secrets. See the README."
        )

    port_text = _get(env, "SMTP_PORT", str(DEFAULT_SMTP_PORT))
    if not (port_text.isdecimal() and 0 < int(port_text) <= 65535):
        raise ConfigError("SMTP_PORT must be a number such as 587 or 465.")
    port = int(port_text)

    security = _get(env, "SMTP_SECURITY", "auto").lower()
    if security not in SECURITY_MODES:
        raise ConfigError("SMTP_SECURITY must be auto, starttls or ssl.")
    if security == "auto":
        security = "ssl" if port == 465 else "starttls"

    username = _get(env, "SMTP_USERNAME")
    sender = _get(env, "SMTP_FROM", username)
    if not _is_address(parseaddr(sender)[1]):
        raise ConfigError(
            "SMTP_FROM must be an email address. Set it explicitly if your "
            "SMTP_USERNAME is not one."
        )

    return SMTPConfig(
        host=_get(env, "SMTP_HOST"),
        port=port,
        username=username,
        # Only newlines are removed; spaces can be part of a password.
        password=env["SMTP_PASSWORD"].strip("\r\n"),
        sender=sender,
        security=security,
    )


def load_site_config(env: Mapping[str, str] | None = None) -> SiteConfig:
    env = os.environ if env is None else env

    missing = [name for name in ("SITE_URL", "SITE_API_KEY") if not _get(env, name)]
    if missing:
        raise ConfigError(
            "Missing signup site configuration: " + ", ".join(missing) + ". Set "
            "these in your .env file, or in GitHub Actions."
        )

    url = _get(env, "SITE_URL").rstrip("/")
    parts = urlsplit(url)
    # The key and the subscribers' addresses must never travel unencrypted.
    local = parts.scheme == "http" and parts.hostname in ("localhost", "127.0.0.1")
    if not (parts.hostname and (parts.scheme == "https" or local)):
        raise ConfigError("SITE_URL must start with https://")

    return SiteConfig(url=url, api_key=_get(env, "SITE_API_KEY"))
