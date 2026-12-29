// The homepage and the privacy note.
import { CONTACT, escapeHtml, layout } from "./layout.js";

// Store data is untrusted: only https links are used.
const secure = (url) => (typeof url === "string" && url.startsWith("https://") ? url : null);

function signupBox({ siteKey, error, full }) {
  if (full) {
    return `<div class="signup" id="signup">
  <h3>We're full for now</h3>
  <p class="muted">Freeload is a small, free project and has reached its limit of 300 people. Please try again another day.</p>
</div>`;
  }
  return `<form class="signup" method="post" action="/signup">
  ${error ? `<p class="error" role="alert">${escapeHtml(error)}</p>` : ""}
  <div class="row">
    <input type="email" id="signup" name="email" placeholder="you@example.com" aria-label="Email address" autocomplete="email" required maxlength="254">
    <button type="submit">Sign me up</button>
  </div>
  <div class="cf-turnstile" data-sitekey="${escapeHtml(siteKey)}" data-theme="dark" data-size="flexible" data-appearance="interaction-only"></div>
  <p class="muted">Unsubscribe any time. <a href="/privacy">Privacy note</a> · Protected by Cloudflare's bot check</p>
</form>`;
}

function card(game) {
  const image = secure(game.image_url);
  const claim = secure(game.claim_url);
  const link = claim ?? secure(game.store_url);
  const store = escapeHtml(game.store ?? "the store");
  return `<article class="card">
  ${image ? `<img class="art${game.portrait ? " portrait" : ""}" src="${escapeHtml(image)}" alt="">` : '<div class="art"></div>'}
  <div class="body">
    <h3>${escapeHtml(game.title)}</h3>
    <div><span class="free">FREE</span>${game.original_price ? `<s class="was">${escapeHtml(game.original_price)}</s>` : ""}</div>
    ${game.ends_text ? `<div class="ends">Free until ${escapeHtml(game.ends_text)}</div>` : ""}
    ${link ? `<a class="button" href="${escapeHtml(link)}">${claim ? "Claim on" : "See free games on"} ${store}</a>` : ""}
  </div>
</article>`;
}

// games is null when the site can't say what's free, so it says nothing.
function freeSection(games, full) {
  if (!games) return "";
  const none = `Nothing free right now.${full ? "" : " Sign up and we'll tell you when there is."}`;
  return `<section id="now">
  <div class="wrap">
    <h2>Free right now</h2>
    ${games.length ? `<div class="games">${games.map(card).join("\n")}</div>` : `<p class="none">${none}</p>`}
  </div>
</section>`;
}

const HOW = `<section id="how">
  <div class="wrap">
    <h2>How it works</h2>
    <div class="steps">
      <div class="step"><b>1</b><h3>Sign up</h3><p>Enter your email address and tap the link we send you.</p></div>
      <div class="step"><b>2</b><h3>Get told</h3><p>When a new game goes free, it lands in your inbox. Each one only once.</p></div>
      <div class="step"><b>3</b><h3>Claim it</h3><p>Add it to your Epic account before the offer ends, and it's yours to keep.</p></div>
    </div>
  </div>
</section>`;

const FAQS = `<section id="faq">
  <div class="wrap faq">
    <h2>FAQs</h2>
    <details open><summary>Does Freeload cost anything?</summary><p>Not a penny. Freeload is free, and we'll never ask for your payment details.</p></details>
    <details><summary>How often will you email me?</summary><p>Only when something new goes free. Usually about once a week, and more often during Epic's holiday sale.</p></details>
    <details><summary>Which stores do you cover?</summary><p>The Epic Games Store for now.</p></details>
    <details><summary>I didn't get the confirmation email.</summary><p>Look in your Junk or Spam folder, then add ${CONTACT} to your contacts.</p></details>
    <details><summary>How do I stop the emails?</summary><p>Use the unsubscribe link in any of them. Your address is deleted.</p></details>
  </div>
</section>`;

export function homePage({ siteKey, error = "", full = false, games = null }) {
  return layout({
    title: "Free games by email",
    description: "Freeload emails you when something new goes free on the Epic Games Store.",
    head: full ? "" : '\n<script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script>',
    hasNow: Boolean(games),
    home: true,
    content: `<header class="wrap">
  <img src="/logo.png" alt="Freeload raccoon">
  <div class="tag">Grab it. Keep it.</div>
  <h1>Free games, straight to your inbox.</h1>
  <p class="lead">An email when something new goes free on the Epic Games Store. Nothing else.</p>
  ${signupBox({ siteKey, error, full })}
</header>
${freeSection(games, full)}
${HOW}
${FAQS}`,
  });
}

export const privacyPage = () =>
  layout({
    title: "Privacy note",
    description: "What Freeload keeps about you, and why.",
    content: `<div class="wrap note">
<h1>Privacy note</h1>
<p class="muted">Freeload is a free, independent project.</p>
<h2>What we keep</h2>
<p>Your email address, when you signed up and confirmed, and which free games we've sent you.</p>
<h2>Why</h2>
<p>Only to send you free game alerts, once per game. No adverts, and we never sell or share your address for marketing.</p>
<h2>Who handles it</h2>
<p>Cloudflare stores the list and runs the bot check. Gmail delivers the emails.</p>
<h2>Game artwork</h2>
<p>The homepage and emails load pictures from Epic Games' servers, so Epic can see your IP address when they load.</p>
<h2>Light and dark mode</h2>
<p>If you switch, your choice is saved in your own browser and isn't sent to us.</p>
<h2>How long</h2>
<p>Until you unsubscribe, then it's deleted. Signups never confirmed are deleted after 7 days.</p>
</div>`,
  });
