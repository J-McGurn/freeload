// What every page shares: the stylesheet, the navbar and the footer.
export const CONTACT = "freeload.alerts@gmail.com";

export function escapeHtml(value) {
  const entities = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  return String(value).replace(/[&<>"']/g, (c) => entities[c]);
}

const STYLE = `
  :root { color-scheme: dark; --gold: #ffd23f; --bg: #12121a; --text: #e8e8ee; --head: #fff; --soft: #c3c6d1; --muted: #9a9aa6; --accent: #ffd23f; --line: #23233a; --card: #171724; --card-line: #2c2c40; --panel: #262633; --panel-line: #44445a; --field: #12121a; --field-line: #4a4a62; --quiet-line: #3a3a52; --ends: #fbbf24; --was: #8b8fa3; }
  :root[data-theme=light] { color-scheme: light; --gold: #eab000; --bg: #ffffff; --text: #23232e; --head: #14141c; --soft: #44455a; --muted: #5f6072; --accent: #1f2a44; --line: #e3e3ea; --card: #f5f5f8; --card-line: #e3e3ea; --panel: #ececf1; --panel-line: #d2d2dc; --field: #ffffff; --field-line: #b9b9c8; --quiet-line: #c5c5d2; --ends: #8a5300; --was: #6b6d80; }
  * { box-sizing: border-box; }
  [hidden] { display: none !important; }
  body { margin: 0; background: var(--bg); color: var(--text); font: 16px/1.55 'Segoe UI', Helvetica, Arial, sans-serif; }
  @media (prefers-reduced-motion: no-preference) { html { scroll-behavior: smooth; } }
  .wrap { max-width: 920px; margin: 0 auto; padding: 0 24px; }
  a { color: var(--gold); }

  .bar { position: sticky; top: 0; z-index: 10; background: color-mix(in srgb, var(--bg) 85%, transparent); -webkit-backdrop-filter: blur(12px); backdrop-filter: blur(12px); border-bottom: 1px solid var(--line); }
  nav.wrap { display: flex; align-items: center; gap: 16px; padding-top: 10px; padding-bottom: 10px; }
  .brand { display: flex; align-items: center; gap: 8px; margin-right: auto; font: 700 26px/1 'Arial Rounded MT Bold', 'Trebuchet MS', sans-serif; color: var(--gold); text-decoration: none; }
  .brand img { width: 46px; height: 46px; }
  .links { display: flex; gap: 4px; font-size: 15px; }
  .links a { padding: 10px 14px; border-radius: 9px; color: var(--soft); font-weight: 600; text-decoration: none; white-space: nowrap; }
  .links a:hover { background: var(--panel); color: var(--head); }
  .actions { display: flex; align-items: center; gap: 10px; }
  .subscribe { padding: 10px 20px; border-radius: 10px; background: #ffd23f; color: #1f2a44; font-size: 15px; font-weight: 800; text-decoration: none; white-space: nowrap; }
  .subscribe:hover { background: #ffdc66; }
  /* Shown only once theme.js is running, so it is never a dead button. */
  .theme { display: none; width: 43px; height: 43px; padding: 0; align-items: center; justify-content: center; border: 1px solid var(--quiet-line); border-radius: 9px; background: transparent; color: var(--text); }
  .theme:hover { background: var(--panel); }
  :root[data-theme] .theme { display: inline-flex; }
  .theme .moon, :root[data-theme=light] .theme .sun { display: none; }
  :root[data-theme=light] .theme .moon { display: block; }
  nav a:focus-visible, nav button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  /* Where the Subscribe button lands. */
  #signup { scroll-margin-top: 150px; }
  .signup:target, .signup:has(:target) { border-color: var(--accent); box-shadow: 0 0 0 3px color-mix(in srgb, var(--accent) 35%, transparent); }

  header { text-align: center; }
  header.wrap { padding-top: 36px; padding-bottom: 36px; }
  header img { width: 128px; height: 128px; }
  .tag { color: var(--muted); font-size: 15px; }
  h1 { margin: 20px 0 10px; font-size: 36px; line-height: 1.2; color: var(--head); }
  .lead { margin: 0 auto 22px; max-width: 480px; color: var(--soft); }

  .signup { max-width: 680px; margin: 0 auto; padding: 22px 22px 16px; border: 1px solid var(--panel-line); border-radius: 16px; background: var(--panel); }
  .row { display: flex; gap: 10px; }
  input[type=email] { flex: 1; min-width: 0; padding: 13px 14px; border: 1px solid var(--field-line); border-radius: 10px; background: var(--field); color: var(--head); font: inherit; }
  button, .button { display: block; padding: 13px 28px; border: 0; border-radius: 10px; background: #ffd23f; color: #1f2a44; font: 800 16px 'Segoe UI', Helvetica, Arial, sans-serif; text-align: center; text-decoration: none; white-space: nowrap; cursor: pointer; }
  .cf-turnstile { margin-top: 10px; }
  .cf-turnstile:empty { margin: 0; }
  .muted { margin: 12px 0 0; color: var(--muted); font-size: 13px; }
  .error { margin: 0 0 12px; font-weight: 700; }

  section { padding: 40px 0; border-top: 1px solid var(--line); scroll-margin-top: 70px; }
  h2 { margin: 0 0 20px; font-size: 23px; color: var(--head); text-align: center; }
  h3 { margin: 0 0 6px; font-size: 17px; color: var(--head); }

  .games { display: flex; flex-wrap: wrap; justify-content: center; gap: 20px; }
  .card { flex: 1 1 300px; max-width: 420px; display: flex; flex-direction: column; border: 1px solid var(--card-line); border-radius: 14px; overflow: hidden; background: var(--card); }
  .art { display: block; width: 100%; aspect-ratio: 16 / 9; object-fit: cover; background: #1f2a44; }
  .art.portrait { object-fit: contain; }
  .body { flex: 1; padding: 16px 18px 18px; display: flex; flex-direction: column; align-items: flex-start; gap: 8px; }
  .body h3 { margin: 0; }
  .free { background: #1f2a44; color: #ffd23f; font-weight: 800; letter-spacing: 1px; border-radius: 6px; padding: 3px 10px; font-size: 14px; }
  .groups { display: flex; flex-wrap: wrap; justify-content: center; gap: 32px 20px; }
  .group { flex: 1 1 300px; max-width: 420px; display: flex; flex-direction: column; }
  .group.many { flex-basis: 100%; max-width: none; }
  .group .games { flex: 1; }
  .was { margin-left: 8px; color: var(--was); }
  .ends { color: var(--ends); font-size: 13px; }
  .body .button { align-self: stretch; margin-top: auto; white-space: normal; }
  .none { margin: 0; text-align: center; color: var(--soft); }

  .intro { margin: -12px 0 22px; text-align: center; color: var(--muted); font-size: 14px; }
  .f2p { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
  .f2p a { display: flex; flex-direction: column; border: 1px solid var(--card-line); border-radius: 12px; overflow: hidden; background: var(--card); color: var(--head); text-decoration: none; }
  .f2p a:hover { border-color: #ffd23f; }
  .f2p img { width: 100%; aspect-ratio: 16 / 9; object-fit: cover; background: #1f2a44; }
  .f2p span { padding: 10px 12px; font-weight: 600; font-size: 14px; overflow-wrap: anywhere; }
  .see-all { max-width: 340px; margin: 22px auto 0; }

  .wrap.all { padding-top: 32px; padding-bottom: 48px; }
  .all h1 { margin: 0 0 6px; text-align: center; }
  .all .intro { margin: 0 0 20px; }
  .search { width: 100%; padding: 13px 14px; border: 1px solid var(--field-line); border-radius: 10px; background: var(--field); color: var(--head); font: inherit; }
  .filters { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 12px; }
  .drop { position: relative; border: 0; padding: 0; }
  .drop summary, .sort { display: block; padding: 10px 14px; border: 1px solid var(--quiet-line); border-radius: 10px; background: var(--bg); color: var(--head); font: 600 14px 'Segoe UI', Helvetica, Arial, sans-serif; list-style: none; cursor: pointer; }
  .drop summary::-webkit-details-marker { display: none; }
  .drop summary::after { content: " \\25BE"; color: var(--muted); }
  .drop[open] summary, .drop.on summary { border-color: #ffd23f; }
  .panel { position: absolute; top: calc(100% + 6px); left: 0; z-index: 5; width: 260px; padding: 10px; border: 1px solid var(--panel-line); border-radius: 12px; background: var(--panel); box-shadow: 0 10px 30px rgba(0, 0, 0, .35); }
  .panel .search { padding: 8px 10px; margin-bottom: 6px; font-size: 14px; }
  .options { max-height: 260px; overflow-y: auto; }
  .options label { display: flex; align-items: center; gap: 10px; padding: 7px 6px; border-radius: 7px; font-size: 14px; cursor: pointer; }
  .options label:hover { background: var(--bg); }
  .options input { width: 16px; height: 16px; accent-color: #ffd23f; }
  .options small { margin-left: auto; color: var(--muted); }
  .clear { padding: 10px 6px; background: transparent; color: var(--gold); font-size: 14px; font-weight: 600; }
  .count { margin: 18px 0 12px; color: var(--muted); font-size: 14px; }
  .more { margin: 24px auto 0; }

  .steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 20px; }
  .step { padding: 20px; border-radius: 14px; background: var(--card); }
  .step b { display: inline-flex; width: 30px; height: 30px; align-items: center; justify-content: center; margin-bottom: 10px; border-radius: 50%; background: #ffd23f; color: #1f2a44; }
  .step p { margin: 0; color: var(--soft); font-size: 15px; }

  .faq { max-width: 620px; }
  details { border-bottom: 1px solid var(--line); padding: 12px 0; }
  summary { cursor: pointer; font-weight: 600; color: var(--head); }
  details p { margin: 8px 0 0; color: var(--soft); }

  .note { max-width: 620px; padding-top: 4px; padding-bottom: 48px; }
  .note h1 { margin-top: 32px; }
  .note h2 { margin: 22px 0 4px; font-size: 16px; color: var(--accent); text-align: left; }
  .note p { margin: 0; }
  .note .muted { margin: 0; }

  .simple { max-width: 460px; margin: 0 auto; padding: 40px 24px 64px; display: flex; flex-direction: column; align-items: center; text-align: center; }
  .simple img { width: 112px; height: 112px; }
  .simple h1 { margin: 28px 0 8px; font-size: 24px; line-height: 1.25; }
  .simple p { margin: 0 0 14px; }
  .simple form { width: 100%; max-width: 340px; display: flex; flex-direction: column; gap: 10px; margin-bottom: 14px; }
  .simple button, .simple .button { width: 100%; max-width: 340px; }
  .simple .quiet { background: transparent; color: var(--text); border: 1px solid var(--quiet-line); font-weight: 600; }

  footer { border-top: 1px solid var(--line); padding: 28px 0 40px; text-align: center; font-size: 13px; color: var(--muted); }
  footer p { margin: 0 0 6px; }

  @media (max-width: 520px) {
    h1 { font-size: 28px; }
    nav.wrap { flex-wrap: wrap; gap: 8px; padding: 8px 14px; }
    .brand { font-size: 22px; }
    .brand img { width: 40px; height: 40px; }
    .actions { gap: 8px; }
    .theme { width: 40px; height: 40px; }
    .subscribe { padding: 9px 14px; }
    .f2p { grid-template-columns: repeat(2, 1fr); gap: 10px; }
    .filters { position: relative; }
    .drop { position: static; }
    .panel { width: 100%; }
    /* The section links get a row of their own. */
    .links { order: 1; width: 100%; justify-content: space-around; font-size: 13px; }
    .links a { padding: 7px 6px; }
    section { scroll-margin-top: 100px; }
    #signup { scroll-margin-top: 160px; }
    .signup { padding: 16px 16px 14px; }
    .row { flex-direction: column; }
    input[type=email] { flex: none; width: 100%; }
  }
`;

const icon = (name, shape) =>
  `<svg class="${name}" aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${shape}</svg>`;
const SUN = icon("sun", '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>');
const MOON = icon("moon", '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>');

// Section links work from any page. Only the homepage knows whether "Free now"
// has anything to point at.
export function layout({ title, description, content, home = false, hasNow = true, head = "" }) {
  const to = (id) => `${home ? "" : "/"}#${id}`;
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
${description ? `<meta name="description" content="${description}">\n` : ""}<title>${title} | Freeload</title>
<link rel="icon" href="/logo.png">
<style>${STYLE}</style>
<script src="/theme.js"></script>${head}
</head>
<body>
<div class="bar">
  <nav class="wrap top">
    <a class="brand" href="/"><img src="/logo.png" alt="">freeload</a>
    <div class="links">
      ${hasNow ? `<a href="${to("now")}">Free now</a>` : ""}
      <a href="/free-to-play">Free to play</a>
      <a href="${to("how")}">How it works</a>
      <a href="${to("faq")}">FAQs</a>
    </div>
    <div class="actions">
      <a class="subscribe" href="${to("signup")}">Subscribe</a>
      <button class="theme" type="button" aria-label="Switch colour mode">${SUN}${MOON}</button>
    </div>
  </nav>
</div>
<main>
${content}
</main>
<footer>
  <div class="wrap">
    <p><a href="/privacy">Privacy note</a> · <a href="mailto:${CONTACT}">Contact</a></p>
    <p>An independent project, not affiliated with or endorsed by Epic Games.</p>
  </div>
</footer>
</body>
</html>`;
}
