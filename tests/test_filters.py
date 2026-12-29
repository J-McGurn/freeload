"""Which offers count as a free game right now."""

from datetime import datetime, timedelta, timezone

import pytest

from conftest import NOW, element, feed, promotion, promotions
from freeload.filters import is_current, parse_timestamp, unique_and_sorted
from freeload.stores.epic import is_full_game, parse_offers


def titles(*elements, now=NOW):
    return [game.title for game in parse_offers(feed(*elements), now, "en-GB")]


def with_promotion(**kwargs):
    return element(promotions=promotions(current=[promotion(**kwargs)]))


def test_started_and_unexpired_promotion_is_included():
    assert titles(element()) == ["Monument Valley 3"]


def test_start_is_inclusive_and_end_is_exclusive():
    start = datetime(2026, 12, 27, 16, tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    second = timedelta(seconds=1)
    assert is_current(start, end, start)
    assert is_current(start, end, end - second)
    assert not is_current(start, end, start - second)
    assert not is_current(start, end, end)


def test_future_promotion_is_excluded():
    future = with_promotion(
        start="2026-12-28T16:00:00.000Z", end="2026-12-29T16:00:00.000Z"
    )
    assert titles(future) == []


def test_upcoming_promotions_are_never_used_even_if_their_dates_look_current():
    offer = element(promotions=promotions(upcoming=[promotion()]))
    assert titles(offer) == []


def test_expired_promotion_is_excluded():
    expired = with_promotion(
        start="2026-12-20T16:00:00.000Z", end="2026-12-27T16:00:00.000Z"
    )
    assert titles(expired) == []


@pytest.mark.parametrize(
    "changes",
    [
        {"percentage": 20},
        {"percentage": 100},
        {"percentage": None},
        {"percentage": False},
        {"percentage": "0"},
        {"discount_type": "FIXED"},
    ],
)
def test_promotion_that_is_not_one_hundred_percent_off_is_excluded(changes):
    assert titles(with_promotion(**changes)) == []


@pytest.mark.parametrize(
    "value",
    [
        None,
        {},
        [],
        "soon",
        {"promotionalOffers": None},
        {"promotionalOffers": [None, {}, {"promotionalOffers": None}]},
        {"promotionalOffers": [{"promotionalOffers": [None, {}]}]},
        promotions(current=[promotion(start=None)]),
        promotions(current=[promotion(end="not a date")]),
        promotions(current=[promotion(end="2026-12-28T16:00:00")]),  # no zone
        promotions(current=[{"startDate": "2026-12-27T16:00:00Z"}]),
    ],
)
def test_missing_or_malformed_promotion_data_is_handled(value):
    assert titles(element(promotions=value)) == []


def test_price_above_zero_contradicts_the_promotion():
    offer = element(price={"totalPrice": {"discountPrice": 499}})
    assert titles(offer) == []


def test_missing_price_does_not_exclude_a_giveaway():
    assert titles(element(price=None)) == ["Monument Valley 3"]


def test_multiple_qualifying_games_are_all_included():
    many = [element(id=str(n), title=f"Game {n}") for n in range(8)]
    assert titles(*many) == [f"Game {n}" for n in range(8)]


@pytest.mark.parametrize(
    "changes",
    [
        {"offerType": "DLC"},
        {"offerType": "ADD_ON"},
        {"offerType": "VIRTUAL_CURRENCY"},
        {"categories": [{"path": "games"}, {"path": "addons"}]},
        {"categories": [{"path": "addons/durable"}]},
        {"offerType": "BASE_GAME", "categories": [{"path": "addons"}]},
        {"categories": [{"path": "software"}, {"path": "applications"}]},
        {"categories": [{"path": "games/demo"}, {"path": "games"}]},
        {"categories": [{"path": "freegames"}]},  # nothing says it is a game
        {"categories": None},
    ],
)
def test_dlc_and_uncertain_offers_are_not_presented_as_games(changes):
    assert titles(element(**changes)) == []


def test_base_game_without_categories_is_a_game():
    assert is_full_game({"offerType": "BASE_GAME"})


def test_permanently_free_game_without_a_promotion_is_excluded():
    free_to_play = element(promotions=None)
    assert titles(free_to_play, element(id="other", promotions=promotions())) == []


def test_endless_free_promotion_is_treated_as_free_to_play():
    forever = with_promotion(
        start="2020-01-01T00:00:00.000Z", end="2099-01-01T00:00:00.000Z"
    )
    assert titles(forever) == []


@pytest.mark.parametrize("flag", [True, False, None])
def test_code_redemption_flag_does_not_exclude_a_giveaway(flag):
    assert titles(element(isCodeRedemptionOnly=flag)) == ["Monument Valley 3"]


def test_status_and_effective_date_are_ignored():
    offer = element(status="INACTIVE", effectiveDate=None, viewableDate=None)
    assert titles(offer) == ["Monument Valley 3"]


def test_parse_timestamp_converts_to_utc():
    parsed = parse_timestamp("2026-12-28T17:00:00+01:00")
    assert parsed == datetime(2026, 12, 28, 16, tzinfo=timezone.utc)
    assert parsed.utcoffset() == timedelta(0)


def test_duplicate_offers_appear_once():
    games = parse_offers(feed(element(), element()), NOW, "en-GB")
    assert len(unique_and_sorted(games)) == 1
