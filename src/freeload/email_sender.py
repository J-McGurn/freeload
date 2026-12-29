"""Render the Freeload email and send it over SMTP.

Nothing here knows about any particular storefront.
"""

from __future__ import annotations

import base64
import logging
import smtplib
import ssl
from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid, parseaddr
from importlib.resources import files
from itertools import groupby
from zoneinfo import ZoneInfo

from jinja2 import Environment, PackageLoader, StrictUndefined, select_autoescape

from freeload.config import SMTPConfig
from freeload.models import Giveaway

log = logging.getLogger(__name__)

APP_NAME = "Freeload"
TAGLINE = "Grab it. Keep it."
# The logo travels inside the email, so it shows without being hosted anywhere.
LOGO_CID = "freeload-logo"
DESCRIPTION_LIMIT = 220
TIMEOUT_SECONDS = 30
MICROSOFT_HOSTS = ("outlook.com", "office365.com", "live.com", "hotmail.com")

_templates = Environment(
    loader=PackageLoader("freeload", "templates"),
    autoescape=select_autoescape(["html"]),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)


class EmailError(Exception):
    """The email could not be sent."""


@dataclass(frozen=True)
class RenderedEmail:
    subject: str
    html: str
    text: str


def format_datetime(value: datetime, zone: ZoneInfo) -> str:
    local = value.astimezone(zone)
    # Built by hand: the "no leading zero" strftime code differs on Windows.
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M %Z}"


def _logo_bytes() -> bytes:
    return files("freeload").joinpath("templates", "logo.png").read_bytes()


def preview_html(rendered: RenderedEmail) -> str:
    """The HTML as a standalone page, with the logo inside it, for --dry-run."""
    data = base64.b64encode(_logo_bytes()).decode("ascii")
    return rendered.html.replace(f"cid:{LOGO_CID}", f"data:image/png;base64,{data}")


def shorten(text: str | None, limit: int = DESCRIPTION_LIMIT) -> str | None:
    if not text or len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(" ,.;:-")
    return f"{cut}…"


def _subject(giveaways: list[Giveaway]) -> str:
    stores = " and ".join(dict.fromkeys(g.store for g in giveaways))
    if len(giveaways) == 1:
        return f"{APP_NAME}: {giveaways[0].title} is free on {stores}"
    return f"{APP_NAME}: {len(giveaways)} free games on {stores}"


def render_email(giveaways: list[Giveaway], zone: ZoneInfo) -> RenderedEmail:
    """Render one email containing every giveaway, grouped by store."""
    if not giveaways:
        raise ValueError("Refusing to render an email with no games in it.")

    ordered = sorted(giveaways, key=lambda g: g.store)  # stable within a store
    stores = [
        {
            "name": store,
            "games": [
                {
                    "title": game.title,
                    "description": shorten(game.description),
                    "image_url": game.image_url,
                    "image_is_portrait": game.image_is_portrait,
                    "claim_url": game.claim_url,
                    "store_url": game.store_url,
                    "original_price": game.original_price,
                    "current_price": game.current_price,
                    "ends": format_datetime(game.end, zone),
                }
                for game in games
            ],
        }
        for store, games in groupby(ordered, key=lambda g: g.store)
    ]
    context = {
        "app_name": APP_NAME,
        "tagline": TAGLINE,
        "subject": _subject(giveaways),
        "stores": stores,
        "logo_src": f"cid:{LOGO_CID}",
    }
    return RenderedEmail(
        subject=context["subject"],
        html=_templates.get_template("email.html").render(context),
        text=_templates.get_template("email.txt").render(context),
    )


def build_message(rendered: RenderedEmail, config: SMTPConfig) -> EmailMessage:
    """Build a multipart message with plain-text and HTML versions."""
    display_name, address = parseaddr(config.sender)
    message = EmailMessage()
    message["Subject"] = rendered.subject
    message["From"] = formataddr((display_name or APP_NAME, address))
    message["To"] = ", ".join(config.recipients)
    message["Date"] = formatdate()
    # Use the sender's domain so the local machine name is not disclosed.
    message["Message-ID"] = make_msgid(domain=address.rsplit("@", 1)[1])
    message.set_content(rendered.text)
    message.add_alternative(rendered.html, subtype="html")
    message.get_payload()[1].add_related(
        _logo_bytes(),
        maintype="image",
        subtype="png",
        cid=f"<{LOGO_CID}>",
        filename="freeload-logo.png",
        disposition="inline",
    )
    return message


def _login_hint(host: str) -> str:
    if host.lower().endswith(MICROSOFT_HOSTS):
        return (
            " Microsoft requires OAuth2 for personal Outlook.com accounts, so "
            "password login does not work for them. See the README."
        )
    if host.lower().endswith("gmail.com"):
        return " Gmail needs an App Password, not your normal password."
    return ""


def send_message(message: EmailMessage, config: SMTPConfig) -> None:
    """Send over an encrypted connection with certificate checking.

    There is deliberately no unencrypted option. Error messages never include
    credentials or addresses, because CI logs can be public.
    """
    context = ssl.create_default_context()
    try:
        if config.security == "ssl":
            server = smtplib.SMTP_SSL(
                config.host, config.port, timeout=TIMEOUT_SECONDS, context=context
            )
        else:
            server = smtplib.SMTP(config.host, config.port, timeout=TIMEOUT_SECONDS)
        with server:
            if config.security != "ssl":
                # Raises if the server cannot encrypt; login never happens.
                server.starttls(context=context)
            server.login(config.username, config.password)
            refused = server.send_message(message)
    except smtplib.SMTPAuthenticationError as error:
        raise EmailError(
            f"The SMTP server rejected the login (code {error.smtp_code}). Check "
            "SMTP_USERNAME and SMTP_PASSWORD." + _login_hint(config.host)
        ) from None
    except smtplib.SMTPRecipientsRefused:
        raise EmailError(
            "The SMTP server refused every recipient. Check EMAIL_TO."
        ) from None
    except smtplib.SMTPSenderRefused as error:
        raise EmailError(
            f"The SMTP server refused the sender (code {error.smtp_code}). Check "
            "SMTP_FROM."
        ) from None
    except ssl.SSLError as error:
        raise EmailError(
            f"Could not make a secure connection ({error.reason}). Check SMTP_PORT "
            "and SMTP_SECURITY: 587 uses starttls, 465 uses ssl."
        ) from None
    except (smtplib.SMTPException, OSError, ValueError) as error:
        # Only the error type: its text could contain addresses or credentials.
        raise EmailError(
            f"Could not send the email ({type(error).__name__}). Check SMTP_HOST, "
            "SMTP_PORT and your provider's settings."
        ) from None

    if refused:
        log.warning("%d recipient(s) were refused by the server.", len(refused))
