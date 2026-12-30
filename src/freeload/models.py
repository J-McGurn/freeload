"""Storefront-neutral data models.

Every storefront turns its own data into :class:`Giveaway` objects, and the
email system only ever sees those.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Giveaway:
    """A full game that is 100% off for a limited time.

    Only ones verified as free right now are alerted. Ones that have not started
    yet are listed as coming soon, on the website and below the free ones.
    """

    store: str
    offer_id: str
    title: str
    start: datetime
    end: datetime
    # The store's page listing its free games; used when claim_url is missing.
    store_url: str
    claim_url: str | None = None
    description: str | None = None
    image_url: str | None = None
    image_is_portrait: bool = False
    # Already formatted (for example "£11.89"); None when not reliably known.
    original_price: str | None = None
    current_price: str = "FREE"

    def __post_init__(self) -> None:
        for name in ("start", "end"):
            if getattr(self, name).utcoffset() is None:
                raise ValueError(f"Giveaway.{name} must be timezone-aware")
