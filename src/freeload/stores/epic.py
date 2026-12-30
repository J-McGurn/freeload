"""Epic Games Store integration.

This uses an undocumented, unofficial endpoint. Its structure can change at any
time, so every field is treated as optional and untrusted, and anything that
cannot be verified is left out.
"""

from __future__ import annotations

import logging
import re
from dataclasses import replace
from datetime import datetime

import requests
from requests.adapters import HTTPAdapter
from requests.utils import requote_uri
from urllib3.util.retry import Retry

from freeload.filters import is_current, is_limited_time, parse_timestamp
from freeload.models import Giveaway
from freeload.stores import StorefrontError

log = logging.getLogger(__name__)

API_URL = (
    "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions"
)
STORE_URL = "https://store.epicgames.com"
# The search behind Epic's own store website, also unofficial.
GRAPHQL_URL = "https://store.epicgames.com/graphql"
TIMEOUT_SECONDS = 30

# A giveaway is often a separate copy of the game with no price of its own, so
# the price has to come from the game's ordinary listing.
PRICE_QUERY = """
query($title: String!, $country: String!, $locale: String) {
  Catalog {
    searchStore(keywords: $title, country: $country, locale: $locale, count: 40) {
      elements {
        offerType productSlug
        offerMappings { pageSlug pageType }
        price(country: $country) {
          totalPrice { originalPrice currencyCode currencyInfo { decimals } }
        }
      }
    }
  }
}
"""

# offerType values that are never a full game.
NON_GAME_OFFER_TYPES = frozenset(
    {
        "ADD_ON",
        "CONSUMABLE",
        "DEMO",
        "DIGITAL_EXTRA",
        "DLC",
        "IN_GAME_CURRENCY",
        "SEASON_PASS",
        "SUBSCRIPTION",
        "UNLOCKABLE",
        "VIRTUAL_CURRENCY",
    }
)
# A category under any of these roots rules an offer out.
NON_GAME_CATEGORY_ROOTS = frozenset(
    {"addons", "digitalextras", "mods", "software", "softwares"}
)
# Categories that positively identify a game. Without one of these (or an
# offerType of BASE_GAME) an offer is too uncertain to present.
GAME_CATEGORIES = frozenset(
    {"games", "games/edition", "games/edition/base", "bundles/games"}
)

# Wide artwork first. "VaultClosed" is the mystery-game cover, never used.
LANDSCAPE_IMAGE_TYPES = ("OfferImageWide", "DieselStoreFrontWide", "featuredMedia")
PORTRAIT_IMAGE_TYPES = ("OfferImageTall", "DieselStoreFrontTall", "Thumbnail")

# Rejects placeholders such as "[]", which the feed uses as a product slug.
SLUG_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
MYSTERY_TITLE_PATTERN = re.compile(r"\s*mystery\s+game\b", re.IGNORECASE)
CURRENCY_SYMBOLS = {"GBP": "£", "USD": "$", "EUR": "€"}


def _dict(value: object) -> dict:
    return value if isinstance(value, dict) else {}


def _dicts(value: object) -> list[dict]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _text(value: object) -> str:
    """Return a string with whitespace collapsed, or "" for non-strings."""
    return " ".join(value.split()) if isinstance(value, str) else ""


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value


def _categories(element: dict) -> set[str]:
    return {
        _text(category.get("path")).lower()
        for category in _dicts(element.get("categories"))
    } - {""}


def extract_elements(data: object) -> list[dict]:
    """Pull the offer list out of a feed response, checking its shape."""
    node: object = data
    for key in ("data", "Catalog", "searchStore", "elements"):
        node = _dict(node).get(key)

    elements = _dicts(node)
    if not elements:
        raise StorefrontError(
            "The Epic Games Store feed did not contain any offers. The endpoint "
            "may be unavailable or its format may have changed."
        )
    if not any("promotions" in element for element in elements):
        raise StorefrontError(
            "The Epic Games Store feed no longer contains promotion data. Its "
            "format has probably changed and Freeload needs updating."
        )
    return elements


def _free_windows(element: dict, key: str) -> list[tuple[datetime, datetime]]:
    """(start, end) of each limited-time, 100%-off promotion listed under ``key``."""
    promotions = _dict(element.get("promotions"))
    windows = []
    for group in _dicts(promotions.get(key)):
        for promotion in _dicts(group.get("promotionalOffers")):
            setting = _dict(promotion.get("discountSetting"))
            # Despite its name, a discountPercentage of 0 means "100% off":
            # it is the share of the price that is still paid.
            if setting.get("discountType") != "PERCENTAGE":
                continue
            if _number(setting.get("discountPercentage")) != 0:
                continue
            start = parse_timestamp(promotion.get("startDate"))
            end = parse_timestamp(promotion.get("endDate"))
            if start is None or end is None:
                continue
            if is_limited_time(start, end):
                windows.append((start, end))
    return windows


