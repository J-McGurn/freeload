"""Games that are always free on the Epic Games Store, for the website.

Nothing here is emailed. It asks the search and ratings services behind Epic's
own store website. They are unofficial and can change at any time, so every
field is treated as optional and untrusted.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime

import requests

from freeload.filters import parse_timestamp
from freeload.stores import StorefrontError
from freeload.stores.epic import (
    STORE_URL,
    TIMEOUT_SECONDS,
    _build_session,
    _clean_slug,
    _dict,
    _dicts,
    _home_page_slugs,
    _number,
    _text,
    artwork,
    is_full_game,
)

log = logging.getLogger(__name__)

GRAPHQL_URL = "https://store.epicgames.com/graphql"
# The most the search returns at once, and a stop in case its count is wrong.
PAGE_SIZE = 40
MAX_PAGES = 100
RATINGS_BATCH = 25

SEARCH_QUERY = """
query($country: String!, $locale: String, $start: Int) {
  Catalog {
    searchStore(country: $country, locale: $locale, category: "games/edition/base",
                freeGame: true, count: %d, start: $start, sortBy: "title", sortDir: "ASC") {
      paging { total }
      elements {
        title namespace offerType releaseDate effectiveDate productSlug
        categories { path }
        tags { name groupName }
        keyImages { type url }
        offerMappings { pageSlug pageType }
        catalogNs { mappings(pageType: "productHome") { pageSlug pageType } }
        price(country: $country) { totalPrice { discountPrice } }
      }
    }
  }
}
""" % PAGE_SIZE

# Modding tools that Epic files as games.
TOOL_TITLE = re.compile(r"\bmod (editor|kit)\b", re.IGNORECASE)
# Sandbox ids are put into a query, so only plain ones are.
PLAIN_ID = re.compile(r"[A-Za-z0-9_-]+")
PLAYER_MODES = {
    "Single player": {"Single Player"},
    "Multiplayer": {"Multiplayer", "Online Multiplayer", "Local Multiplayer", "MMO"},
    "Co-op": {"Co-op"},
}


def _ask(session: requests.Session, query: str, variables: dict | None = None) -> dict:
    """Return the "data" part of a reply."""
    try:
        response = session.post(
            GRAPHQL_URL,
            json={"query": query, "variables": variables or {}},
            headers={"User-Agent": "Freeload"},
            timeout=TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError) as error:
        raise StorefrontError(
            f"Could not read Epic's store search ({type(error).__name__})."
        ) from error
    return _dict(_dict(data).get("data"))


def _search(session: requests.Session, locale: str, country: str) -> list[dict]:
    elements: list[dict] = []
    for _ in range(MAX_PAGES):
        data = _ask(
            session,
            SEARCH_QUERY,
            {"country": country, "locale": locale, "start": len(elements)},
        )
        found = _dict(_dict(data.get("Catalog")).get("searchStore"))
        page = _dicts(found.get("elements"))
        total = _number(_dict(found.get("paging")).get("total"))
        if total is None:
            raise StorefrontError("Epic's store search has changed its format.")
        elements.extend(page)
        # Part of a list would look complete on the website, so it is all or nothing.
        if len(elements) >= total:
            return elements
        if not page:
            break
    raise StorefrontError("Epic's store search stopped before the end of the list.")


def _rating_answers(session: requests.Session, ids: list[str]) -> dict[str, int]:
    """How many player poll answers each game has: the measure of popularity."""
    answers: dict[str, int] = {}
    for start in range(0, len(ids), RATINGS_BATCH):
        batch = ids[start : start + RATINGS_BATCH]
        parts = " ".join(
            f'g{n}: getProductResult(sandboxId: "{sandbox}", locale: "en-US") '
            "{ pollResult { total } }"
            for n, sandbox in enumerate(batch)
        )
        found = _dict(_ask(session, "{ RatingsPolls { %s } }" % parts).get("RatingsPolls"))
        if not found:
            raise StorefrontError("Epic's ratings could not be read.")
        for n, sandbox in enumerate(batch):
            polls = _dicts(_dict(found.get(f"g{n}")).get("pollResult"))
            answers[sandbox] = int(sum(_number(p.get("total")) or 0 for p in polls))
    return answers


def _page_url(element: dict, locale: str) -> str | None:
    slugs = _home_page_slugs(element.get("offerMappings"))
    if not slugs:
        shared = _home_page_slugs(_dict(element.get("catalogNs")).get("mappings"))
        slugs = shared if len(shared) == 1 else []
    slug = slugs[0] if slugs else _clean_slug(element.get("productSlug"))
    return f"{STORE_URL}/{locale}/p/{slug}" if slug else None


def _is_out(element: dict, now: datetime) -> bool:
    """Epic dates unreleased games in 2099, in either of two fields."""
    dates = [parse_timestamp(element.get(k)) for k in ("releaseDate", "effectiveDate")]
    return all(date is not None and date <= now for date in dates)


def _game(element: dict, now: datetime, locale: str) -> dict | None:
    title = _text(element.get("title"))
    price = _number(_dict(_dict(element.get("price")).get("totalPrice")).get("discountPrice"))
    url = _page_url(element, locale)
    if not title or not url or (price or 0) > 0:
        return None
    if not _is_out(element, now) or not is_full_game(element) or TOOL_TITLE.search(title):
        return None

    tags = _dicts(element.get("tags"))
    features = {_text(t.get("name")) for t in tags if t.get("groupName") == "feature"}
    genres = {_text(t.get("name")) for t in tags if t.get("groupName") == "genre"} - {""}
    return {
        "title": title[:300],
        "url": url,
        "image": artwork(element)[0],
        "genres": sorted(genres),
        "modes": [mode for mode, names in PLAYER_MODES.items() if features & names],
    }


def fetch_free_games(
    now: datetime,
    locale: str = "en-GB",
    country: str = "GB",
    session: requests.Session | None = None,
) -> list[dict]:
    """Every released free game, the most rated first."""
    if session is None:
        session = _build_session()
        # These requests only read, so a POST is as safe to repeat as a GET.
        retry = session.get_adapter(GRAPHQL_URL).max_retries
        retry.allowed_methods = frozenset({"GET", "POST"})

    games: dict[str, tuple[str, dict]] = {}
    for element in _search(session, locale, country):
        game = _game(element, now, locale)
        if game:
            games.setdefault(game["url"], (_text(element.get("namespace")), game))
    if not games:
        raise StorefrontError("Epic's store search listed no free games.")

    ids = sorted({sandbox for sandbox, _ in games.values() if PLAIN_ID.fullmatch(sandbox)})
    answers = _rating_answers(session, ids)
    ordered = sorted(
        games.values(),
        key=lambda item: (-answers.get(item[0], 0), item[1]["title"].casefold()),
    )
    return [game for _, game in ordered]
