"""Talk to the signup site, which holds the subscriber list.

Error messages never include the key or anybody's address: CI logs are public.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import requests

from freeload.config import SiteConfig

TIMEOUT_SECONDS = 30
ATTEMPTS = 3


class SiteError(Exception):
    """The signup site could not be used."""


@dataclass(frozen=True)
class Recipient:
    email: str = field(repr=False)
    token: str = field(repr=False)
    offers: tuple[str, ...]


class Site:
    def __init__(self, config: SiteConfig) -> None:
        self.config = config

    def unsubscribe_url(self, token: str) -> str:
        return f"{self.config.url}/unsubscribe?token={token}"

    @property
    def privacy_url(self) -> str:
        return f"{self.config.url}/privacy"

    def _post(self, path: str, body: dict) -> dict:
        for attempt in range(1, ATTEMPTS + 1):
            try:
                response = requests.post(
                    f"{self.config.url}{path}",
                    json=body,
                    headers={
                        "Authorization": f"Bearer {self.config.api_key}",
                        "User-Agent": "Freeload",
                    },
                    timeout=TIMEOUT_SECONDS,
                    allow_redirects=False,
                )
                if response.status_code == 401:
                    raise SiteError("The signup site refused SITE_API_KEY.")
                if response.status_code == 200:
                    return response.json()
                problem = f"HTTP {response.status_code}"
            except (requests.RequestException, ValueError) as error:
                problem = type(error).__name__
            if attempt < ATTEMPTS:
                time.sleep(attempt * 2)
        raise SiteError(f"The signup site did not respond properly ({problem}).")

    def save_latest(self, offers: list[dict], subject: str, html: str, text: str) -> None:
        body = {"offers": offers, "subject": subject, "html": html, "text": text}
        self._post("/api/latest", body)

    def save_upcoming(self, games: list[dict]) -> None:
        self._post("/api/upcoming", {"games": games})

    def save_free_games(self, games: list[dict]) -> None:
        self._post("/api/free-games", {"games": games})

    def pending(self, offers: list[str]) -> tuple[int, list[Recipient]]:
        """Places left, and who still needs which of these offers."""
        data = self._post("/api/pending", {"offers": offers})
        recipients = [
            Recipient(item["email"], item["token"], tuple(item["offers"]))
            for item in data["recipients"]
        ]
        return data["places_left"], recipients

    def record(self, token: str, offers: list[str]) -> None:
        self._post("/api/sent", {"token": token, "offers": offers})
