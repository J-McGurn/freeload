"""Shared test data. Nothing in the test suite talks to the network."""

from __future__ import annotations

import socket
from datetime import datetime, timezone

import pytest

# The moment the reference data was observed.
NOW = datetime(2026, 12, 28, 1, 55, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail loudly if a test tries to open a real connection."""

    def refuse(*args, **kwargs):
        raise AssertionError("tests must not use the network")

    monkeypatch.setattr(socket.socket, "connect", refuse)


def promotion(
    start="2026-12-27T16:00:00.000Z",
    end="2026-12-28T16:00:00.000Z",
    discount_type="PERCENTAGE",
    percentage=0,
):
    return {
        "startDate": start,
        "endDate": end,
        "discountSetting": {
            "discountType": discount_type,
            "discountPercentage": percentage,
        },
    }


def promotions(current=(), upcoming=()):
    def groups(items):
        return [{"promotionalOffers": list(items)}] if items else []

    return {
        "promotionalOffers": groups(current),
        "upcomingPromotionalOffers": groups(upcoming),
    }


def element(**overrides):
    """An offer shaped like Monument Valley 3 in the live feed."""
    data = {
        "title": "Monument Valley 3",
        "id": "mv3",
        "description": "Guide Noor on a journey to find a new source of light.",
        "offerType": "OTHERS",
        "status": "ACTIVE",
        "isCodeRedemptionOnly": True,
        "productSlug": "monument-valley-3-e8f642",
        "urlSlug": "holidaysale-mysterygame12-2026",
        "effectiveDate": "2060-12-08T16:00:00.000Z",
        "categories": [
            {"path": "freegames/vaulted"},
            {"path": "freegames"},
            {"path": "games"},
            {"path": "applications"},
        ],
        "offerMappings": [],
        "catalogNs": {"mappings": []},
        "keyImages": [
            {"type": "OfferImageTall", "url": "https://cdn.example/tall.jpg"},
            {"type": "OfferImageWide", "url": "https://cdn.example/wide art.jpg"},
            {"type": "VaultClosed", "url": "https://cdn.example/vault.jpg"},
        ],
        "price": {
            "totalPrice": {
                "discountPrice": 0,
                "originalPrice": 0,
                "discount": 0,
                "currencyCode": "GBP",
            }
        },
        "promotions": promotions(current=[promotion()]),
    }
    data.update(overrides)
    return data


def feed(*elements):
    return {"data": {"Catalog": {"searchStore": {"elements": list(elements)}}}}
