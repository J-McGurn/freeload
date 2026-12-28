"""The whole run, with the store and the mail server replaced."""

from datetime import datetime, timedelta, timezone

import pytest

from gamedrop import main as app
from gamedrop.models import Giveaway
from gamedrop.stores import StorefrontError

SETTINGS = (
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_USERNAME",
    "SMTP_PASSWORD",
    "SMTP_FROM",
    "SMTP_SECURITY",
    "EMAIL_TO",
    "EPIC_LOCALE",
    "EPIC_COUNTRY",
    "TIMEZONE",
)


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch, tmp_path):
    """Keep the developer's real .env and environment out of the tests."""
    monkeypatch.chdir(tmp_path)
    for name in SETTINGS:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def sent(monkeypatch):
    messages = []
    monkeypatch.setattr(app, "send_message", lambda m, c: messages.append(m))
    return messages


def configure_email(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_USERNAME", "sender@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "test-password")
    monkeypatch.setenv("EMAIL_TO", "player@example.org")


def use_store(monkeypatch, result):
    class Store:
        name = "Test Store"

        def fetch_giveaways(self, now):
            if isinstance(result, Exception):
                raise result
            return result

    monkeypatch.setattr(app, "build_stores", lambda config: [Store()])


def one_game():
    now = datetime.now(timezone.utc)
    return Giveaway(
        store="Test Store",
        offer_id="1",
        title="A Game",
        start=now - timedelta(hours=1),
        end=now + timedelta(hours=1),
        store_url="https://store.example/free",
    )


def test_dry_run_writes_a_preview_and_sends_nothing(monkeypatch, sent, tmp_path):
    use_store(monkeypatch, [one_game()])
    assert app.main(["--dry-run"]) == 0
    assert "A Game" in (tmp_path / "preview" / "email.html").read_text("utf-8")
    assert "A Game" in (tmp_path / "preview" / "email.txt").read_text("utf-8")
    assert sent == []


def test_normal_run_sends_one_email(monkeypatch, sent):
    configure_email(monkeypatch)
    use_store(monkeypatch, [one_game()])
    assert app.main([]) == 0
    assert len(sent) == 1


def test_no_free_games_sends_nothing(monkeypatch, sent):
    configure_email(monkeypatch)
    use_store(monkeypatch, [])
    assert app.main([]) == 0
    assert sent == []


def test_store_failure_exits_with_an_error_and_sends_nothing(
    monkeypatch, sent, capsys, caplog
):
    configure_email(monkeypatch)
    use_store(monkeypatch, StorefrontError("Could not reach the store."))
    assert app.main([]) == 1
    assert "Could not reach the store." in caplog.text + capsys.readouterr().out
    assert sent == []


def test_missing_configuration_fails_before_checking_any_store(monkeypatch, sent):
    use_store(monkeypatch, AssertionError("the store must not be checked"))
    assert app.main([]) == 2
    assert sent == []


def test_settings_are_read_from_a_dotenv_file(monkeypatch, sent, tmp_path):
    (tmp_path / ".env").write_text(
        "SMTP_HOST=smtp.example.com\nSMTP_USERNAME=sender@example.com\n"
        "SMTP_PASSWORD=test-password\nEMAIL_TO=player@example.org\n",
        encoding="utf-8",
    )
    use_store(monkeypatch, [one_game()])
    try:
        assert app.main([]) == 0
    finally:
        import os

        for name in SETTINGS:
            os.environ.pop(name, None)
    assert len(sent) == 1
