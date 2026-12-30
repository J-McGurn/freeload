// What has been sent to whom, and the welcome email.
import { DAILY_SIGNUP_EMAILS, DAY, MAX_SUBSCRIBERS } from "./subscribers.js";

export const UNSUBSCRIBE_PLACEHOLDER = "__UNSUBSCRIBE_URL__";

/** Who still needs which of these promotions. Two queries, however long the list. */
export async function pending(db, offers) {
  const { results: people } = await db
    .prepare("SELECT email, token FROM subscribers WHERE status = 'confirmed' ORDER BY confirmed_at")
    .all();
  const had = new Set();
  if (offers.length) {
    const marks = offers.map(() => "?").join(", ");
    const { results } = await db
      .prepare(`SELECT token, offer FROM deliveries WHERE offer IN (${marks})`)
      .bind(...offers)
      .all();
    for (const row of results) had.add(`${row.token} ${row.offer}`);
  }
  const recipients = people
    .map(({ email, token }) => ({ email, token, offers: offers.filter((o) => !had.has(`${token} ${o}`)) }))
    .filter((person) => person.offers.length);
  return {
    confirmed: people.length,
    places_left: Math.max(0, MAX_SUBSCRIBERS - people.length),
    recipients,
  };
}

export async function record(db, token, offers, now) {
  for (const offer of offers) {
    // Nothing is stored for someone who unsubscribed while the email was going out.
    await db
      .prepare(
        "INSERT OR IGNORE INTO deliveries (token, offer, sent_at) " +
          "SELECT ?, ?, ? WHERE EXISTS (SELECT 1 FROM subscribers WHERE token = ?)",
      )
      .bind(token, offer, now, token)
      .run();
  }
}

export async function saveLatest(db, { offers, subject, html, text }) {
  await db
    .prepare("INSERT OR REPLACE INTO latest_email (id, offers, subject, html, text) VALUES (1, ?, ?, ?, ?)")
    .bind(JSON.stringify(offers), subject, html, text)
    .run();
}

/**
 * The promotions the homepage can show: [] if the last run found none, or null
 * if the site can't say (no run yet, or everything it knows about has ended).
 */
export async function freeNow(db, now) {
  const row = await db.prepare("SELECT offers FROM latest_email WHERE id = 1").first();
  if (!row) return null;
  const offers = JSON.parse(row.offers);
  if (!offers.length) return [];
  const games = offers.filter((o) => o.title && Date.parse(o.ends) > now);
  return games.length ? games : null;
}

export async function saveUpcoming(db, games) {
  await db
    .prepare("INSERT OR REPLACE INTO upcoming_games (id, games) VALUES (1, ?)")
    .bind(JSON.stringify(games))
    .run();
}

/** The announced games that haven't started yet. An extra: [] if unreadable. */
export async function comingSoon(db, now) {
  try {
    const row = await db.prepare("SELECT games FROM upcoming_games WHERE id = 1").first();
    return row ? JSON.parse(row.games).filter((g) => Date.parse(g.starts) > now) : [];
  } catch (error) {
    console.error("Coming soon unavailable:", error.message);
    return [];
  }
}

/**
 * The welcome email for someone who has just confirmed, or null if there is none
 * to send. Anyone skipped here gets the games in the next daily run instead.
 */
export async function welcomeFor(db, unsubscribeUrl, now) {
  const row = await db.prepare("SELECT offers, subject, html, text FROM latest_email WHERE id = 1").first();
  if (!row) return null;
  const offers = JSON.parse(row.offers);
  if (!offers.length || offers.some((o) => !(Date.parse(o.ends) > now))) return null;

  // Welcomes share the daily budget with signup emails, leaving room for alerts.
  await db.prepare("DELETE FROM signup_emails WHERE sent_at <= ?").bind(now - DAY).run();
  const sent = await db.prepare("SELECT COUNT(*) AS n FROM signup_emails").first();
  if (sent.n >= DAILY_SIGNUP_EMAILS) return null;
  await db.prepare("INSERT INTO signup_emails (sent_at) VALUES (?)").bind(now).run();

  return {
    keys: offers.map((o) => o.key),
    subject: row.subject,
    html: row.html.replaceAll(UNSUBSCRIBE_PLACEHOLDER, unsubscribeUrl),
    text: row.text.replaceAll(UNSUBSCRIBE_PLACEHOLDER, unsubscribeUrl),
  };
}
