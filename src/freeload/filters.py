"""Eligibility rules that apply to every storefront."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta, timezone

from freeload.models import Giveaway

# Real giveaways last days, or a couple of weeks. A "free" promotion running
# longer than this is treated as a permanently free title, not a giveaway.
MAX_GIVEAWAY_DURATION = timedelta(days=60)


def parse_timestamp(value: object) -> datetime | None:
    """Parse an ISO 8601 timestamp into an aware UTC datetime.

    Returns None for anything missing, malformed or without a time zone.
    """
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def is_current(start: datetime, end: datetime, now: datetime) -> bool:
    """True if the promotion has started and has not yet ended."""
    return start <= now < end


def is_limited_time(start: datetime, end: datetime) -> bool:
    """True if the promotion is short enough to be a genuine giveaway."""
    return timedelta(0) < end - start <= MAX_GIVEAWAY_DURATION


def unique_and_sorted(giveaways: Iterable[Giveaway]) -> list[Giveaway]:
    """Remove duplicate offers and list the ones expiring soonest first."""
    unique: dict[tuple[str, str], Giveaway] = {}
    for giveaway in giveaways:
        unique.setdefault((giveaway.store, giveaway.offer_id), giveaway)
    return sorted(unique.values(), key=lambda g: (g.end, g.title.casefold()))
