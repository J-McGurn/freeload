# GameDrop

**Never miss a free game.**

GameDrop automatically discovers games available for 100% off on digital
storefronts and sends notifications so you never miss a giveaway.

The first supported storefront is the Epic Games Store. Notifications are sent by
email, and GitHub Actions runs GameDrop for you on a schedule, so nothing needs
to stay running on your computer.

GameDrop is an independent project. It is not affiliated with or endorsed by Epic
Games.

## What you get

One email containing every verified free game, each with:

- artwork and a short description
- a clear **FREE** label, plus the usual price when the store reports one
- the date and time the offer ends, in your time zone
- a button to claim it

The email has both HTML and plain-text versions.

## Quick start (Windows, PowerShell)

You need [Python 3.11 or newer](https://www.python.org/downloads/) and
[Git](https://git-scm.com/download/win). Run these from the project folder:

```powershell
py -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Preview the email without sending anything (no email settings needed):

```powershell
.\.venv\Scripts\python.exe -m gamedrop --dry-run
```

This writes `preview\email.html` and `preview\email.txt`. Open the HTML file in a
browser:

```powershell
Invoke-Item preview\email.html
```

To send a real email, create your settings file, fill it in, then run GameDrop:

```powershell
Copy-Item .env.example .env
```

```powershell
.\.venv\Scripts\python.exe -m gamedrop
```

On macOS or Linux, use `python3 -m venv .venv` and `.venv/bin/python`.

## Configuration

Settings are read from environment variables, or from a `.env` file in the folder
you run GameDrop from. Real environment variables take priority.

| Name | Required to send | Default | Meaning |
| --- | --- | --- | --- |
| `SMTP_HOST` | yes | | Your mail server, such as `smtp.gmail.com` |
| `SMTP_PORT` | no | `587` | `587` (STARTTLS) or `465` (implicit TLS) |
| `SMTP_USERNAME` | yes | | Usually your email address |
| `SMTP_PASSWORD` | yes | | Password, app password or API key |
| `SMTP_FROM` | no | `SMTP_USERNAME` | Sender address |
| `EMAIL_TO` | yes | | Recipient; separate several with commas |
| `SMTP_SECURITY` | no | `auto` | `auto`, `starttls` or `ssl` |
| `EPIC_LOCALE` | no | `en-GB` | Store language, such as `en-US` |
| `EPIC_COUNTRY` | no | `GB` | Two-letter store country |
| `TIMEZONE` | no | `Europe/London` | [Time zone name](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones) for expiry times |

Connections are always encrypted and certificates are always checked. There is no
unencrypted option. Everyone listed in `EMAIL_TO` can see the other addresses.

## Email providers

### Gmail

1. Turn on 2-Step Verification for your Google account.
2. Create an [App Password](https://myaccount.google.com/apppasswords).
3. Use it as `SMTP_PASSWORD`, without the spaces.

```text
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
```

### Outlook and Microsoft

GameDrop signs in with a username and password. Microsoft is moving away from
that, so check which kind of account you have:

- **Personal Outlook.com, Hotmail or Live accounts do not work.** Microsoft's
  [settings page](https://support.microsoft.com/en-us/office/pop-imap-and-smtp-settings-for-outlook-com-d088b986-291d-42b8-9564-9c414e2aa040)
  says these accounts require OAuth2, which GameDrop does not support.
- **Microsoft 365 work or school accounts** (`smtp.office365.com`, port `587`)
  work only if your administrator allows SMTP AUTH with a password. Microsoft is
  [switching this off by default](https://techcommunity.microsoft.com/blog/Exchange/updated-exchange-online-smtp-auth-basic-authentication-deprecation-timeline/4489835)
  from around the end of 2026.

You can still *receive* GameDrop emails at an Outlook address. Only the sending
account is affected.

### Other SMTP providers

Use the host, port and credentials from your provider. If the username is not an
email address (some providers use `apikey` or an ID), set `SMTP_FROM` to a sender
address the provider has verified.

## Run it automatically with GitHub Actions

The workflow in [.github/workflows/gamedrop.yml](.github/workflows/gamedrop.yml)
runs at 11:15 US Eastern time, shortly after Epic's changeover, either weekly on
Thursdays or daily depending on which schedule is active. It can also be started
by hand.

See [docs/PUBLISHING.md](docs/PUBLISHING.md) for the full walkthrough. In short:

1. Fork or push this repository to GitHub.
2. Add your email settings under **Settings → Secrets and variables → Actions**.
3. Open the **Actions** tab, enable workflows, and run **GameDrop** once by hand.

To change the schedule, edit the `cron` and `timezone` lines. Without a
`timezone`, GitHub reads the time as UTC.

Region settings are optional repository **variables** (not secrets):
`EPIC_LOCALE`, `EPIC_COUNTRY`, `TIMEZONE` and `SMTP_SECURITY`.

### Optional: a more punctual scheduler

GitHub can start scheduled runs late. If that matters to you, an outside
scheduler such as [cron-job.org](https://cron-job.org/en/) can start the workflow
instead. GitHub still does the work.

1. Create a
   [fine-grained token](https://github.com/settings/personal-access-tokens/new)
   limited to your GameDrop repository, with **Actions: Read and write**.
2. In the scheduler, create a daily job at 11:15 `America/New_York` with:
   - **URL:**
     `https://api.github.com/repos/YOUR-USERNAME/gamedrop/actions/workflows/gamedrop.yml/dispatches`
   - **Method:** `POST`
   - **Headers:** `Accept: application/vnd.github+json`,
     `Authorization: Bearer YOUR-TOKEN`,
     `X-GitHub-Api-Version: 2026-03-10`, `Content-Type: application/json`
   - **Body:** `{"ref":"main"}`
3. Turn on failure notifications, then use the scheduler's test run. It starts a
   real run.
4. Once that works, add the repository variable `EXTERNAL_SCHEDULER` with the
   value `true`.

For weekly runs, schedule the job for Thursdays only.

The scheduler holds your token, so keep its permissions to the above. When the
token expires, the runs stop until you replace it.

## How GameDrop decides a game is free

An offer is included only when all of these are true:

1. It has a promotion in `promotionalOffers` (upcoming promotions are ignored).
2. The promotion has started and has not ended, compared in UTC.
3. It is a `PERCENTAGE` discount with `discountPercentage` of `0`, which in
   Epic's data means nothing is left to pay.
4. It lasts no more than 60 days, so permanently free titles are not treated as
   giveaways.
5. The feed does not report a current price above zero.
6. It is identified as a full game, not DLC, an add-on, software or a demo.
7. It is not a "Mystery Game" placeholder that has no store page yet.

When something is uncertain, GameDrop leaves the game out. Offers that are free
but skipped are named in the run log.

Claim links come from the feed's product slug or page mappings. GameDrop never
guesses one: without a usable link, the email links to the store's free games
page instead.

## Limitations

- **Unofficial data source.** The Epic endpoint is undocumented and can change or
  disappear. If it cannot be read, the run fails with an error and no email is
  sent. A subtler change in field names could make games be skipped silently.
- **Schedule.** Giveaways that start and end between two runs are missed. Epic
  often runs daily giveaways in its December sale, so use the daily schedule
  then.
- **No history.** Every run emails everything that is free at that moment, even
  if you were already told about it.
- **Original prices** are often reported as `0` by the feed. GameDrop then shows
  only **FREE**.
- **Region.** Results reflect `EPIC_COUNTRY`. Age ratings and regional
  availability on your own account may differ.
- **GitHub scheduling.** Scheduled runs can start late. Forks have scheduled
  workflows turned off until you enable them, and GitHub disables them in public
  repositories after 60 days without repository activity. Re-enable from the
  **Actions** tab.

## Project layout

```text
src/gamedrop/
  main.py          command line: check stores, then preview or send
  config.py        settings from the environment
  models.py        Giveaway, the only thing the email system sees
  filters.py       rules shared by all stores
  stores/epic.py   everything specific to the Epic Games Store
  email_sender.py  rendering and SMTP
  templates/       email.html and email.txt
tests/             offline tests with mocked store and mail server
```

### Adding another storefront

1. Add a module in `src/gamedrop/stores/` with a class that has a `name` and a
   `fetch_giveaways(now)` method returning `Giveaway` objects. Raise
   `StorefrontError` if the store cannot be read.
2. Register it in `build_stores` in `src/gamedrop/main.py`.

The email groups games by store, so it needs no changes. Note that a failure in
any one store currently stops the whole run.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

The tests never touch the network.

## Contributing

`main` is the released version and `develop` collects changes for the next one.

1. Branch from `develop`, for example `feature/steam-support`.
2. Open a pull request **into `develop`**. GitHub preselects `main`, so change
   the base branch. It is merged with **Squash and merge**.
3. To release, open a pull request from `develop` into `main` and merge it with a
   **merge commit**.

Both branches only accept pull requests whose tests pass. Urgent fixes follow the
same steps.

## License

[MIT](LICENSE)
