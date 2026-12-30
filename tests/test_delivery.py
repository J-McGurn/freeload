"""Sending to the list, with the site and the mail server replaced."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from freeload import site as site_module
from freeload.config import SiteConfig, SMTPConfig
from freeload.delivery import (
    deliver,
    offer_key,
    prepare_welcome,
    publish_upcoming,
)
from freeload.email_sender import EmailError, LoginError, RecipientRefused
from freeload.models import Giveaway
from freeload.site import Recipient, Site, SiteError

LONDON = ZoneInfo("Europe/London")
SITE_CONFIG = SiteConfig(url="https://get.example.workers.dev", api_key="test-key")


def game(number=1):
    start = datetime(2026, 12, 31, 16, tzinfo=timezone.utc)
    return Giveaway(
        store="Epic Games",
        offer_id=str(number),
        title=f"Game {number}",
        start=start,
        end=start + timedelta(days=7),
        store_url="https://store.example/free",
    )


class FakeSite(Site):
    def __init__(self, recipients):
        super().__init__(SITE_CONFIG)
        self.recipients, self.records, self.latest = recipients, [], None

    def pending(self, offers):
        return 290, self.recipients

    def record(self, token, offers):
        self.records.append((token, offers))

    def save_latest(self, offers, subject, html, text):
        self.latest = (offers, subject, html, text)

    def save_upcoming(self, games):
        self.upcoming = games


class FakeMailer:
    config = SMTPConfig(
        host="smtp.example.com",
        port=587,
        username="sender@example.com",
        password="x",
        sender="sender@example.com",
        security="starttls",
    )

    def __init__(self, errors=()):
        self.errors, self.sent = list(errors), []

    def send(self, message):
        error = self.errors.pop(0) if self.errors else None
        if error:
            raise error
        self.sent.append(message)


def person(number, *games):
    keys = tuple(offer_key(g) for g in games)
    return Recipient(f"p{number}@example.org", f"token{number}", keys)


def test_each_person_gets_only_what_they_are_missing_with_their_own_link():
    one, two = game(1), game(2)
    site = FakeSite([person(1, one, two), person(2, two)])
    mailer = FakeMailer()
    assert deliver(site, mailer, [one, two], LONDON) == 0
    first, second = mailer.sent
    assert (first["To"], second["To"]) == ("p1@example.org", "p2@example.org")
    text = second.get_body(("plain",)).get_content()
    assert "Game 2" in text and "Game 1" not in text
    assert "token=token2" in text and "__UNSUBSCRIBE_URL__" not in text
    assert "token=token1" in first["List-Unsubscribe"]
    assert site.records == [
        ("token1", [offer_key(one), offer_key(two)]),
        ("token2", [offer_key(two)]),
    ]


def test_a_refused_address_is_counted_and_the_rest_still_get_theirs(caplog):
    site = FakeSite([person(1, game()), person(2, game())])
    mailer = FakeMailer([RecipientRefused("The mail server refused an address.")])
    with caplog.at_level("INFO"):
        assert deliver(site, mailer, [game()], LONDON) == 1
    assert [token for token, _ in site.records] == ["token2"]
    assert "Sent 1, failed 1, 290 places left." in caplog.text
    assert "example.org" not in caplog.text


def test_repeated_failures_stop_the_run():
    site = FakeSite([person(n, game()) for n in range(10)])
    mailer = FakeMailer([EmailError("down")] * 10)
    assert deliver(site, mailer, [game()], LONDON) == 3
    assert len(mailer.errors) == 7 and site.records == []


def test_a_rejected_login_stops_at_once():
    site = FakeSite([person(1, game()), person(2, game())])
    with pytest.raises(LoginError):
        deliver(site, FakeMailer([LoginError("no")]), [game()], LONDON)
    assert site.records == []


def test_the_welcome_email_is_prepared_with_a_placeholder_link():
    site = FakeSite([])
    prepare_welcome(site, [game()], LONDON)
    offers, subject, html, text = site.latest
    (offer,) = offers
    assert offer["key"] == offer_key(game())
    assert offer["ends"] == game().end.isoformat()
    # For the homepage, in the site's time zone.
    assert offer["title"] == "Game 1"
    assert offer["ends_text"] == "Thursday 7 January 2027 at 16:00 GMT"
    assert offer["store_url"] == "https://store.example/free"
    assert subject.startswith("Welcome")
    assert "__UNSUBSCRIBE_URL__" in html and "__UNSUBSCRIBE_URL__" in text


def test_coming_soon_games_are_in_alerts_and_welcomes_but_not_recorded():
    now_free, later = game(1), game(2)
    site = FakeSite([person(1, now_free)])
    mailer = FakeMailer()
    assert deliver(site, mailer, [now_free], LONDON, [later]) == 0
    (message,) = mailer.sent
    assert "Game 2" in message.get_body(("plain",)).get_content()
    assert site.records == [("token1", [offer_key(now_free)])]

    prepare_welcome(site, [now_free], LONDON, [later])
    offers, _, _, text = site.latest
    assert [offer["key"] for offer in offers] == [offer_key(now_free)]
    assert "Game 2" in text


def test_no_free_games_clears_the_welcome_email():
    site = FakeSite([])
    prepare_welcome(site, [], LONDON)
    assert site.latest[0] == []


def test_coming_soon_games_are_sent_with_their_start_time():
    site = FakeSite([])
    publish_upcoming(site, [game()], LONDON)
    (offer,) = site.upcoming
    assert offer["title"] == "Game 1"
    assert offer["starts"] == game().start.isoformat()
    assert offer["starts_text"] == "Thursday 31 December 2026 at 16:00 GMT"


def test_site_errors_never_include_the_key(monkeypatch):
    class Refused:
        status_code = 401

    monkeypatch.setattr(site_module.requests, "post", lambda *a, **k: Refused())
    with pytest.raises(SiteError) as caught:
        Site(SITE_CONFIG).pending([])
    assert "test-key" not in str(caught.value)
