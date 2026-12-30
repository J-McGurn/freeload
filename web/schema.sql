-- Everyone who has asked for alerts. Unsubscribing deletes the row.
CREATE TABLE IF NOT EXISTS subscribers (
  email        TEXT PRIMARY KEY,
  status       TEXT NOT NULL CHECK (status IN ('pending', 'confirmed')),
  token        TEXT NOT NULL UNIQUE,
  created_at   INTEGER NOT NULL,
  confirmed_at INTEGER,
  emailed_at   INTEGER NOT NULL
);

-- One timestamp per signup email, with no address, to stay inside Gmail's limit.
CREATE TABLE IF NOT EXISTS signup_emails (sent_at INTEGER NOT NULL);

-- Which promotions each person has had, so each one is sent only once.
CREATE TABLE IF NOT EXISTS deliveries (
  token   TEXT NOT NULL,
  offer   TEXT NOT NULL,
  sent_at INTEGER NOT NULL,
  PRIMARY KEY (token, offer)
);

-- The welcome email for whatever is free now, prepared by each daily run.
CREATE TABLE IF NOT EXISTS latest_email (
  id      INTEGER PRIMARY KEY CHECK (id = 1),
  offers  TEXT NOT NULL,
  subject TEXT NOT NULL,
  html    TEXT NOT NULL,
  text    TEXT NOT NULL
);

-- The games announced as free soon, replaced by each daily run.
CREATE TABLE IF NOT EXISTS upcoming_games (
  id    INTEGER PRIMARY KEY CHECK (id = 1),
  games TEXT NOT NULL
);

-- The free-to-play list for the website, replaced by each daily run.
CREATE TABLE IF NOT EXISTS free_games (
  id    INTEGER PRIMARY KEY CHECK (id = 1),
  count INTEGER NOT NULL,
  top   TEXT NOT NULL,
  games TEXT NOT NULL
);
