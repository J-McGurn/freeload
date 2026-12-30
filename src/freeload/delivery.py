"""Send each subscriber the giveaways they have not had yet."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import replace
from zoneinfo import ZoneInfo

from freeload.email_sender import (
    EmailError,
    LoginError,
    Mailer,
    RecipientRefused,
    build_message,
    format_datetime,
    render_email,
)
from freeload.models import Giveaway
from freeload.site import Site

log = logging.getLogger("freeload")

# Stands in for each person's own link until their copy is made.
PLACEHOLDER = "__UNSUBSCRIBE_URL__"
# Stop when the provider keeps failing, rather than hammering it.
MAX_FAILURES_IN_A_ROW = 3


def offer_key(game: Giveaway) -> str:
    """One promotion: the same game given away again later is new."""
    return f"{game.store}:{game.offer_id}:{game.start.isoformat()}"


def _offer(game: Giveaway, zone: ZoneInfo) -> dict:
    """What the site needs to know about a promotion, including to show it."""
    return {
        "key": offer_key(game),
        "ends": game.end.isoformat(),
        "ends_text": format_datetime(game.end, zone),
        "store": game.store,
        "title": game.title,
        "claim_url": game.claim_url,
        "store_url": game.store_url,
        "image_url": game.image_url,
        "portrait": game.image_is_portrait,
        "original_price": game.original_price,
    }


def prepare_welcome(
    site: Site,
    giveaways: list[Giveaway],
    zone: ZoneInfo,
    upcoming: Sequence[Giveaway] = (),
) -> None:
    """Give the site the homepage's games, and the email for new signups."""
    offers = [_offer(g, zone) for g in giveaways]
    if not giveaways:
        site.save_latest(offers, "-", "-", "-")
        return
    email = render_email(
        giveaways,
        zone,
        welcome=True,
        unsubscribe_url=PLACEHOLDER,
        privacy_url=site.privacy_url,
        upcoming=upcoming,
    )
    site.save_latest(offers, email.subject, email.html, email.text)


def publish_upcoming(site: Site, games: list[Giveaway], zone: ZoneInfo) -> None:
    """Give the site the games to show as coming soon."""
    site.save_upcoming(
        [
            {
                "starts": game.start.isoformat(),
                "starts_text": format_datetime(game.start, zone),
                "store": game.store,
                "title": game.title,
                "claim_url": game.claim_url,
                "store_url": game.store_url,
                "image_url": game.image_url,
                "portrait": game.image_is_portrait,
                "original_price": game.original_price,
            }
            for game in games
        ]
    )


def deliver(
    site: Site,
    mailer: Mailer,
    giveaways: list[Giveaway],
    zone: ZoneInfo,
    upcoming: Sequence[Giveaway] = (),
) -> int:
    """Email everyone who is due something. Returns how many sends failed."""
    by_key = {offer_key(game): game for game in giveaways}
    places_left, recipients = site.pending(list(by_key))

    rendered = {}
    sent = failed = in_a_row = 0
    for person in recipients:
        keys = tuple(key for key in person.offers if key in by_key)
        if not keys:
            continue
        if keys not in rendered:
            rendered[keys] = render_email(
                [by_key[key] for key in keys],
                zone,
                unsubscribe_url=PLACEHOLDER,
                privacy_url=site.privacy_url,
                upcoming=upcoming,
            )
        link = site.unsubscribe_url(person.token)
        email = rendered[keys]
        personal = replace(
            email,
            html=email.html.replace(PLACEHOLDER, link),
            text=email.text.replace(PLACEHOLDER, link),
        )
        try:
            mailer.send(build_message(personal, mailer.config, person.email, link))
        except RecipientRefused as error:
            failed += 1
            log.warning("%s", error)
            continue
        except LoginError:
            raise
        except EmailError as error:
            failed += 1
            in_a_row += 1
            log.warning("%s", error)
            if in_a_row >= MAX_FAILURES_IN_A_ROW:
                log.error("Stopping after %d failures in a row.", in_a_row)
                break
            continue
        in_a_row = 0
        sent += 1
        # Straight away, so a run that stops halfway can safely be repeated.
        site.record(person.token, list(keys))

    log.info("Sent %d, failed %d, %d places left.", sent, failed, places_left)
    return failed
