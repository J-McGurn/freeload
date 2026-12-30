// The private interface used by the daily GitHub run.
import * as delivery from "./delivery.js";
import { MAX_FREE_GAMES, saveFreeGames } from "./free-games.js";

const json = (body, status = 200) => Response.json(body, { status, headers: { "Cache-Control": "no-store" } });

// Compares digests, so the time taken says nothing about the key.
async function sameSecret(given, expected) {
  const digest = async (value) =>
    new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value)));
  const [a, b] = await Promise.all([digest(given), digest(expected)]);
  return a.reduce((diff, byte, i) => diff | (byte ^ b[i]), 0) === 0;
}

const isText = (value, max) => typeof value === "string" && value.length > 0 && value.length <= max;
const isList = (value, check) => Array.isArray(value) && value.length <= 50 && value.every(check);

export async function api(request, env, now) {
  const given = request.headers.get("Authorization") ?? "";
  if (!env.API_KEY || !(await sameSecret(given, `Bearer ${env.API_KEY}`))) {
    return json({ error: "not allowed" }, 401);
  }
  if (request.method !== "POST") return json({ error: "use POST" }, 405);
  const body = await request.json().catch(() => null);
  const path = new URL(request.url).pathname;
  const key = (value) => isText(value, 200);

  if (path === "/api/pending" && isList(body?.offers, key)) {
    return json(await delivery.pending(env.DB, body.offers));
  }
  if (path === "/api/sent" && isText(body?.token, 64) && isList(body?.offers, key)) {
    await delivery.record(env.DB, body.token, body.offers, now);
    return json({ ok: true });
  }
  if (
    path === "/api/latest" &&
    isList(body?.offers, (o) => key(o?.key) && isText(o?.ends, 40)) &&
    isText(body.subject, 300) && isText(body.html, 200000) && isText(body.text, 100000)
  ) {
    await delivery.saveLatest(env.DB, body);
    return json({ ok: true });
  }
  if (path === "/api/upcoming" && isList(body?.games, (g) => key(g?.title) && isText(g?.starts, 40))) {
    await delivery.saveUpcoming(env.DB, body.games);
    return json({ ok: true });
  }
  if (
    path === "/api/free-games" &&
    Array.isArray(body?.games) && body.games.length <= MAX_FREE_GAMES &&
    (await saveFreeGames(env.DB, body.games))
  ) {
    return json({ ok: true });
  }
  return json({ error: "bad request" }, 400);
}
