"""Email rendering and SMTP sending."""

import smtplib
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from freeload import email_sender
from freeload.config import SMTPConfig
from freeload.email_sender import (
    EmailError,
    Mailer,
    RecipientRefused,
    build_message,
    render_email,
)
from freeload.models import Giveaway

LONDON = ZoneInfo("Europe/London")
CONFIG = SMTPConfig(
    host="smtp.example.com",
    port=587,
    username="sender@example.com",
    password="test-password",
    sender="sender@example.com",
    security="starttls",
)


def giveaway(**changes):
    start = datetime(2026, 12, 27, 16, tzinfo=timezone.utc)
    game = Giveaway(
        store="Epic Games",
        offer_id="mv3",
        title="Monument Valley 3",
        start=start,
        end=start + timedelta(days=1),
        store_url="https://store.epicgames.com/en-GB/free-games",
        claim_url="https://store.epicgames.com/en-GB/p/monument-valley-3-e8f642",
        description="Guide Noor on a new adventure.",
        image_url="https://cdn.example/wide.jpg",
    )
    return replace(game, **changes)


def test_email_contains_the_game_details():
    email = render_email([giveaway(original_price="£11.89")], LONDON)
    assert email.subject == "Freeload: Monument Valley 3 is free on Epic Games"
    for body in (email.html, email.text):
        assert "Monument Valley 3" in body
        assert "Guide Noor" in body
        assert "FREE" in body
        assert "£11.89" in body
        assert "Monday 28 December 2026 at 16:00 GMT" in body
        assert "monument-valley-3-e8f642" in body
        assert "Delivered by Freeload." in body
    assert "Grab it. Keep it." in email.html
    assert "Epic Games &mdash; Free Games Available!" in email.html
    assert "<s " in email.html


def test_expiry_is_shown_in_the_configured_time_zone():
    end = datetime(2026, 7, 2, 15, tzinfo=timezone.utc)
    email = render_email([giveaway(end=end)], LONDON)
    assert "Thursday 2 July 2026 at 16:00 BST" in email.text


def test_unknown_original_price_shows_only_free():
    email = render_email([giveaway(original_price=None)], LONDON)
    assert "<s " not in email.html
    assert "£" not in email.html + email.text


def test_every_game_is_in_the_same_email():
    games = [giveaway(offer_id=str(n), title=f"Game {n}") for n in range(12)]
    email = render_email(games, LONDON)
    assert email.subject == "Freeload: 12 free games on Epic Games"
    assert email.html.count("Claim free game") == 12
    assert all(f"Game {n}" in email.text for n in range(12))


def test_missing_artwork_still_renders():
    email = render_email([giveaway(image_url=None)], LONDON)
    assert email.html.count("<img") == 1  # only the logo
    assert "Monument Valley 3" in email.html


def test_portrait_artwork_is_not_stretched():
    email = render_email([giveaway(image_is_portrait=True)], LONDON)
    assert 'width="260"' in email.html


def test_missing_description_still_renders():
    email = render_email([giveaway(description=None)], LONDON)
    assert "None" not in email.html + email.text
    assert "Monument Valley 3" in email.html


def test_missing_claim_url_produces_no_broken_link():
    email = render_email([giveaway(claim_url=None)], LONDON)
    assert "Claim free game" not in email.html
    assert 'href=""' not in email.html
    assert "None" not in email.html + email.text
    assert "https://store.epicgames.com/en-GB/free-games" in email.html
    assert "No direct link" in email.text


def test_long_descriptions_are_shortened():
    email = render_email([giveaway(description="word " * 200)], LONDON)
    assert "…" in email.text
    assert email.text.count("word") < 50


def test_store_text_is_escaped_in_html():
    email = render_email([giveaway(title="<script>alert(1)</script>")], LONDON)
    assert "<script>" not in email.html
    assert "&lt;script&gt;" in email.html


def test_an_empty_email_is_never_rendered():
    with pytest.raises(ValueError):
        render_email([], LONDON)


def test_naive_datetimes_are_rejected():
    with pytest.raises(ValueError):
        giveaway(end=datetime(2026, 12, 28, 16))


def test_message_has_plain_text_and_html_versions():
    message = build_message(
        render_email([giveaway()], LONDON), CONFIG, "player@example.org"
    )
    assert message["From"] == "Freeload <sender@example.com>"
    assert message["To"] == "player@example.org"
    assert message["Message-ID"].endswith("@example.com>")
    types = [part.get_content_type() for part in message.iter_parts()]
    assert types == ["text/plain", "multipart/related"]


def test_the_logo_travels_inside_the_email():
    message = build_message(
        render_email([giveaway()], LONDON), CONFIG, "player@example.org"
    )
    html, logo = list(message.iter_parts())[1].iter_parts()
    assert "cid:freeload-logo" in html.get_content()
    assert logo["Content-ID"] == "<freeload-logo>"
    assert logo.get_content().startswith(b"\x89PNG")


def test_dry_run_preview_shows_the_logo_without_an_email_client():
    html = email_sender.preview_html(render_email([giveaway()], LONDON))
    assert "cid:" not in html
    assert "data:image/png;base64," in html


