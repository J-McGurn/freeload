# Publishing GameDrop to GitHub

Work through these in order. Commands are for PowerShell, run from the project
folder. Replace `YOUR-USERNAME` with your GitHub username.

## Before you push: check your commit email

Commits record your email address, and anyone can read it in a public repository.
To keep it private, find your `noreply` address on GitHub under
**Settings → Emails** (tick **Keep my email addresses private**), then:

```powershell
git config user.email "ID+YOUR-USERNAME@users.noreply.github.com"
```

```powershell
git commit --amend --reset-author --no-edit
```

The second command rewrites only the latest commit, so do this while there is one
commit.

## 1. Create the repository

Go to <https://github.com/new> and set:

- **Repository name:** `gamedrop`
- **Description:** GameDrop automatically discovers games available for 100% off
  on digital storefronts and sends notifications so you never miss a giveaway.
- **Visibility:** Private while you set it up; change it to Public when ready.
- Leave **README**, **.gitignore** and **license** unticked. The project already
  has them.

## 2. Connect your local repository

```powershell
git remote add origin https://github.com/YOUR-USERNAME/gamedrop.git
```

## 3. Push the first commit

```powershell
git push -u origin main
```

Git may open a browser window to sign you in.

## 4. Add the secrets

On the repository page: **Settings → Secrets and variables → Actions →
New repository secret**. Add each of these by name:

| Secret name | What to put in it | Needed? |
| --- | --- | --- |
| `SMTP_HOST` | Your mail server, e.g. `smtp.gmail.com` | Yes |
| `SMTP_USERNAME` | The account that sends, e.g. `you@gmail.com` | Yes |
| `SMTP_PASSWORD` | A Gmail App Password, or your provider's password or API key | Yes |
| `EMAIL_TO` | Where to send the email. Commas separate several addresses | Yes |
| `SMTP_PORT` | `587` or `465` | No, defaults to `587` |
| `SMTP_FROM` | Sender address | No, defaults to `SMTP_USERNAME` |

To change region or time zone, use the **Variables** tab next to Secrets:
`EPIC_LOCALE`, `EPIC_COUNTRY`, `TIMEZONE`.

Outlook users: read the Outlook section of the [README](../README.md) first.

## 5. Enable GitHub Actions

Open the **Actions** tab. If you see a button asking you to enable workflows,
click it. If Actions is switched off entirely, go to **Settings → Actions →
General** and allow actions to run.

## 6. Run it by hand

**Actions → GameDrop** (left sidebar) **→ Run workflow → Run workflow**.

This sends a real email if a game is free.

## 7. Check that the email arrived

1. Open the run and wait for a green tick.
2. Expand the **Run GameDrop** step. You should see the games listed and
   `Email sent to 1 recipient(s).`
3. Check your inbox, and your spam folder the first time.

`Email sent` means your mail server accepted the message. Delivery to the inbox
is up to the mail providers.

## If something goes wrong

| Log message | What to do |
| --- | --- |
| `Missing email configuration: ...` | Add the named secrets. Names must match exactly. |
| `The SMTP server rejected the login` | Gmail needs an App Password. Check the username. |
| `refused the sender` | Set `SMTP_FROM` to an address your provider has verified. |
| `Could not send the email` or `secure connection` | Check `SMTP_HOST` and `SMTP_PORT`. |
| `Could not reach the Epic Games Store` | Run it again later. |
| `No verified free games right now` | Nothing qualifies, so no email was sent. |

GitHub emails you when a scheduled run fails, according to your notification
settings.
