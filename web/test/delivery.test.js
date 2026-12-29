import assert from "node:assert/strict";
import { test } from "node:test";
import { handle } from "../src/app.js";
import { fakeDatabase } from "./helpers.js";

const ORIGIN = "https://get.example.workers.dev";
const NOW = Date.UTC(2027, 0, 1);
const GAME = { key: "Epic:1:2026-12-31", ends: "2027-01-07T16:00:00+00:00" };
const LATEST = {
  offers: [GAME],
  subject: "Welcome to Freeload",
  html: '<a href="__UNSUBSCRIBE_URL__">Unsubscribe</a>',
  text: "Unsubscribe: __UNSUBSCRIBE_URL__",
};

function setup({ sendFails = false } = {}) {
  const sent = [];
  const env = {
    DB: fakeDatabase(),
    ASSETS: { fetch: async () => new Response(new Uint8Array([137, 80, 78, 71])) },
    GMAIL_USER: "sender@example.com",
    API_KEY: "test-key",
  };
  const state = { now: NOW, sendFails };
  const deps = {
    now: () => state.now,
    passedBotCheck: async () => true,
    send: async (mail) => {
      if (state.sendFails) throw new Error("Sign in: SMTP code 535");
      sent.push(mail);
    },
  };
  const request = (path, init) => handle(new Request(ORIGIN + path, init), env, deps);
  const api = async (path, body, key = "test-key") => {
    const response = await request(path, {
      method: "POST",
      headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    return { status: response.status, ...(await response.json()) };
  };
  /** Signs someone up and presses the confirm button. */
  const join = async (email) => {
    await request("/signup", { method: "POST", body: new URLSearchParams({ email }) });
    const { token } = env.DB.sqlite.prepare("SELECT token FROM subscribers WHERE email = ?").get(email);
    sent.length = 0;
    await request(`/confirm?token=${token}`, { method: "POST" });
    return token;
  };
  return { env, sent, state, request, api, join };
}

test("the sending interface needs the right key", async () => {
  const app = setup();
  assert.equal((await app.api("/api/pending", { offers: [] }, "wrong")).status, 401);
  app.env.API_KEY = "";
  assert.equal((await app.api("/api/pending", { offers: [] }, "")).status, 401);
});

test("each person gets each promotion once", async () => {
  const app = setup();
  const token = await app.join("a@example.com");
  await app.join("b@example.com");
  const before = await app.api("/api/pending", { offers: [GAME.key] });
  assert.equal(before.recipients.length, 2);
  assert.equal(before.places_left, 298);
  await app.api("/api/sent", { token, offers: [GAME.key] });
  await app.api("/api/sent", { token, offers: [GAME.key] });
  const after = await app.api("/api/pending", { offers: [GAME.key, "Epic:2:2027-01-07"] });
  assert.deepEqual(after.recipients.map((r) => [r.email, r.offers.length]), [
    ["a@example.com", 1],
    ["b@example.com", 2],
  ]);
});

test("confirming sends the welcome email once, and counts the game as sent", async () => {
  const app = setup();
  assert.equal((await app.api("/api/latest", LATEST)).status, 200);
  const token = await app.join("a@example.com");
  assert.equal(app.sent.length, 1);
  assert.match(app.sent[0].message, new RegExp(`List-Unsubscribe: <${ORIGIN}/unsubscribe\\?token=${token}>`));
  await app.request(`/confirm?token=${token}`, { method: "POST" });
  assert.equal(app.sent.length, 1);
  assert.deepEqual((await app.api("/api/pending", { offers: [GAME.key] })).recipients, []);
});

test("no welcome is sent once the game has ended", async () => {
  const app = setup();
  await app.api("/api/latest", LATEST);
  app.state.now = Date.parse(GAME.ends);
  await app.join("a@example.com");
  assert.equal(app.sent.length, 0);
});

test("a failed welcome still confirms, and the daily run catches up", async (t) => {
  t.mock.method(console, "error", () => {});
  const app = setup();
  await app.api("/api/latest", LATEST);
  await app.request("/signup", { method: "POST", body: new URLSearchParams({ email: "a@example.com" }) });
  const { token } = app.env.DB.sqlite.prepare("SELECT token FROM subscribers").get();
  app.state.sendFails = true;
  const page = await app.request(`/confirm?token=${token}`, { method: "POST" });
  assert.equal(page.status, 200);
  assert.equal((await app.api("/api/pending", { offers: [GAME.key] })).recipients.length, 1);
});

test("unsubscribing also forgets what was sent", async () => {
  const app = setup();
  const token = await app.join("a@example.com");
  await app.api("/api/sent", { token, offers: [GAME.key] });
  await app.request(`/unsubscribe?token=${token}`, { method: "POST" });
  await app.api("/api/sent", { token, offers: [GAME.key] });
  assert.equal(app.env.DB.sqlite.prepare("SELECT COUNT(*) AS n FROM deliveries").get().n, 0);
});
