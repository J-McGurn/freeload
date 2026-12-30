"""The whole run, with the store and the mail server replaced."""

from datetime import datetime, timedelta, timezone

import pytest

from freeload import main as app
from freeload.models import Giveaway
from freeload.stores import StorefrontError

SETTINGS = (
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_USERNAME",
    "SMTP_PASSWORD",
    "SMTP_FROM",
    "SMTP_SECURITY",
    "SITE_URL",
    "SITE_API_KEY",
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
    """Record what would be sent to the list, without a site or mail server."""
    runs = []
    monkeypatch.setattr(app, "prepare_welcome", lambda *args: None)
    monkeypatch.setattr(app, "update_free_games", lambda site, config, now: True)
    monkeypatch.setattr(app, "find_upcoming", lambda stores, now: [])
    monkeypatch.setattr(app, "update_upcoming", lambda site, games, config: True)
    monkeypatch.setattr(
        app, "deliver", lambda site, mailer, games, *args: runs.append(games) or 0
    )
    return runs


def configure_email(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_USERNAME", "sender@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "test-password")
    monkeypatch.setenv("SITE_URL", "https://get.example.workers.dev")
    monkeypatch.setenv("SITE_API_KEY", "test-key")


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


def test_normal_run_delivers_to_the_list(monkeypatch, sent):
    configure_email(monkeypatch)
    use_store(monkeypatch, [one_game()])
    assert app.main([]) == 0
    assert len(sent) == 1


def test_any_failed_email_fails_the_run(monkeypatch, sent):
    configure_email(monkeypatch)
    use_store(monkeypatch, [one_game()])
    monkeypatch.setattr(app, "deliver", lambda *args: 2)
    assert app.main([]) == 1


def test_no_free_games_still_reports_in(monkeypatch, sent):
    configure_email(monkeypatch)
    use_store(monkeypatch, [])
    assert app.main([]) == 0
    assert sent == [[]]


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
        "SMTP_PASSWORD=test-password\nSITE_URL=https://get.example.workers.dev\n"
        "SITE_API_KEY=test-key\n",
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


def test_a_broken_free_to_play_list_fails_the_run_but_not_the_alerts(monkeypatch):
    configure_email(monkeypatch)
    use_store(monkeypatch, [one_game()])
    delivered = []
    monkeypatch.setattr(app, "prepare_welcome", lambda *args: None)
    monkeypatch.setattr(app, "deliver", lambda *args: delivered.append(1) or 0)
    monkeypatch.setattr(app, "find_upcoming", lambda *args: [])
    monkeypatch.setattr(app, "update_upcoming", lambda *args: True)

    def down(*args):
        raise StorefrontError("Search is down.")

    monkeypatch.setattr(app, "fetch_free_games", down)
    assert app.main([]) == 1
    assert delivered == [1]


def test_broken_coming_soon_games_fail_the_run_but_not_the_alerts(monkeypatch):
    configure_email(monkeypatch)

    class Store:
        name = "Test Store"

        def fetch_giveaways(self, now):
            return [one_game()]

        def fetch_upcoming(self, now):
            raise StorefrontError("The feed is down.")

    delivered = []
    monkeypatch.setattr(app, "build_stores", lambda config: [Store()])
    monkeypatch.setattr(app, "prepare_welcome", lambda *args: None)
    monkeypatch.setattr(app, "deliver", lambda *args: delivered.append(1) or 0)
    monkeypatch.setattr(app, "update_free_games", lambda *args: True)
    assert app.main([]) == 1
    assert delivered == [1]


def test_emails_are_given_the_coming_soon_games(monkeypatch, sent):
    configure_email(monkeypatch)
    use_store(monkeypatch, [one_game()])
    soon, seen = [one_game()], []
    monkeypatch.setattr(app, "find_upcoming", lambda stores, now: soon)
    monkeypatch.setattr(app, "prepare_welcome", lambda *args: seen.append(args[3]))
    monkeypatch.setattr(app, "deliver", lambda *args: seen.append(args[4]) or 0)
    assert app.main([]) == 0
    assert seen == [soon, soon]
