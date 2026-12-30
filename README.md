<p align="center"><img src="web/public/logo.png" alt="Freeload's raccoon" width="84"></p>

# Freeload

**Grab it. Keep it.**

Freeload emails you when something new goes free on the Epic Games Store, with
artwork, the offer's end time and a link to claim it.

**[Sign up](https://get.freeloadalerts.workers.dev)** with your email address.
There is nothing to install, and you can unsubscribe from any email. New senders
often land in Junk, so look there for the confirmation.

It is an independent project, not affiliated with or endorsed by Epic Games.

The website also lists the games that are always free to play on Epic, with
search and filters. Those are never emailed.

## Good to know

- A game is listed only if its free promotion is running now and it is a full
  game, not DLC or a demo. When in doubt, Freeload leaves it out.
- The Epic data source is unofficial and could change. If it can't be read, the
  run fails and no email is sent.
- Signups stop at 300, to stay inside Gmail's daily limit.

## For developers

**You don't need anything below to get the emails.** Just
[sign up](https://get.freeloadalerts.workers.dev). This section is for running
and working on Freeload.

### How it works

| Part | Job |
| --- | --- |
| [`web/`](web/README.md), a Cloudflare Worker with a D1 database | Homepage, signup, confirmation, unsubscribe and the welcome email |
| [`src/freeload/`](src/freeload), a Python program on GitHub Actions | Checks for free games each day, emails the list and refreshes the website's coming-soon games and free-to-play list |
| Gmail | Delivers the email |

Each person gets each free promotion once. The subscriber list lives only in the
database, never in this repository.

### Settings

In **Settings → Secrets and variables → Actions**:

| Name | Kind | Value |
| --- | --- | --- |
| `SMTP_HOST` | secret | `smtp.gmail.com` |
| `SMTP_USERNAME` | secret | The account that sends |
| `SMTP_PASSWORD` | secret | Its app password, without spaces |
| `SITE_API_KEY` | secret | The same value as the site's `API_KEY` |
| `SITE_URL` | variable | The site's address, starting `https://` |

Optional: the secrets `SMTP_PORT` (default `587`, or `465`) and `SMTP_FROM`
(default: the username), and these variables:

| Variable | Default |
| --- | --- |
| `EPIC_LOCALE` | `en-GB` |
| `EPIC_COUNTRY` | `GB` |
| `TIMEZONE` | `Europe/London` |
| `SMTP_SECURITY` | `auto` (or `starttls`, `ssl`) |

Deploying the site is described in [web/README.md](web/README.md).

### Schedule

The timer in [.github/workflows/freeload.yml](.github/workflows/freeload.yml) runs
every day at 11:15 US Eastern, shortly after Epic's usual changeover.

GitHub's timer can be late. In a public repository, GitHub also switches it off
after 60 days with no changes to the repository.

<details>
<summary>Optional: run on time with cron-job.org</summary>

1. Make a [fine-grained token](https://github.com/settings/personal-access-tokens/new)
   limited to this repository, with **Actions: Read and write**.
2. On [cron-job.org](https://cron-job.org/en/), create a job that runs **daily** at
   11:15, time zone `America/New_York`, with this URL:

   ```text
   https://api.github.com/repos/J-McGurn/freeload/actions/workflows/freeload.yml/dispatches
   ```

3. Under **Advanced**, use the `POST` method with the body `{"ref":"main"}` and
   these headers:

   | Key | Value |
   | --- | --- |
   | `Authorization` | `Bearer YOUR-TOKEN` |
   | `Accept` | `application/vnd.github+json` |
   | `X-GitHub-Api-Version` | `2026-03-10` |
   | `Content-Type` | `application/json` |

4. Press **Test Run**. `200` or `204` means GitHub accepted it.
5. Add the repository variable `EXTERNAL_SCHEDULER` with the value `true`, so
   GitHub's own timer stays off. Delete it if you stop using cron-job.org.

The token expires. When it does, emails stop until you replace it.

</details>

### Run it on your computer

Needs [Python 3.11 or newer](https://www.python.org/downloads/). In PowerShell:

```powershell
py -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Preview the email in the `preview` folder without sending anything:

```powershell
.\.venv\Scripts\python.exe -m freeload --dry-run
```

Sending for real also needs a deployed [signup site](web/README.md). Copy
`.env.example` to `.env`, fill it in and run the same command without
`--dry-run`.

**Careful:** this emails every subscriber on the site who is due.

### Contributing

Branch from `develop` and open a pull request back into `develop`. Releases go
from `develop` to `main` through another pull request. Tests must pass:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

The web app needs [Node.js 22.13 or newer](https://nodejs.org/). From the `web`
folder:

```powershell
node --test
```

To add a store, create a class in `src/freeload/stores/` with a
`fetch_giveaways(now)` method, and register it in `build_stores` in
`src/freeload/main.py`.

## License

[MIT](LICENSE)
