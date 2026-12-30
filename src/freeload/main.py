"""Freeload command line entry point.

Exit codes: 0 success (including "nothing free right now"), 1 a store check, the
signup site or any email failed, 2 the configuration is missing or invalid.
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from freeload.config import (
    AppConfig,
    ConfigError,
    load_app_config,
    load_site_config,
    load_smtp_config,
)
from freeload.delivery import deliver, prepare_welcome, publish_upcoming
from freeload.email_sender import (
    EmailError,
    Mailer,
    format_datetime,
    preview_html,
    render_email,
)
from freeload.filters import unique_and_sorted
from freeload.models import Giveaway
from freeload.site import Site, SiteError
from freeload.stores import Storefront, StorefrontError
from freeload.stores.epic import EpicGamesStore
from freeload.stores.epic_free import fetch_free_games

log = logging.getLogger("freeload")


def build_stores(config: AppConfig) -> list[Storefront]:
    """The storefronts to check. Register new integrations here."""
    return [EpicGamesStore(locale=config.epic_locale, country=config.epic_country)]


def update_free_games(site: Site, config: AppConfig, now: datetime) -> bool:
    """Refresh the website's free-to-play list. The alerts do not depend on it."""
    try:
        games = fetch_free_games(now, config.epic_locale, config.epic_country)
        site.save_free_games(games)
    except (StorefrontError, SiteError) as error:
        # The website keeps showing the last list it was given.
        log.error("The free-to-play list was not updated: %s", error)
        return False
    log.info("Free-to-play list updated: %d games.", len(games))
    return True


def find_upcoming(stores: list[Storefront], now: datetime) -> list[Giveaway] | None:
    """The coming-soon games, or None if unknown. The alerts go out either way."""
    try:
        return [game for store in stores for game in store.fetch_upcoming(now)]
    except StorefrontError as error:
        log.error("The coming-soon games could not be read: %s", error)
        return None


def update_upcoming(site: Site, games: list[Giveaway], config: AppConfig) -> bool:
    """Refresh the website's coming-soon games. The alerts do not depend on it."""
    try:
        publish_upcoming(site, games, config.timezone)
    except SiteError as error:
        # The website drops each game it has once that game's start has passed.
        log.error("The coming-soon games were not updated: %s", error)
        return False
    log.info("Coming soon updated: %d game(s).", len(games))
    return True


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="freeload", description="Freeload - grab it, keep it."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="write the email to files instead of sending it (no SMTP needed)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("preview"),
        help="where --dry-run writes email.html and email.txt (default: preview)",
    )
    return parser.parse_args(argv)


def run(args: argparse.Namespace) -> int:
    config = load_app_config()
    # Checked before anything else, so a broken setup fails on every run and not
    # only in a week that happens to have a free game.
    smtp = None if args.dry_run else load_smtp_config()
    site = None if args.dry_run else Site(load_site_config())

    now = datetime.now(timezone.utc)
    giveaways = []
    stores = build_stores(config)
    for store in stores:
        log.info("Checking %s...", store.name)
        giveaways.extend(store.fetch_giveaways(now))
    giveaways = unique_and_sorted(giveaways)

    if giveaways:
        log.info("Found %d free game(s):", len(giveaways))
        for game in giveaways:
            log.info(
                "  - %s [%s] free until %s - %s",
                game.title,
                game.store,
                format_datetime(game.end, config.timezone),
                game.claim_url or "no direct link yet",
            )
    else:
        log.info("No verified free games right now.")
    upcoming = find_upcoming(stores, now)

    if site is None:
        if not giveaways:
            return 0
        rendered = render_email(
            giveaways,
            config.timezone,
            unsubscribe_url="https://example.invalid/unsubscribe",
            privacy_url="https://example.invalid/privacy",
            upcoming=upcoming or [],
        )
        args.output_dir.mkdir(parents=True, exist_ok=True)
        (args.output_dir / "email.html").write_text(
            preview_html(rendered), encoding="utf-8"
        )
        (args.output_dir / "email.txt").write_text(rendered.text, encoding="utf-8")
        log.info("Dry run: no email sent.")
        log.info("Subject: %s", rendered.subject)
        log.info("Preview written to %s", (args.output_dir / "email.html").resolve())
        return 0

    prepare_welcome(site, giveaways, config.timezone, upcoming or [])
    with Mailer(smtp) as mailer:
        failed = deliver(site, mailer, giveaways, config.timezone, upcoming or [])
    # After the emails, so that nothing here can delay or stop them.
    # If they couldn't be read, the website keeps the ones it already has.
    announced = upcoming is not None and update_upcoming(site, upcoming, config)
    listed = update_free_games(site, config, now)
    return 1 if failed or not announced or not listed else 0


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    # A redirected Windows console may not be able to print every character.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    # Real environment variables take priority over the .env file.
    # utf-8-sig also accepts the byte order mark some Windows editors add.
    load_dotenv(Path.cwd() / ".env", encoding="utf-8-sig")

    try:
        return run(args)
    except ConfigError as error:
        log.error("Freeload configuration error: %s", error)
        return 2
    except StorefrontError as error:
        log.error("Freeload error: %s No email was sent.", error)
        return 1
    except SiteError as error:
        log.error("Freeload signup site error: %s", error)
        return 1
    except EmailError as error:
        log.error("Freeload email error: %s", error)
        return 1
