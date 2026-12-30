// Routing. Kept apart from worker.js so it can be tested without Cloudflare.
import { api } from "./api.js";
import * as delivery from "./delivery.js";
import { allFreeGames, topFreeGames } from "./free-games.js";
import { freePage, homePage, privacyPage } from "./home.js";
import { buildMessage, renderSignupEmail } from "./email.js";
import * as pages from "./pages.js";
import * as subscribers from "./subscribers.js";

const HEADERS = {
  "Content-Type": "text/html; charset=utf-8",
  "Cache-Control": "no-store",
  "Referrer-Policy": "no-referrer",
  "X-Content-Type-Options": "nosniff",
  "Content-Security-Policy":
    "default-src 'none'; style-src 'unsafe-inline'; " +
    // Game artwork comes from Epic's servers.
    "img-src 'self' https://*.epicgames.com https://*.unrealengine.com; " +
    "script-src 'self' https://challenges.cloudflare.com; frame-src https://challenges.cloudflare.com; " +
    "form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
};

const html = (body, status = 200) => new Response(body, { status, headers: HEADERS });

async function deliver(env, deps, origin, to, content) {
  const logo = await env.ASSETS.fetch(new Request(`${origin}/logo.png`));
  await deps.send({
    to,
    message: buildMessage({
      ...content,
      from: env.GMAIL_USER,
      to,
      logo: new Uint8Array(await logo.arrayBuffer()),
    }),
  });
}

// A failed welcome must not spoil the confirmation: the daily run catches up.
async function welcome(env, deps, origin, token) {
  try {
    const person = await subscribers.findByToken(env.DB, token, deps.now());
    const unsubscribeUrl = `${origin}/unsubscribe?token=${token}`;
    const content = await delivery.welcomeFor(env.DB, unsubscribeUrl, deps.now());
    if (!person || !content) return;
    await deliver(env, deps, origin, person.email, { ...content, unsubscribeUrl });
    await delivery.record(env.DB, token, content.keys, deps.now());
  } catch (error) {
    console.error("Welcome email failed:", error.message);
  }
}

async function home(env, now, { error, status } = {}) {
  const [full, games, upcoming, play] = await Promise.all([
    subscribers.isFull(env.DB),
    delivery.freeNow(env.DB, now),
    delivery.comingSoon(env.DB, now),
    topFreeGames(env.DB),
  ]);
  return html(homePage({ siteKey: env.TURNSTILE_SITE_KEY, error, full, games, upcoming, play }), status);
}

async function signup(request, env, deps, origin) {
  const form = await request.formData();
  const retry = (error) => home(env, deps.now(), { error, status: 400 });

  const email = subscribers.normaliseEmail(form.get("email"));
  if (!email) return retry("That doesn't look like an email address.");
  if (!(await deps.passedBotCheck(env.TURNSTILE_SECRET, form.get("cf-turnstile-response")))) {
    return retry("The bot check didn't pass. Please try again.");
  }

  const result = await subscribers.requestSignup(env.DB, email, deps.now());
  if (result.outcome === "full") return html(pages.fullPage());
  if (result.outcome === "busy") {
    return html(pages.problemPage("We've had a lot of signups today. Please try again tomorrow."), 503);
  }
  if (result.outcome === "send") {
    try {
      await deliver(env, deps, origin, email, renderSignupEmail(result.kind, origin, result.token));
    } catch (error) {
      console.error("Signup email failed:", error.message);
      await subscribers.emailFailed(env.DB, email);
      return html(pages.problemPage("We couldn't send your email. Please try again shortly."), 502);
    }
  }
  return html(pages.checkEmailPage(email));
}

async function route(request, env, deps) {
  const url = new URL(request.url);
  const token = url.searchParams.get("token");
  const key = `${request.method === "HEAD" ? "GET" : request.method} ${url.pathname}`;

  if (url.pathname.startsWith("/api/")) return api(request, env, deps.now());

  switch (key) {
    case "GET /":
      return home(env, deps.now());
    case "GET /free-to-play":
      return html(freePage({ games: await allFreeGames(env.DB) }));
    case "POST /signup":
      return signup(request, env, deps, url.origin);
    case "GET /privacy":
      return html(privacyPage());
    // Opening a link only shows a button: mail scanners open links by themselves.
    case "GET /confirm": {
      const person = await subscribers.findByToken(env.DB, token, deps.now());
      return person ? html(pages.confirmPage(person.email, token)) : html(pages.expiredPage(), 404);
    }
    case "POST /confirm": {
      const outcome = await subscribers.confirm(env.DB, token, deps.now());
      if (outcome === "expired") return html(pages.expiredPage(), 404);
      if (outcome === "full") return html(pages.fullPage());
      if (outcome === "confirmed") await welcome(env, deps, url.origin, token);
      return html(pages.signedUpPage());
    }
    case "GET /unsubscribe": {
      const person = await subscribers.findByToken(env.DB, token, deps.now());
      return person ? html(pages.unsubscribePage(person.email, token)) : html(pages.unsubscribedPage());
    }
    // Also what a mail app's own unsubscribe button calls.
    case "POST /unsubscribe":
      await subscribers.unsubscribe(env.DB, token);
      return html(pages.unsubscribedPage());
    default:
      return html(pages.problemPage("There's no page at that address."), 404);
  }
}

export async function handle(request, env, deps) {
  try {
    return await route(request, env, deps);
  } catch (error) {
    console.error("Request failed:", error.message);
    return html(pages.problemPage("Please try again shortly."), 500);
  }
}
