"""Storefront integrations.

To support another store, add a module here with a class that satisfies
:class:`Storefront`, then register it in ``freeload.main.build_stores``.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from freeload.models import Giveaway


class StorefrontError(Exception):
    """A store could not be checked, so its results cannot be trusted."""


class Storefront(Protocol):
    name: str

    def fetch_giveaways(self, now: datetime) -> list[Giveaway]:
        """Return the games that are verified as free at ``now``.

        Raise StorefrontError if the store cannot be read. An empty list means
        the store was read successfully and nothing qualifies.
        """
        ...

    def fetch_upcoming(self, now: datetime) -> list[Giveaway]:
        """Return the games announced as free after ``now``, soonest first."""
        ...
