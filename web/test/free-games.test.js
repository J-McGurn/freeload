import assert from "node:assert/strict";
import { test } from "node:test";
import { handle } from "../src/app.js";
import { fakeDatabase } from "./helpers.js";

const ORIGIN = "https://get.example.workers.dev";

const game = (n, more = {}) => ({
  title: `Game ${n}`,
  url: `https://store.epicgames.com/en-GB/p/game-${n}`,
  image: `https://cdn1.epicgames.com/game-${n}.jpg`,
  genres: ["Action"],
  modes: ["Co-op"],
  ...more,
});

function setup() {
  const env = { DB: fakeDatabase(), API_KEY: "test-key", TURNSTILE_SITE_KEY: "site-key" };
  const deps = { now: () => Date.UTC(2027, 0, 1) };
  const request = (path, init) => handle(new Request(ORIGIN + path, init), env, deps);
  const page = async (path) => (await request(path)).text();
  const send = async (games) =>
    (await request("/api/free-games", {
      method: "POST",
      headers: { Authorization: "Bearer test-key" },
      body: JSON.stringify({ games }),
    })).status;
  return { env, request, page, send };
}

const listIn = (html) => JSON.parse(html.match(/<script type="application\/json" id="games">(.*?)<\/script>/s)[1]);

test("before the first run there is no section, and See all says so", async () => {
  const app = setup();
  assert.doesNotMatch(await app.page("/"), /id="play"/);
  assert.match(await app.page("/free-to-play"), /isn't ready yet/);
});

test("the homepage shows the first twelve and See all carries the lot", async () => {
  const app = setup();
  assert.equal(await app.send(Array.from({ length: 30 }, (_, n) => game(n + 1))), 200);
  const home = await app.page("/");
  assert.match(home, /See all 30 games/);
  assert.match(home, /game-12\.jpg\?resize=1&amp;w=480/);
  assert.doesNotMatch(home, />Game 13</);
  const all = await app.page("/free-to-play");
  assert.equal(listIn(all).length, 30);
  assert.match(all, /<script src="\/free-games\.js" defer>/);
  assert.match(all, /<a href="\/free-to-play">Free to play<\/a>/);
});

test("store text cannot break out of the page, and bad links are dropped", async () => {
  const app = setup();
  const nasty = game(1, { title: "</script><img src=x>", image: "http://example.com/a.jpg" });
  await app.send([nasty, game(2, { url: "javascript:alert(1)" })]);
  const all = await app.page("/free-to-play");
  assert.doesNotMatch(all, /<img src=x>|javascript:|example\.com/);
  const [only, ...rest] = listIn(all);
  assert.equal(only.title, "</script><img src=x>");
  assert.equal(only.image, null);
  assert.equal(rest.length, 0);
  assert.doesNotMatch(await app.page("/"), /<img src=x>/);
});

test("an empty or unusable list is refused and the last one is kept", async () => {
  const app = setup();
  await app.send([game(1)]);
  assert.equal(await app.send([]), 400);
  assert.equal(await app.send([{ title: "No link" }]), 400);
  assert.match(await app.page("/"), /See all 1 games/);
});

test("the pages still work if the database has no table for the list yet", async (t) => {
  t.mock.method(console, "error", () => {});
  const app = setup();
  app.env.DB.sqlite.exec("DROP TABLE free_games");
  assert.equal((await app.request("/")).status, 200);
  assert.equal((await app.request("/free-to-play")).status, 200);
});