class FakeSMTP:
    """Records the conversation in place of a real server."""

    events: list = []
    login_error: Exception | None = None

    def __init__(self, host, port, timeout=None, context=None):
        self.events.append(("connect", host, port, context is not None))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context=None):
        assert context is not None and context.check_hostname
        self.events.append(("starttls",))

    def login(self, username, password):
        if self.login_error:
            raise self.login_error
        self.events.append(("login", username))

    def send_message(self, message):
        self.events.append(("send", message["To"]))
        return {}


def send_message(message, config):
    with Mailer(config) as mailer:
        mailer.send(message)


@pytest.fixture
def smtp(monkeypatch):
    FakeSMTP.events, FakeSMTP.login_error = [], None
    monkeypatch.setattr(email_sender.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(email_sender.smtplib, "SMTP_SSL", FakeSMTP)
    return FakeSMTP


def message_for(config):
    return build_message(
        render_email([giveaway()], LONDON), config, "player@example.org"
    )


def test_starttls_happens_before_login(smtp):
    send_message(message_for(CONFIG), CONFIG)
    assert [event[0] for event in smtp.events] == [
        "connect",
        "starttls",
        "login",
        "send",
    ]


def test_implicit_tls_uses_a_verified_context(smtp):
    config = replace(CONFIG, port=465, security="ssl")
    send_message(message_for(config), config)
    assert smtp.events[0] == ("connect", "smtp.example.com", 465, True)
    assert ("starttls",) not in smtp.events


@pytest.mark.parametrize(
    "host, hint",
    [("smtp.gmail.com", "App Password"), ("smtp-mail.outlook.com", "OAuth2")],
)
def test_rejected_login_gives_a_provider_hint_without_secrets(smtp, host, hint):
    smtp.login_error = smtplib.SMTPAuthenticationError(535, b"test-password bad")
    config = replace(CONFIG, host=host)
    with pytest.raises(EmailError, match=hint) as caught:
        send_message(message_for(config), config)
    assert "test-password" not in str(caught.value)
    assert not any(event[0] == "send" for event in smtp.events)


def test_connection_failure_is_reported(smtp):
    smtp.login_error = OSError("player@example.org unreachable")
    with pytest.raises(EmailError) as caught:
        send_message(message_for(CONFIG), CONFIG)
    assert "player@example.org" not in str(caught.value)


def test_one_connection_serves_every_message(smtp):
    with Mailer(CONFIG) as mailer:
        mailer.send(message_for(CONFIG))
        mailer.send(message_for(CONFIG))
    assert [event[0] for event in smtp.events] == [
        "connect",
        "starttls",
        "login",
        "send",
        "send",
    ]


def test_a_refused_address_does_not_drop_the_connection(smtp, monkeypatch):
    def refuse(self, message):
        raise smtplib.SMTPRecipientsRefused({"player@example.org": (550, b"no")})

    monkeypatch.setattr(smtp, "send_message", refuse)
    with Mailer(CONFIG) as mailer:
        with pytest.raises(RecipientRefused) as caught:
            mailer.send(message_for(CONFIG))
        assert mailer._server is not None
    assert "player@example.org" not in str(caught.value)


def test_alerts_carry_a_working_unsubscribe_link():
    link = "https://get.example.workers.dev/unsubscribe?token=" + "a" * 64
    email = render_email(
        [giveaway()], LONDON, unsubscribe_url=link, privacy_url="https://x.example/privacy"
    )
    assert link in email.text and link in email.html
    message = build_message(email, CONFIG, "player@example.org", link)
    wire = message.as_bytes()
    assert f"List-Unsubscribe: <{link}>".encode() in wire
    assert b"List-Unsubscribe-Post: List-Unsubscribe=One-Click" in wire


def test_the_welcome_email_says_so():
    email = render_email([giveaway()], LONDON, welcome=True)
    assert email.subject.startswith("Welcome to Freeload")
    assert "Welcome aboard." in email.html and "Welcome aboard." in email.text


def test_coming_soon_games_follow_the_free_ones_without_a_link():
    later = giveaway(
        title="Next Game",
        start=datetime(2026, 12, 28, 16, tzinfo=timezone.utc),
        end=datetime(2026, 12, 29, 16, tzinfo=timezone.utc),
        claim_url="https://store.epicgames.com/en-GB/p/next-game",
        original_price="£7.99",
    )
    email = render_email([giveaway()], LONDON, upcoming=[later])
    assert email.subject == "Freeload: Monument Valley 3 is free on Epic Games"
    for body in (email.html, email.text):
        assert body.index("Monument Valley 3") < body.index("Coming soon")
        assert body.index("Coming soon") < body.index("Next Game")
        assert "Free from Monday 28 December 2026 at 16:00 GMT" in body
        assert "£7.99" in body
        assert "/p/next-game" not in body
    assert email.html.count("Claim free game") == 1


def test_there_is_no_coming_soon_section_without_upcoming_games():
    email = render_email([giveaway()], LONDON)
    assert "Coming soon" not in email.html + email.text
