"""Reading the Epic feed: links, artwork, prices and failures."""

from datetime import datetime, timezone

import pytest
import requests

from conftest import NOW, element, feed, promotion, promotions
from freeload.stores import StorefrontError
from freeload.stores.epic import (
    API_URL,
    GRAPHQL_URL,
    EpicGamesStore,
    parse_offers,
    parse_upcoming,
)


def parse_one(**changes):
    games = parse_offers(feed(element(**changes)), NOW, "en-GB")
    assert len(games) == 1
    return games[0]


def mystery():
    """The unrevealed offer exactly as the live feed described it."""
    return element(
        id="mystery13",
        title="Mystery Game 13 - Holiday Sale 2026",
        productSlug="[]",
        urlSlug="holidaysale-mysterygame13-2026",
        keyImages=[{"type": "VaultClosed", "url": "https://cdn.example/v.jpg"}],
        promotions=promotions(
            upcoming=[
                promotion(
                    start="2026-12-28T16:00:00.000Z",
                    end="2026-12-29T16:00:00.000Z",
                )
            ]
        ),
    )


def test_reference_data_yields_only_the_live_giveaway():
    games = parse_offers(feed(element(), mystery()), NOW, "en-GB")
    assert [game.title for game in games] == ["Monument Valley 3"]
    game = games[0]
    assert game.store == "Epic Games"
    assert game.claim_url == (
        "https://store.epicgames.com/en-GB/p/monument-valley-3-e8f642"
    )
    assert game.end == datetime(2026, 12, 28, 16, tzinfo=timezone.utc)
    assert game.current_price == "FREE"
    assert game.original_price is None


def test_unrevealed_placeholder_is_skipped_even_once_its_window_opens():
    offer = mystery()
    offer["promotions"] = promotions(current=[promotion()])
    assert parse_offers(feed(offer), NOW, "en-GB") == []


@pytest.mark.parametrize("slug", [None, "", "[]", "null", "bad slug", "../x", 7])
def test_unusable_product_slug_produces_no_link(slug):
    game = parse_one(productSlug=slug)
    assert game.claim_url is None
    assert game.store_url == "https://store.epicgames.com/en-GB/free-games"


def test_home_suffix_is_removed_from_a_slug():
    assert parse_one(productSlug="some-game/home").claim_url.endswith("/p/some-game")


def test_offer_mapping_is_used_when_there_is_no_slug():
    game = parse_one(
        productSlug=None,
        offerMappings=[{"pageSlug": "mapped-game", "pageType": "productHome"}],
    )
    assert game.claim_url == "https://store.epicgames.com/en-GB/p/mapped-game"


def test_catalogue_mapping_is_used_only_when_unambiguous():
    one = {"mappings": [{"pageSlug": "only-game", "pageType": "productHome"}]}
    two = {
        "mappings": one["mappings"]
        + [{"pageSlug": "other-game", "pageType": "productHome"}]
    }
    assert parse_one(productSlug=None, catalogNs=one).claim_url.endswith("/only-game")
    assert parse_one(productSlug=None, catalogNs=two).claim_url is None


def test_mappings_that_are_not_product_pages_are_ignored():
    mappings = [{"pageSlug": "an-add-on", "pageType": "addon"}]
    assert parse_one(productSlug=None, offerMappings=mappings).claim_url is None


def test_bundles_link_to_the_bundle_section():
    game = parse_one(offerType="BUNDLE")
    assert "/en-GB/bundles/" in game.claim_url


def test_landscape_artwork_is_preferred_and_url_is_escaped():
    game = parse_one()
    assert game.image_url == "https://cdn.example/wide%20art.jpg"
    assert game.image_is_portrait is False


def test_portrait_artwork_is_the_fallback():
    images = [{"type": "OfferImageTall", "url": "https://cdn.example/t.jpg"}]
    assert parse_one(keyImages=images).image_is_portrait is True


@pytest.mark.parametrize(
    "images",
    [
        None,
        [],
        [None],
        [{"type": "OfferImageWide"}],
        [{"type": "OfferImageWide", "url": "javascript:alert(1)"}],
        [{"type": "VaultClosed", "url": "https://cdn.example/v.jpg"}],
    ],
)
def test_missing_artwork_is_allowed(images):
    assert parse_one(keyImages=images).image_url is None


@pytest.mark.parametrize("description", [None, "", "   ", "Monument Valley 3", 42])
def test_missing_description_is_allowed(description):
    assert parse_one(description=description).description is None


def test_original_price_is_shown_only_when_the_feed_has_a_real_one():
    total = {
        "discountPrice": 0,
        "originalPrice": 1189,
        "currencyCode": "GBP",
        "currencyInfo": {"decimals": 2},
    }
    assert parse_one(price={"totalPrice": total}).original_price == "£11.89"
    assert parse_one().original_price is None  # the feed said 0


@pytest.mark.parametrize(
    "data",
    [None, [], {}, {"data": None}, feed(), feed({"title": "no promotions key"})],
)
def test_unexpected_feed_shape_is_an_error_not_an_empty_result(data):
    with pytest.raises(StorefrontError):
        parse_offers(data, NOW, "en-GB")


