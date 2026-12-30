// The homepage, the See all page and the privacy note.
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

// A game with a start time hasn't begun yet, so there is nothing to claim.
function card(game) {
  const soon = Boolean(game.starts);
  const image = secure(game.image_url);
  const claim = secure(game.claim_url);
  const link = claim ?? secure(game.store_url);
  const store = escapeHtml(game.store ?? "the store");
  const when = soon
    ? game.starts_text && `Free from ${escapeHtml(game.starts_text)}`
    : game.ends_text && `Free until ${escapeHtml(game.ends_text)}`;
  return `<article class="card">
  ${image ? `<img class="art${game.portrait ? " portrait" : ""}" src="${escapeHtml(image)}" alt="">` : '<div class="art"></div>'}
  <div class="body">
    <h3>${escapeHtml(game.title)}</h3>
    <div><span class="free">${soon ? "COMING SOON" : "FREE"}</span>${game.original_price ? `<s class="was">${escapeHtml(game.original_price)}</s>` : ""}</div>
    ${when ? `<div class="ends">${when}</div>` : ""}
    ${link && !soon ? `<a class="button" href="${escapeHtml(link)}">${claim ? "Claim on" : "See free games on"} ${store}</a>` : ""}
  </div>
</article>`;
}

// Epic's image server can shrink artwork, which is often huge.
const thumbnail = (url) =>
  /^https:\/\/[a-z0-9.-]+\.epicgames\.com\//.test(url)
    ? `${url}${url.includes("?") ? "&" : "?"}resize=1&w=480&h=270&quality=medium`
    : url;

function tile(game) {
  const image = secure(game.image);
  return `<a href="${escapeHtml(secure(game.url) ?? "/free-to-play")}" target="_blank" rel="noopener">${
    image ? `<img src="${escapeHtml(thumbnail(image))}" alt="" loading="lazy">` : ""
  }<span>${escapeHtml(game.title)}</span></a>`;
}

// Left out until the daily run has sent a list.
function playSection(play) {
  if (!play) return "";
  return `<section id="play">
  <div class="wrap">
    <h2>Free to play</h2>
    <p class="intro">Free to download any time. Some sell extras in the game.</p>
    <div class="f2p">${play.games.map(tile).join("\n")}</div>
    <a class="button see-all" href="/free-to-play">See all ${Number(play.count)} games</a>
  </div>
</section>`;
}

// A heading over its own cards. More than one card takes a whole row.
function group(title, games, none = "") {
  return `<div class="group${games.length > 1 ? " many" : ""}">
      <h2>${title}</h2>
      ${games.length ? `<div class="games">${games.map(card).join("\n")}</div>` : `<p class="none">${none}</p>`}
    </div>`;
}

// games is null when the site can't say what's free, so it says nothing about now.
function freeSection(games, upcoming, full) {
  if (!games && !upcoming.length) return "";
  const none = `Nothing free right now.${full ? "" : " Sign up and we'll tell you when there is."}`;
  return `<section id="now">
  <div class="wrap groups">
    ${games ? group("Free now", games, none) : ""}
    ${upcoming.length ? group("Coming soon", upcoming) : ""}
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

// Proves to Google Search Console that the site is ours. Removing it unverifies it.
const VERIFY = '\n<meta name="google-site-verification" content="-KzPCiUUojqg6wANuaE0xF3D3Qa3rO1O7cxGxYSVGm4" />';
const BOT_CHECK = '\n<script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script>';

export function homePage({ siteKey, error = "", full = false, games = null, upcoming = [], play = null }) {
  return layout({
    title: "Free games by email",
    description: "Freeload emails you when something new goes free on the Epic Games Store.",
    head: full ? VERIFY : VERIFY + BOT_CHECK,
    hasNow: Boolean(games) || upcoming.length > 0,
    home: true,
    content: `<header class="wrap">
  <img src="/logo.png" alt="Freeload raccoon">
  <div class="tag">Grab it. Keep it.</div>
  <h1>Free games, straight to your inbox.</h1>
  <p class="lead">An email when something new goes free on the Epic Games Store. Nothing else.</p>
  ${signupBox({ siteKey, error, full })}
</header>
${freeSection(games, upcoming, full)}
${playSection(play)}
${HOW}
${FAQS}`,
  });
}

// A dropdown of tick boxes; the script fills it from the games.
const dropdown = (key, label) => `<details class="drop" data-key="${key}" data-label="${label}">
      <summary>${label}</summary>
      <div class="panel">
        <input class="search find" type="search" placeholder="Search ${label.toLowerCase()}s" aria-label="Search ${label.toLowerCase()}s" hidden>
        <div class="options"></div>
      </div>
    </details>`;

/** games is the list as JSON already made safe for a <script> block, or null. */
export function freePage({ games }) {
  const browser = `<noscript><p class="count">Turn on JavaScript to browse the games.</p></noscript>
  <input class="search" type="search" placeholder="Search games" aria-label="Search games">
  <div class="filters">
    <select class="sort" aria-label="Sort order"><option value="az">A to Z</option><option value="za">Z to A</option></select>
    ${dropdown("genres", "Genre")}
    ${dropdown("modes", "Player mode")}
    <button type="button" class="clear" hidden>Clear filters</button>
  </div>
  <p class="count" aria-live="polite"></p>
  <div class="f2p"></div>
  <button type="button" class="more" hidden>Show more</button>
  <script type="application/json" id="games">${games}</script>`;
  return layout({
    title: "Free to play games",
    description: "Every free game out now on the Epic Games Store.",
    head: '\n<script src="/free-games.js" defer></script>',
    content: `<div class="wrap all">
  <h1>Free to play</h1>
  <p class="intro">Every free game out now on the Epic Games Store. Some sell extras in the game.</p>
  ${games ? browser : '<p class="intro">The list isn\'t ready yet. Please check back soon.</p>'}
</div>`,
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
<p>The website and emails load pictures from Epic Games' servers, so Epic can see your IP address when they load.</p>
<h2>Light and dark mode</h2>
<p>If you switch, your choice is saved in your own browser and isn't sent to us.</p>
<h2>How long</h2>
<p>Until you unsubscribe, then it's deleted. Signups never confirmed are deleted after 7 days.</p>
</div>`,
  });