def find_free_promotion(
    element: dict, now: datetime
) -> tuple[datetime, datetime] | None:
    """Return (start, end) of a promotion making this offer 100% off right now.

    Only ``promotionalOffers`` is read: ``upcomingPromotionalOffers``,
    ``status``, ``viewableDate`` and ``effectiveDate`` say nothing about whether
    an offer can be claimed now.
    """
    matches = [
        window
        for window in _free_windows(element, "promotionalOffers")
        if is_current(*window, now)
    ]
    return max(matches, key=lambda window: window[1], default=None)


def find_upcoming_promotion(
    element: dict, now: datetime
) -> tuple[datetime, datetime] | None:
    """Return (start, end) of the next 100%-off promotion still to begin."""
    matches = [
        window
        for window in _free_windows(element, "upcomingPromotionalOffers")
        if window[0] > now
    ]
    return min(matches, default=None)


def is_full_game(element: dict) -> bool:
    """Conservatively decide whether an offer is a full game.

    ``offerType: OTHERS`` is common for real giveaways, so the catalogue
    categories matter as much as the type.
    """
    offer_type = _text(element.get("offerType")).upper()
    categories = _categories(element)
    if offer_type in NON_GAME_OFFER_TYPES:
        return False
    if any(path.split("/")[0] in NON_GAME_CATEGORY_ROOTS for path in categories):
        return False
    if "games/demo" in categories:
        return False
    return offer_type == "BASE_GAME" or bool(categories & GAME_CATEGORIES)


def _clean_slug(value: object) -> str | None:
    slug = _text(value).strip("/").removesuffix("/home")
    if slug.lower() in {"", "null", "none", "undefined"}:
        return None
    return slug if SLUG_PATTERN.fullmatch(slug) else None


def _home_page_slugs(mappings: object) -> list[str]:
    slugs = [
        _clean_slug(mapping.get("pageSlug"))
        for mapping in _dicts(mappings)
        if mapping.get("pageType") == "productHome"
    ]
    return list(dict.fromkeys(slug for slug in slugs if slug))


def claim_url(element: dict, locale: str) -> str | None:
    """Build a store page link from data in the feed, or return None.

    Order: productSlug, then this offer's own mappings, then the catalogue
    namespace's mappings (only if unambiguous, because several offers can share
    a namespace). ``urlSlug`` is deliberately ignored: for giveaways it is often
    an internal name that does not lead to a store page.
    """
    slug = _clean_slug(element.get("productSlug"))
    if slug is None:
        offer_slugs = _home_page_slugs(element.get("offerMappings"))
        slug = offer_slugs[0] if offer_slugs else None
    if slug is None:
        catalog = _dict(element.get("catalogNs"))
        namespace_slugs = _home_page_slugs(catalog.get("mappings"))
        slug = namespace_slugs[0] if len(namespace_slugs) == 1 else None
    if slug is None:
        return None

    is_bundle = (
        _text(element.get("offerType")).upper() == "BUNDLE"
        or "bundles/games" in _categories(element)
    )
    section = "bundles" if is_bundle else "p"
    return f"{STORE_URL}/{locale}/{section}/{slug}"


def artwork(element: dict) -> tuple[str | None, bool]:
    """Return (image URL, is_portrait), preferring landscape artwork."""
    images = {}
    for image in _dicts(element.get("keyImages")):
        url = _text(image.get("url"))
        if url.lower().startswith("https://"):
            images.setdefault(_text(image.get("type")), image["url"].strip())

    for types, portrait in (
        (LANDSCAPE_IMAGE_TYPES, False),
        (PORTRAIT_IMAGE_TYPES, True),
    ):
        for image_type in types:
            if image_type in images:
                return requote_uri(images[image_type]), portrait
    return None, False


def original_price(element: dict) -> str | None:
    """Return the formatted original price only if the feed gives a real one.

    The feed frequently reports 0 for games that normally cost money, so zero
    means "unknown" and is never shown.
    """
    total = _dict(_dict(element.get("price")).get("totalPrice"))
    amount = _number(total.get("originalPrice"))
    currency = _text(total.get("currencyCode")).upper()
    if amount is None or amount <= 0 or not currency:
        return None
    decimals = _dict(total.get("currencyInfo")).get("decimals")
    if not isinstance(decimals, int) or not 0 <= decimals <= 4:
        decimals = 2
    value = f"{amount / 10 ** decimals:,.{decimals}f}"
    symbol = CURRENCY_SYMBOLS.get(currency)
    return f"{symbol}{value}" if symbol else f"{currency} {value}"


