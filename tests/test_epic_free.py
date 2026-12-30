"""The free-to-play list, with Epic's services replaced."""

from datetime import datetime, timezone

import pytest
import requests

from freeload.stores import StorefrontError
from freeload.stores.epic_free import fetch_free_games

NOW = datetime(2026, 12, 29, tzinfo=timezone.utc)
PAST, COMING = "2020-01-01T00:00:00.000Z", "2099-01-01T00:00:00.000Z"


def element(name, **overrides):
    slug = name.lower().replace(" ", "-")
    data = {
        "title": name,
        "namespace": slug,
        "offerType": "BASE_GAME",
        "releaseDate": PAST,
        "effectiveDate": PAST,
        "productSlug": slug,
        "categories": [{"path": "games/edition/base"}],
        "tags": [
            {"name": "Shooter", "groupName": "genre"},
            {"name": "Online Multiplayer", "groupName": "feature"},
        ],
        "keyImages": [{"type": "OfferImageWide", "url": f"https://cdn1.epicgames.com/{slug}.jpg"}],
        "price": {"totalPrice": {"discountPrice": 0}},
    }
    data.update(overrides)
    return data


class Reply:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


class Epic:
    """Serves the search in pages of two, and poll answers by sandbox id."""

    def __init__(self, elements, answers=None, total=None):
        self.elements, self.answers = elements, answers or {}
        self.total = len(elements) if total is None else total

    def post(self, url, json, **kwargs):
        if "searchStore" in json["query"]:
            start = json["variables"]["start"]
            page = self.elements[start : start + 2]
            found = {"paging": {"total": self.total}, "elements": page}
            return Reply({"data": {"Catalog": {"searchStore": found}}})
        ratings = {}
        for part in json["query"].split("getProductResult(sandboxId: ")[1:]:
            sandbox = part.split('"')[1]
            total = self.answers.get(sandbox, 0)
            ratings[f"g{len(ratings)}"] = {"pollResult": [{"total": total}]}
        return Reply({"data": {"RatingsPolls": ratings}})


def test_every_page_is_read_and_the_most_rated_come_first():
    epic = Epic([element("Alpha"), element("Beta"), element("Gamma")], {"gamma": 50, "beta": 5})
    games = fetch_free_games(NOW, session=epic)
    assert [g["title"] for g in games] == ["Gamma", "Beta", "Alpha"]
    assert games[0] == {
        "title": "Gamma",
        "url": "https://store.epicgames.com/en-GB/p/gamma",
        "image": "https://cdn1.epicgames.com/gamma.jpg",
        "genres": ["Shooter"],
        "modes": ["Multiplayer"],
    }


@pytest.mark.parametrize(
    "overrides",
    [
        {"releaseDate": COMING},
        {"effectiveDate": COMING},
        {"releaseDate": None},
        {"price": {"totalPrice": {"discountPrice": 499}}},
        {"productSlug": None},
        {"offerType": "DLC"},
        {"title": "Some Game Mod Editor"},
    ],
)
def test_anything_not_a_released_free_game_is_left_out(overrides):
    epic = Epic([element("Keep"), element("Drop", **overrides)])
    assert [g["title"] for g in fetch_free_games(NOW, session=epic)] == ["Keep"]


def test_nft_games_are_kept():
    nft = element("Coin Quest", tags=[{"name": "NFT BLOCKCHAIN", "groupName": None}])
    assert len(fetch_free_games(NOW, session=Epic([nft]))) == 1


def test_part_of_a_list_is_an_error():
    with pytest.raises(StorefrontError):
        fetch_free_games(NOW, session=Epic([element("Alpha")], total=10))


def test_an_unreachable_service_is_an_error():
    class Down:
        def post(self, *args, **kwargs):
            raise requests.ConnectionError

    with pytest.raises(StorefrontError):
        fetch_free_games(NOW, session=Down())
