// The free-to-play list the daily run sends, for the homepage and the See all page.
export const MAX_FREE_GAMES = 5000;
const TOP_GAMES = 12;

const isText = (value, max) => typeof value === "string" && value.length > 0 && value.length <= max;
const isHttps = (value, max) => isText(value, max) && value.startsWith("https://");
const textList = (value) => (Array.isArray(value) ? value.filter((v) => isText(v, 60)).slice(0, 20) : []);

/** Keeps only what the pages use, or null for an entry they couldn't show. */
function clean(game) {
  if (!isText(game?.title, 300) || !isHttps(game.url, 500)) return null;
  return {
    title: game.title,
    url: game.url,
    image: isHttps(game.image, 2000) ? game.image : null,
    genres: textList(game.genres),
    modes: textList(game.modes),
  };
}

/** Replace the list, most rated first. False if there is nothing in it to show. */
export async function saveFreeGames(db, games) {
  const kept = games.map(clean).filter(Boolean);
  if (!kept.length) return false;
  // Ready to sit inside a <script> data block, so the See all page needn't parse it.
  const json = JSON.stringify(kept).replaceAll("<", "\\u003c");
  await db
    .prepare("INSERT OR REPLACE INTO free_games (id, count, top, games) VALUES (1, ?, ?, ?)")
    .bind(kept.length, JSON.stringify(kept.slice(0, TOP_GAMES)), json)
    .run();
  return true;
}

// The list is an extra: if it can't be read, the pages carry on without it.
async function read(db, sql) {
  try {
    return await db.prepare(sql).first();
  } catch (error) {
    console.error("Free games unavailable:", error.message);
    return null;
  }
}

/** For the homepage: how many there are and the most rated, or null. */
export async function topFreeGames(db) {
  const row = await read(db, "SELECT count, top FROM free_games WHERE id = 1");
  return row && { count: row.count, games: JSON.parse(row.top) };
}

/** The whole list as JSON text that is safe inside a <script> block, or null. */
export async function allFreeGames(db) {
  const row = await read(db, "SELECT games FROM free_games WHERE id = 1");
  return row?.games ?? null;
}
