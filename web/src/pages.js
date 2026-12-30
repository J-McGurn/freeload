// The small pages, following the agreed signup journey mockups.
import { CONTACT, escapeHtml, layout } from "./layout.js";

const page = (title, body) =>
  layout({
    title,
    content: `<div class="simple">
<img src="/logo.png" alt="Freeload raccoon">
${body}
</div>`,
  });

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
