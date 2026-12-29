import assert from "node:assert/strict";
import { test } from "node:test";
import * as s from "../src/subscribers.js";
import { fakeDatabase } from "./helpers.js";

const NOW = Date.UTC(2027, 0, 1);

function addConfirmed(db, count) {
  const insert = db.sqlite.prepare(
    "INSERT INTO subscribers VALUES (?, 'confirmed', ?, ?, ?, 0)",
  );
  for (let n = 0; n < count; n++) insert.run(`p${n}@example.com`, `token-${n}`, NOW, NOW);
}

test("addresses are tidied, and anything that could break an email is refused", () => {
  assert.equal(s.normaliseEmail("  Player@Example.COM "), "player@example.com");
  for (const bad of ["", "a", "a@b", "a b@c.de", "a@c.de\r\nBcc: x@y.z", "<a@c.de>", "a@c.de,b@c.de", "é@c.de"]) {
    assert.equal(s.normaliseEmail(bad), null, JSON.stringify(bad));
  }
});

test("a signup is pending until it is confirmed", async () => {
  const db = fakeDatabase();
  const first = await s.requestSignup(db, "a@example.com", NOW);
  assert.equal(first.kind, "confirm");
  assert.match(first.token, /^[0-9a-f]{64}$/);
  assert.equal((await s.findByToken(db, first.token, NOW)).status, "pending");
  assert.equal(await s.confirm(db, first.token, NOW), "confirmed");
  assert.equal(await s.confirm(db, first.token, NOW), "already");
});

test("asking again within the hour sends nothing", async () => {
  const db = fakeDatabase();
  const first = await s.requestSignup(db, "a@example.com", NOW);
  assert.equal((await s.requestSignup(db, "a@example.com", NOW + 60_000)).outcome, "quiet");
  const later = await s.requestSignup(db, "a@example.com", NOW + s.HOUR);
  assert.equal(later.token, first.token);
});

test("someone already signed up is told by email, not by the page", async () => {
  const db = fakeDatabase();
  const { token } = await s.requestSignup(db, "a@example.com", NOW);
  await s.confirm(db, token, NOW);
  assert.equal((await s.requestSignup(db, "a@example.com", NOW + s.HOUR)).kind, "already");
});

test("a failed email can be retried straight away", async () => {
  const db = fakeDatabase();
  await s.requestSignup(db, "a@example.com", NOW);
  await s.emailFailed(db, "a@example.com");
  assert.equal((await s.requestSignup(db, "a@example.com", NOW + 1000)).outcome, "send");
});

test("unconfirmed signups expire after 7 days and are deleted", async () => {
  const db = fakeDatabase();
  const { token } = await s.requestSignup(db, "a@example.com", NOW);
  const later = NOW + s.PENDING_LIFETIME;
  assert.equal(await s.findByToken(db, token, later), null);
  assert.equal(await s.confirm(db, token, later), "expired");
  await s.requestSignup(db, "b@example.com", later);
  assert.equal(db.sqlite.prepare("SELECT COUNT(*) AS n FROM subscribers").get().n, 1);
});

test("signups stop at 300, including someone who confirms late", async () => {
  const db = fakeDatabase();
  const { token } = await s.requestSignup(db, "late@example.com", NOW);
  addConfirmed(db, s.MAX_SUBSCRIBERS);
  assert.equal((await s.requestSignup(db, "new@example.com", NOW)).outcome, "full");
  assert.equal(await s.confirm(db, token, NOW), "full");
  assert.equal((await s.requestSignup(db, "p0@example.com", NOW)).kind, "already");
});

test("signup emails stop at the daily budget and start again the next day", async () => {
  const db = fakeDatabase();
  for (let n = 0; n < s.DAILY_SIGNUP_EMAILS; n++) await s.requestSignup(db, `p${n}@example.com`, NOW);
  assert.equal((await s.requestSignup(db, "one.more@example.com", NOW)).outcome, "busy");
  assert.equal((await s.requestSignup(db, "one.more@example.com", NOW + s.DAY)).outcome, "send");
});

test("unsubscribing deletes the person", async () => {
  const db = fakeDatabase();
  const { token } = await s.requestSignup(db, "a@example.com", NOW);
  await s.confirm(db, token, NOW);
  await s.unsubscribe(db, token);
  assert.equal(db.sqlite.prepare("SELECT COUNT(*) AS n FROM subscribers").get().n, 0);
});
