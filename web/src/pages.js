// The pages, following the agreed signup journey mockups.
const CONTACT = "freeload.alerts@gmail.com";

export function escapeHtml(value) {
  const entities = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  return String(value).replace(/[&<>"']/g, (c) => entities[c]);
}

const STYLE = `
  * { box-sizing: border-box; }
  body { margin: 0; background: #12121a; color: #e8e8ee; font: 16px/1.5 'Segoe UI', Helvetica, Arial, sans-serif; }
  main { min-height: 100vh; max-width: 460px; margin: 0 auto; padding: 40px 24px 24px; display: flex; flex-direction: column; align-items: center; text-align: center; }
  main img { width: 112px; height: 112px; }
  .word { margin-top: 8px; font: 700 36px/1.1 'Arial Rounded MT Bold', 'Trebuchet MS', sans-serif; color: #ffd23f; }
  .tag { color: #9a9aa6; font-size: 14px; }
  h1 { margin: 28px 0 8px; font-size: 24px; line-height: 1.25; color: #fff; }
  p { margin: 0 0 14px; }
  .muted { color: #9a9aa6; font-size: 13px; }
  form { width: 100%; max-width: 340px; display: flex; flex-direction: column; align-items: center; gap: 10px; margin-bottom: 14px; }
  input[type=email] { width: 100%; padding: 13px 14px; border: 1px solid #3a3a52; border-radius: 10px; background: #1c1c29; color: #fff; font: inherit; }
  button, .button { display: block; width: 100%; max-width: 340px; padding: 13px; border: 0; border-radius: 10px; background: #ffd23f; color: #1f2a44; font: 800 16px 'Segoe UI', Helvetica, Arial, sans-serif; text-align: center; text-decoration: none; cursor: pointer; }
  .quiet { background: transparent; color: #e8e8ee; border: 1px solid #3a3a52; font-weight: 600; }
  a { color: #ffd23f; }
  .foot { margin-top: auto; padding-top: 18px; }
  .note { text-align: left; }
  .note h2 { margin: 16px 0 2px; font-size: 15px; color: #ffd23f; }
`;

function page(title, body, { brand = false, head = "" } = {}) {
  const word = brand ? '<div class="word">freeload</div><div class="tag">Grab it. Keep it.</div>' : "";
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${title} | Freeload</title>
<link rel="icon" href="/logo.png">
<style>${STYLE}</style>${head}
</head>
<body>
<main>
<img src="/logo.png" alt="Freeload raccoon">
${word}
${body}
</main>
</body>
</html>`;
}

export function signupPage({ siteKey, error = "" }) {
  return page(
    "Free games by email",
    `<h1>Free games, straight to your inbox.</h1>
<p>An email when something new goes free on the Epic Games Store. Nothing else.</p>
${error ? `<p role="alert"><b>${escapeHtml(error)}</b></p>` : ""}
<form method="post" action="/signup">
  <input type="email" name="email" placeholder="you@example.com" aria-label="Email address" autocomplete="email" required maxlength="254">
  <div class="cf-turnstile" data-sitekey="${escapeHtml(siteKey)}" data-theme="dark"></div>
  <button type="submit">Sign me up</button>
</form>
<p class="muted">Your address is only used to send these. Unsubscribe any time. <a href="/privacy">Privacy note</a></p>
<p class="muted foot">An independent project, not affiliated with or endorsed by Epic Games.</p>`,
    { brand: true, head: '\n<script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script>' },
  );
}

export const checkEmailPage = (email) =>
  page(
    "Check your email",
    `<h1>Check your email</h1>
<p>We've sent a message to <b>${escapeHtml(email)}</b>. Open it to finish signing up.</p>
<p><b>Nothing there?</b> Look in your Junk or Spam folder. New senders often land there.</p>`,
  );

export const confirmPage = (email, token) =>
  page(
    "One last tap",
    `<h1>One last tap</h1>
<p>Send free game alerts to <b>${escapeHtml(email)}</b>?</p>
<form method="post" action="/confirm?token=${escapeHtml(token)}"><button type="submit">Yes, sign me up</button></form>`,
  );

export const signedUpPage = () =>
  page(
    "You're in",
    `<h1>You're in.</h1>
<p>Add <b>${CONTACT}</b> to your contacts so our emails don't end up in Junk.</p>`,
  );

export const unsubscribePage = (email, token) =>
  page(
    "Stop the alerts?",
    `<h1>Stop the alerts?</h1>
<p>This removes <b>${escapeHtml(email)}</b> from Freeload.</p>
<form method="post" action="/unsubscribe?token=${escapeHtml(token)}">
  <button type="submit">Unsubscribe</button>
  <a class="button quiet" href="/">Keep sending them</a>
</form>`,
  );

export const unsubscribedPage = () =>
  page(
    "You're unsubscribed",
    `<h1>You're unsubscribed</h1>
<p>We've deleted your address. You can sign up again whenever you like.</p>`,
  );

export const fullPage = () =>
  page(
    "We're full for now",
    `<h1>We're full for now</h1>
<p>Freeload is a small, free project and has reached its limit of 300 people.</p>
<p>Please try again another day.</p>`,
    { brand: true },
  );

export const expiredPage = () =>
  page(
    "That link has expired",
    `<h1>That link has expired</h1>
<p>Confirmation links last 7 days. Sign up again and we'll send a fresh one.</p>
<a class="button" href="/">Back to signup</a>`,
  );

export const problemPage = (message) =>
  page(
    "Something went wrong",
    `<h1>Something went wrong</h1>
<p>${escapeHtml(message)}</p>
<a class="button" href="/">Back to signup</a>`,
  );

export const privacyPage = () =>
  page(
    "Privacy note",
    `<div class="note">
<h1>Privacy note</h1>
<p class="muted">Freeload is a free, independent project.</p>
<h2>What we keep</h2>
<p>Your email address, when you signed up and confirmed, and which free games we've sent you.</p>
<h2>Why</h2>
<p>Only to send you free game alerts, once per game. No adverts, and we never sell or share your address for marketing.</p>
<h2>Who handles it</h2>
<p>Cloudflare stores the list and runs the bot check. Gmail delivers the emails.</p>
<h2>How long</h2>
<p>Until you unsubscribe, then it's deleted. Signups never confirmed are deleted after 7 days.</p>
</div>`,
  );
