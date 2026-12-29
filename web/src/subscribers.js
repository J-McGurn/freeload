// The signup rules. Times are in milliseconds.
export const HOUR = 60 * 60 * 1000;
export const DAY = 24 * HOUR;
export const PENDING_LIFETIME = 7 * DAY;
export const EMAIL_COOLDOWN = HOUR;
export const MAX_SUBSCRIBERS = 300;
export const DAILY_SIGNUP_EMAILS = 150;

// Printable ASCII only, so an address can never add lines to an email.
const ADDRESS = /^[^\s@<>()",;:\\[\]]+@[^\s@<>()",;:\\[\]]+\.[^\s@<>()",;:\\[\]]+$/;

export function normaliseEmail(value) {
  const email = String(value ?? "").trim().toLowerCase();
  const ok = email.length <= 254 && /^[\x21-\x7e]+$/.test(email) && ADDRESS.test(email);
  return ok ? email : null;
}

export function newToken() {
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

async function purge(db, now) {
  await db
    .prepare("DELETE FROM subscribers WHERE status = 'pending' AND created_at <= ?")
    .bind(now - PENDING_LIFETIME)
    .run();
  await db.prepare("DELETE FROM signup_emails WHERE sent_at <= ?").bind(now - DAY).run();
}

async function confirmedCount(db) {
  const row = await db
    .prepare("SELECT COUNT(*) AS n FROM subscribers WHERE status = 'confirmed'")
    .first();
  return row.n;
}

export async function isFull(db) {
  return (await confirmedCount(db)) >= MAX_SUBSCRIBERS;
}

/**
 * Record a signup and say which email, if any, should be sent.
 * Returns { outcome: "full" | "busy" | "quiet" } or
 * { outcome: "send", kind: "confirm" | "already", token }.
 */
export async function requestSignup(db, email, now) {
  await purge(db, now);
  const existing = await db
    .prepare("SELECT status, token, emailed_at FROM subscribers WHERE email = ?")
    .bind(email)
    .first();

  // Someone already signed up gets the same page as a new person, even when full.
  if (!existing && (await isFull(db))) return { outcome: "full" };
  // Asked again within the hour: show the same page, send nothing.
  if (existing && existing.emailed_at > now - EMAIL_COOLDOWN) return { outcome: "quiet" };

  const sent = await db.prepare("SELECT COUNT(*) AS n FROM signup_emails").first();
  if (sent.n >= DAILY_SIGNUP_EMAILS) return { outcome: "busy" };

  const token = existing ? existing.token : newToken();
  if (existing) {
    await db.prepare("UPDATE subscribers SET emailed_at = ? WHERE email = ?").bind(now, email).run();
  } else {
    await db
      .prepare(
        "INSERT INTO subscribers (email, status, token, created_at, emailed_at) " +
          "VALUES (?, 'pending', ?, ?, ?) ON CONFLICT(email) DO NOTHING",
      )
      .bind(email, token, now, now)
      .run();
  }
  await db.prepare("INSERT INTO signup_emails (sent_at) VALUES (?)").bind(now).run();
  const kind = existing?.status === "confirmed" ? "already" : "confirm";
  return { outcome: "send", kind, token };
}

/** Undo the cooldown when an email could not be sent, so the person can retry. */
export async function emailFailed(db, email) {
  await db.prepare("UPDATE subscribers SET emailed_at = 0 WHERE email = ?").bind(email).run();
}

/** The subscriber a link belongs to, or null if it is unknown or has expired. */
export async function findByToken(db, token, now) {
  if (!/^[0-9a-f]{64}$/.test(token ?? "")) return null;
  const row = await db
    .prepare("SELECT email, status, created_at FROM subscribers WHERE token = ?")
    .bind(token)
    .first();
  if (!row) return null;
  if (row.status === "pending" && row.created_at <= now - PENDING_LIFETIME) return null;
  return row;
}

/** Returns "confirmed" (just now), "already", "full" or "expired". */
export async function confirm(db, token, now) {
  const row = await findByToken(db, token, now);
  if (!row) return "expired";
  if (row.status === "confirmed") return "already";
  // One statement, so two people cannot both take the last place.
  const result = await db
    .prepare(
      "UPDATE subscribers SET status = 'confirmed', confirmed_at = ? " +
        "WHERE token = ? AND status = 'pending' " +
        "AND (SELECT COUNT(*) FROM subscribers WHERE status = 'confirmed') < ?",
    )
    .bind(now, token, MAX_SUBSCRIBERS)
    .run();
  return result.meta.changes === 1 ? "confirmed" : "full";
}

export async function unsubscribe(db, token) {
  if (!/^[0-9a-f]{64}$/.test(token ?? "")) return;
  await db.prepare("DELETE FROM deliveries WHERE token = ?").bind(token).run();
  await db.prepare("DELETE FROM subscribers WHERE token = ?").bind(token).run();
}
