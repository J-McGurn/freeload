# GameDrop

**Never miss a free game.**

GameDrop emails you when games are 100% off, with artwork, the offer's end time
and a link to claim each one. It currently checks the Epic Games Store and runs on
GitHub Actions, so nothing needs to stay running on your computer.

It is an independent project, not affiliated with or endorsed by Epic Games.

## Set up your own

1. **Fork** this repository.
2. In your fork, open **Settings → Secrets and variables → Actions** and add these
   secrets:

   | Secret | Value |
   | --- | --- |
   | `SMTP_HOST` | Your mail server, such as `smtp.gmail.com` |
   | `SMTP_USERNAME` | The account that sends |
   | `SMTP_PASSWORD` | Its password, app password or API key |
   | `EMAIL_TO` | Who receives the email (commas separate several) |

3. Open the **Actions** tab, enable workflows, then choose **GameDrop → Run
   workflow** to test it. No email is sent if nothing is free.

**Gmail:** turn on 2-Step Verification and use an
[App Password](https://myaccount.google.com/apppasswords), without spaces.
**Outlook:** personal Outlook.com and Hotmail accounts can't send, though they can
receive.

## Optional settings

Add `SMTP_PORT` (default `587`, or `465`) or `SMTP_FROM` (default: your username)
as secrets. Add any of these as repository **variables**:

| Variable | Default |
| --- | --- |
| `EPIC_LOCALE` | `en-GB` |
| `EPIC_COUNTRY` | `GB` |
| `TIMEZONE` | `Europe/London` |
| `SMTP_SECURITY` | `auto` (or `starttls`, `ssl`) |

## Schedule

The schedule is in
[.github/workflows/gamedrop.yml](.github/workflows/gamedrop.yml), with a weekly
and a daily option. Keep one active. Daily suits seasonal sales, but repeats any
game that stays free.

GitHub can start scheduled runs late, and turns them off in public repositories
after 60 days without activity.

<details>
<summary>More punctual: use an outside scheduler</summary>

1. Create a
   [fine-grained token](https://github.com/settings/personal-access-tokens/new)
   for your fork only, with **Actions: Read and write**.
2. In a scheduler such as [cron-job.org](https://cron-job.org/en/), create a job:
   - **URL:**
     `https://api.github.com/repos/YOUR-USERNAME/gamedrop/actions/workflows/gamedrop.yml/dispatches`
   - **Method:** `POST`
   - **Headers:** `Accept: application/vnd.github+json`,
     `Authorization: Bearer YOUR-TOKEN`,
     `X-GitHub-Api-Version: 2026-03-10`, `Content-Type: application/json`
   - **Body:** `{"ref":"main"}`
   - **Time:** shortly after 11:00 `America/New_York`, when Epic changes its games
3. Run a test from the scheduler. A `200` response means it worked.
4. Add the repository variable `EXTERNAL_SCHEDULER` with the value `true`, so
   GitHub's own schedule doesn't send a second email.

Runs stop when the token expires, so note the date.

</details>

## Run it on your computer

Needs [Python 3.11 or newer](https://www.python.org/downloads/). In PowerShell:

```powershell
py -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Preview the email in the `preview` folder without sending it:

```powershell
.\.venv\Scripts\python.exe -m gamedrop --dry-run
```

To send for real, copy `.env.example` to `.env`, fill it in and run the same
command without `--dry-run`.

## Good to know

- A game is listed only if its free promotion is running now and it is a full
  game, not DLC or a demo. When in doubt, GameDrop leaves it out.
- The Epic data source is unofficial and could change. If it can't be read, the
  run fails and no email is sent.
- GameDrop keeps no history, so each run emails everything free at that moment.

## Contributing

Branch from `develop` and open a pull request back into `develop`. Releases go
from `develop` to `main` through another pull request. Tests must pass:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

To add a store, create a class in `src/gamedrop/stores/` with a
`fetch_giveaways(now)` method, and register it in `build_stores` in
`src/gamedrop/main.py`.

## License

[MIT](LICENSE)
