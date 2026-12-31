import assert from "node:assert/strict";
import { test } from "node:test";
import { handle } from "../src/app.js";
import { converse } from "../src/smtp.js";
import { passedBotCheck } from "../src/turnstile.js";
import { fakeDatabase } from "./helpers.js";

const ORIGIN = "https://get.example.workers.dev";

function setup({ human = true, sendFails = false } = {}) {
  const sent = [];
  const env = {
    DB: fakeDatabase(),
    ASSETS: { fetch: async () => new Response(new Uint8Array([137, 80, 78, 71])) },
    GMAIL_USER: "sender@example.com",
    TURNSTILE_SITE_KEY: "site-key",
  };
  const deps = {
    now: () => Date.UTC(2027, 0, 1),
    passedBotCheck: async () => human,
    send: async (mail) => {
      if (sendFails) throw new Error("Sign in: SMTP code 535");
      sent.push(mail);
    },
  };
  const call = async (path, { method = "GET", form } = {}) => {
    const request = new Request(ORIGIN + path, { method, body: form && new URLSearchParams(form) });
    const response = await handle(request, env, deps);
    return { status: response.status, headers: response.headers, body: await response.text() };
  };
  const signUp = (email = "a@example.com") => call("/signup", { method: "POST", form: { email } });
  const people = () => env.DB.sqlite.prepare("SELECT status, token FROM subscribers").all();
  return { env, sent, call, signUp, people };
}

/** The decoded text and HTML parts of a sent message. */
function bodies(message) {
  return [...message.matchAll(/charset=utf-8\r\nContent-Transfer-Encoding: base64\r\n\r\n([A-Za-z0-9+/=\r\n]+?)\r\n--/g)]
    .map((match) => Buffer.from(match[1], "base64").toString("utf8"));
}

