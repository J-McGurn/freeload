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

GameDrop's timer is set in
[.github/workflows/gamedrop.yml](.github/workflows/gamedrop.yml). The file has two
timers, one weekly and one daily. A `#` at the start of a line switches that line
off. To change timer, remove the `#` from the two lines of one and add it to the
two lines of the other.

- **Weekly** suits most of the year.
- **Daily** suits sales with a new game every day. It emails you the same game
  again for as long as it stays free.

GitHub's timer can be late. In a public repository, GitHub also switches it off
after 60 days with no changes to the repository.

<details>
<summary>Optional: get your email on time</summary>

A free website, [cron-job.org](https://cron-job.org/en/), can start GameDrop for
you instead of GitHub's timer. Skip this if a late email doesn't bother you.

**Step 1: Make a token, so cron-job.org is allowed to start GameDrop**

1. Open
   [GitHub's new token page](https://github.com/settings/personal-access-tokens/new)
   and give the token a name.
2. Under **Repository access**, choose **Only select repositories** and pick your
   `gamedrop` fork.
3. Under **Permissions**, add **Actions** and set it to **Read and write**.
4. Click **Generate token** and copy it. GitHub only shows it once.

**Step 2: Create the job on cron-job.org**

Sign up and create a cron job that runs every Thursday at 11:15, with the time
zone `America/New_York`. Epic changes its games at 11:00 there. During sales with
a new game every day, set it to run daily instead.

For the URL, replace `YOUR-USERNAME` with your GitHub username:

```text
https://api.github.com/repos/YOUR-USERNAME/gamedrop/actions/workflows/gamedrop.yml/dispatches
```

Under **Advanced**, set the request method to `POST` and the request body to
`{"ref":"main"}`. Then add these four headers, replacing `YOUR-TOKEN` with the
token you copied:

| Key | Value |
| --- | --- |
| `Authorization` | `Bearer YOUR-TOKEN` |
| `Accept` | `application/vnd.github+json` |
| `X-GitHub-Api-Version` | `2026-03-10` |
| `Content-Type` | `application/json` |

**Step 3: Test it**

Click **Test Run**. The number `200` means it worked. If a game is free, you'll
get an email.

**Step 4: Switch off GitHub's timer**

Otherwise GitHub and cron-job.org both start GameDrop, and you get every email
twice.

1. In your fork, open **Settings → Secrets and variables → Actions**.
2. Click the **Variables** tab, then **New repository variable**.
3. For the name, type `EXTERNAL_SCHEDULER`. For the value, type `true`.
4. Click **Add variable**.

If you stop using cron-job.org, delete this variable, or GameDrop will no longer
run by itself.

Your token has an expiry date. After it, emails stop until you make a new token
and put it into cron-job.org.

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