def price_from_search(data: object, slug: str) -> str | None:
    """The usual price of the full game whose store page is ``slug``.

    The search also finds editions, add-ons and similarly named games, so only
    a full game on that very page counts, and only if there is no disagreement.
    """
    node: object = data
    for key in ("data", "Catalog", "searchStore", "elements"):
        node = _dict(node).get(key)

    prices = set()
    for element in _dicts(node):
        slugs = {
            _clean_slug(element.get("productSlug")),
            *_home_page_slugs(element.get("offerMappings")),
        }
        if _text(element.get("offerType")).upper() == "BASE_GAME" and slug in slugs:
            prices.add(original_price(element))
    prices.discard(None)
    return prices.pop() if len(prices) == 1 else None


def _description(element: dict, title: str) -> str | None:
    description = _text(element.get("description"))
    if description.casefold() == title.casefold():
        return None
    return description or None


def _giveaway(
    element: dict,
    title: str,
    window: tuple[datetime, datetime],
    url: str | None,
    locale: str,
) -> Giveaway:
    image_url, image_is_portrait = artwork(element)
    return Giveaway(
        store=EpicGamesStore.name,
        offer_id=_text(element.get("id")) or title,
        title=title,
        start=window[0],
        end=window[1],
        store_url=f"{STORE_URL}/{locale}/free-games",
        claim_url=url,
        description=_description(element, title),
        image_url=image_url,
        image_is_portrait=image_is_portrait,
        original_price=original_price(element),
    )


def parse_offers(data: object, now: datetime, locale: str) -> list[Giveaway]:
    """Turn a feed response into the giveaways that are verified at ``now``."""
    giveaways = []
    for element in extract_elements(data):
        window = find_free_promotion(element, now)
        if window is None:
            continue

        title = _text(element.get("title"))
        if not title:
            log.warning("Skipped a free offer that has no title.")
            continue

        # The offer is free now; make sure the price does not contradict that.
        total = _dict(_dict(element.get("price")).get("totalPrice"))
        price_now = _number(total.get("discountPrice"))
        if price_now is not None and price_now > 0:
            log.warning("Skipped %r: its current price is not zero.", title)
            continue

        if not is_full_game(element):
            log.info("Skipped %r: not confirmed to be a full game.", title)
            continue

        url = claim_url(element, locale)
        if url is None and MYSTERY_TITLE_PATTERN.match(title):
            log.warning("Skipped %r: the game has not been revealed yet.", title)
            continue

        giveaways.append(_giveaway(element, title, window, url, locale))
    return giveaways


def parse_upcoming(data: object, now: datetime, locale: str) -> list[Giveaway]:
    """The games announced as free later, soonest first. For the website only."""
    upcoming = []
    for element in extract_elements(data):
        window = find_upcoming_promotion(element, now)
        title = _text(element.get("title"))
        if window is None or not title or not is_full_game(element):
            continue

        url = claim_url(element, locale)
        # An unrevealed game is still worth announcing, under a plain name.
        if url is None and MYSTERY_TITLE_PATTERN.match(title):
            title = "Mystery game"
        upcoming.append(_giveaway(element, title, window, url, locale))
    return sorted(upcoming, key=lambda game: (game.start, game.title.casefold()))


def _build_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=2,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


class EpicGamesStore:
    name = "Epic Games"

    def __init__(
        self,
        locale: str = "en-GB",
        country: str = "GB",
        session: requests.Session | None = None,
    ) -> None:
        self.locale = locale
        self.country = country
        self.session = session or _build_session()

    def fetch_data(self) -> object:
        try:
            response = self.session.get(
                API_URL,
                params={"locale": self.locale, "country": self.country},
                timeout=TIMEOUT_SECONDS,
            )
            response.raise_for_status()
        except requests.RequestException as error:
            raise StorefrontError(
                f"Could not reach the Epic Games Store: {error}"
            ) from error
        try:
            return response.json()
        except ValueError as error:
            raise StorefrontError(
                "The Epic Games Store returned a response that was not JSON."
            ) from error

    def _with_price(self, game: Giveaway) -> Giveaway:
        """Look up a price the feed left out. It is an extra, so never fails."""
        # Without a page to match, as with a mystery game, there is no telling.
        if game.original_price or not game.claim_url:
            return game
        try:
            response = self.session.post(
                GRAPHQL_URL,
                json={
                    "query": PRICE_QUERY,
                    "variables": {
                        "title": game.title,
                        "country": self.country,
                        "locale": self.locale,
                    },
                },
                headers={"User-Agent": "Freeload"},
                timeout=TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as error:
            log.warning(
                "Could not look up the usual price of %r (%s).",
                game.title,
                type(error).__name__,
            )
            return game
        slug = game.claim_url.rsplit("/", 1)[-1]
        return replace(game, original_price=price_from_search(data, slug))

    def fetch_giveaways(self, now: datetime) -> list[Giveaway]:
        games = parse_offers(self.fetch_data(), now, self.locale)
        return [self._with_price(game) for game in games]

    def fetch_upcoming(self, now: datetime) -> list[Giveaway]:
        games = parse_upcoming(self.fetch_data(), now, self.locale)
        return [self._with_price(game) for game in games]