test("signing up, confirming and unsubscribing", async () => {
  const app = setup();
  assert.match((await app.signUp(" A@Example.com ")).body, /Check your email/);
  const [{ token }] = app.people();

  const [mail] = app.sent;
  assert.equal(mail.to, "a@example.com");
  assert.match(mail.message, /^From: Freeload <sender@example\.com>\r\nTo: <a@example\.com>\r\n/);
  assert.match(mail.message, /Content-ID: <freeload-logo>/);
  const [text, html] = bodies(mail.message);
  assert.ok(text.includes(`${ORIGIN}/confirm?token=${token}`));
  assert.ok(html.includes(`${ORIGIN}/confirm?token=${token}`));

  assert.match((await app.call(`/confirm?token=${token}`)).body, /One last tap/);
  assert.equal(app.people()[0].status, "pending", "opening the link must not confirm");
  assert.match((await app.call(`/confirm?token=${token}`, { method: "POST" })).body, /You&#39;re in|You're in/);
  assert.equal(app.people()[0].status, "confirmed");

  assert.match((await app.call(`/unsubscribe?token=${token}`)).body, /Stop the alerts/);
  assert.equal(app.people().length, 1, "opening the link must not unsubscribe");
  await app.call(`/unsubscribe?token=${token}`, { method: "POST", form: { "List-Unsubscribe": "One-Click" } });
  assert.equal(app.people().length, 0);
});

test("the bot check and a bad address stop anything being stored or sent", async () => {
  const robot = setup({ human: false });
  assert.equal((await robot.signUp()).status, 400);
  const typo = setup();
  assert.equal((await typo.signUp("not an address")).status, 400);
  for (const app of [robot, typo]) assert.equal(app.people().length + app.sent.length, 0);
});

test("a new and an existing address see exactly the same page", async () => {
  const app = setup();
  const fresh = await app.signUp();
  const again = await app.signUp();
  assert.equal(again.body, fresh.body);
  assert.equal(app.sent.length, 1);
});

test("a failed send says so, and never echoes the address into the log", async (t) => {
  const log = t.mock.method(console, "error", () => {});
  const app = setup({ sendFails: true });
  const result = await app.signUp();
  assert.equal(result.status, 502);
  assert.doesNotMatch(log.mock.calls[0].arguments.join(" "), /example\.com/);
});

test("pages carry protective headers, and unknown links are handled", async () => {
  const app = setup();
  const home = await app.call("/");
  assert.match(home.body, /data-sitekey="site-key"/);
  assert.equal(home.headers.get("Referrer-Policy"), "no-referrer");
  assert.match(home.headers.get("Content-Security-Policy"), /frame-ancestors 'none'/);
  assert.equal((await app.call("/confirm?token=nonsense")).status, 404);
  assert.equal((await app.call("/nowhere")).status, 404);
  const privacy = (await app.call("/privacy")).body;
  assert.doesNotMatch(privacy, /Your choices/);
});

test("every page has the navbar, so there is always a way back", async () => {
  const app = setup();
  await app.signUp();
  const [{ token }] = app.people();
  const pages = [
    await app.signUp("b@example.com"),
    await app.call("/privacy"),
    await app.call(`/confirm?token=${token}`),
    await app.call(`/confirm?token=${token}`, { method: "POST" }),
    await app.call(`/unsubscribe?token=${token}`),
    await app.call(`/unsubscribe?token=${token}`, { method: "POST" }),
    await app.call("/confirm?token=nonsense"),
    await app.call("/nowhere"),
  ];
  for (const { body } of pages) {
    assert.match(body, /<a class="brand" href="\/">/);
    assert.match(body, /href="\/#faq"/);
    assert.match(body, /<a class="subscribe" href="\/#signup">Subscribe</);
    assert.match(body, /<script src="\/theme\.js"><\/script>/);
    assert.match(body, /<button class="theme" type="button"/);
  }
  const home = await app.call("/");
  assert.match(home.body, /<meta name="google-site-verification" content="[\w-]+" \/>[\s\S]*<\/head>/);
  assert.match(home.body, /<a class="subscribe" href="#signup">/);
  assert.match(home.body, /<input [^>]*id="signup"/);
  const policy = home.headers.get("Content-Security-Policy");
  assert.match(policy, /script-src 'self' /);
});

function fakeSmtp(rejectAt) {
  const sent = [];
  let push;
  const say = (line) => push.enqueue(new TextEncoder().encode(line));
  const readable = new ReadableStream({ start(c) { push = c; say("220 ready\r\n"); } });
  const writable = new WritableStream({
    write(chunk) {
      const line = new TextDecoder().decode(chunk);
      sent.push(line);
      if (rejectAt && line.startsWith(rejectAt)) say("550 no such person a@example.com\r\n");
      else if (line.startsWith("EHLO")) say("250-hello\r\n250 OK\r\n");
      else if (line.startsWith("AUTH")) say("235 accepted\r\n");
      else if (line.startsWith("DATA")) say("354 go\r\n");
      else if (!line.startsWith("QUIT")) say("250 OK\r\n");
    },
  });
  return { socket: { readable, writable }, sent };
}

const DETAILS = { username: "s@example.com", password: "pw", to: "a@example.com", message: "Subject: x\r\n\r\nhi" };

test("the SMTP conversation runs in order", async () => {
  const smtp = fakeSmtp();
  await converse(smtp.socket, DETAILS);
  assert.deepEqual(smtp.sent.map((line) => line.split(/[ :\r]/)[0]), [
    "EHLO", "AUTH", "MAIL", "RCPT", "DATA", "Subject", "QUIT",
  ]);
});

test("an SMTP refusal reports the code without the server's words", async () => {
  await assert.rejects(converse(fakeSmtp("RCPT").socket, DETAILS), { message: "Recipient: SMTP code 550" });
});

test("the bot check fails closed", async () => {
  const yes = async () => Response.json({ success: true });
  assert.equal(await passedBotCheck("secret", "response", yes), true);
  assert.equal(await passedBotCheck("", "response", yes), false);
  assert.equal(await passedBotCheck("secret", null, yes), false);
  assert.equal(await passedBotCheck("secret", "response", async () => { throw new Error("down"); }), false);
});

test("the homepage shows upcoming games beside the current ones", async () => {
  const app = setup();
  app.env.API_KEY = "test-key";
  const post = async (path, body) => {
    const request = new Request(ORIGIN + path, {
      method: "POST",
      headers: { Authorization: "Bearer test-key" },
      body: JSON.stringify(body),
    });
    return (await handle(request, app.env, { now: () => Date.UTC(2027, 0, 1) })).status;
  };
  const current = { key: "k", title: "Out Now", ends: "2027-01-02T16:00:00+00:00", ends_text: "Saturday" };
  const next = {
    title: "Next <One>",
    starts: "2027-01-02T16:00:00+00:00",
    starts_text: "Saturday at 16:00",
    store: "Epic Games",
    claim_url: "https://store.example/p/next",
  };
  const started = { title: "Already Begun", starts: "2026-12-31T16:00:00+00:00" };
  assert.equal(await post("/api/latest", { offers: [current], subject: "s", html: "h", text: "t" }), 200);
  assert.equal((await app.call("/")).body.includes("COMING SOON"), false);
  assert.equal(await post("/api/upcoming", { games: [next, started] }), 200);

  const { body } = await app.call("/");
  assert.ok(body.indexOf("<h2>Free now</h2>") < body.indexOf("Out Now"));
  assert.ok(body.indexOf("Out Now") < body.indexOf("<h2>Coming soon</h2>"));
  assert.ok(body.indexOf("Out Now") < body.indexOf("Next &lt;One&gt;"));
  assert.match(body, /<span class="free">COMING SOON<\/span>/);
  assert.match(body, /Free from Saturday at 16:00/);
  assert.equal(body.includes("https://store.example/p/next"), false, "no button until it is free");
  assert.equal(body.includes("Already Begun"), false);
  assert.equal(await post("/api/upcoming", { games: [{ title: "No start" }] }), 400);
});

test("a database without the upcoming table still shows the homepage", async (t) => {
  t.mock.method(console, "error", () => {});
  const app = setup();
  app.env.DB.sqlite.exec("DROP TABLE upcoming_games");
  assert.equal((await app.call("/")).status, 200);
});