class FakeResponse:
    def __init__(self, payload=None, status=200):
        self.payload, self.status = payload, status

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError(f"{self.status} Server Error")

    def json(self):
        if self.payload is None:
            raise ValueError("not JSON")
        return self.payload


class FakeSession:
    def __init__(self, result, search=None):
        self.result, self.calls = result, []
        self.search = search or FakeResponse({})
        self.searches = []

    def post(self, url, **kwargs):
        self.searches.append((url, kwargs))
        if isinstance(self.search, Exception):
            raise self.search
        return self.search

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def test_request_uses_locale_country_and_a_timeout():
    session = FakeSession(FakeResponse(feed(element())))
    games = EpicGamesStore("en-US", "US", session).fetch_giveaways(NOW)
    url, kwargs = session.calls[0]
    assert url == API_URL
    assert kwargs["params"] == {"locale": "en-US", "country": "US"}
    assert kwargs["timeout"] == 30
    assert "/en-US/p/" in games[0].claim_url


@pytest.mark.parametrize(
    "result",
    [
        requests.ConnectionError("offline"),
        requests.Timeout("slow"),
        FakeResponse(status=503),
        FakeResponse(payload=None),
    ],
)
def test_unavailable_endpoint_raises_a_useful_error(result):
    store = EpicGamesStore(session=FakeSession(result))
    with pytest.raises(StorefrontError, match="Epic Games Store"):
        store.fetch_giveaways(NOW)


def announced(**changes):
    later = promotion(
        start="2026-12-28T16:00:00.000Z", end="2026-12-29T16:00:00.000Z"
    )
    return element(promotions=promotions(upcoming=[later]), **changes)


def test_an_announced_game_is_upcoming_and_not_free_now():
    data = feed(announced())
    assert parse_offers(data, NOW, "en-GB") == []
    (game,) = parse_upcoming(data, NOW, "en-GB")
    assert game.title == "Monument Valley 3"
    assert game.start == datetime(2026, 12, 28, 16, tzinfo=timezone.utc)
    assert game.claim_url.endswith("/p/monument-valley-3-e8f642")


def test_an_unrevealed_upcoming_game_is_announced_without_a_link():
    hidden = announced(title="Mystery Game 15 - Holiday Sale 2026", productSlug="[]")
    (game,) = parse_upcoming(feed(hidden), NOW, "en-GB")
    assert (game.title, game.claim_url) == ("Mystery game", None)


def test_started_discounted_and_add_on_offers_are_not_upcoming():
    started = element()
    discounted = element(
        promotions=promotions(
            upcoming=[
                promotion(
                    start="2026-12-28T16:00:00.000Z",
                    end="2026-12-29T16:00:00.000Z",
                    percentage=50,
                )
            ]
        )
    )
    add_on = announced(offerType="ADD_ON")
    assert parse_upcoming(feed(started, discounted, add_on), NOW, "en-GB") == []


def listing(price=2199, offer_type="BASE_GAME", slug="monument-valley-3-e8f642"):
    """A result from the store search."""
    return {
        "offerType": offer_type,
        "productSlug": None,
        "offerMappings": [{"pageSlug": slug, "pageType": "productHome"}],
        "price": {"totalPrice": {"originalPrice": price, "currencyCode": "GBP"}},
    }


def priced_game(*listings, search=None):
    search = search or FakeResponse(feed(*listings))
    session = FakeSession(FakeResponse(feed(element())), search)
    (game,) = EpicGamesStore(session=session).fetch_giveaways(NOW)
    return game, session


def test_a_missing_price_comes_from_the_games_ordinary_listing():
    game, session = priced_game(
        listing(2649, "EDITION", "monument-valley-3-deluxe"),
        listing(499, "ADD_ON"),
        listing(999, slug="another-game"),
        listing(),
    )
    assert game.original_price == "£21.99"
    ((url, sent),) = session.searches
    assert url == GRAPHQL_URL
    assert sent["json"]["variables"] == {
        "title": "Monument Valley 3",
        "country": "GB",
        "locale": "en-GB",
    }


@pytest.mark.parametrize(
    "listings",
    [
        [],
        [listing(0)],
        [listing(999, slug="another-game")],
        [listing(2199), listing(999)],
    ],
)
def test_no_price_is_shown_unless_the_match_is_certain(listings):
    assert priced_game(*listings)[0].original_price is None


@pytest.mark.parametrize(
    "search",
    [requests.Timeout("slow"), FakeResponse(status=503), FakeResponse(payload=None)],
)
def test_a_failed_price_search_still_yields_the_giveaway(search):
    game, _ = priced_game(search=search)
    assert (game.title, game.original_price) == ("Monument Valley 3", None)


def test_a_price_in_the_feed_needs_no_search():
    price = {"totalPrice": {"originalPrice": 1189, "currencyCode": "GBP"}}
    session = FakeSession(FakeResponse(feed(element(price=price))))
    (game,) = EpicGamesStore(session=session).fetch_giveaways(NOW)
    assert game.original_price == "£11.89"
    assert session.searches == []
