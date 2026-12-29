import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";

/** A stand-in for Cloudflare D1, running the real schema in memory. */
export function fakeDatabase() {
  const sqlite = new DatabaseSync(":memory:");
  sqlite.exec(readFileSync(new URL("../schema.sql", import.meta.url), "utf8"));
  const statement = (sql, values = []) => ({
    bind: (...bound) => statement(sql, bound),
    first: async () => sqlite.prepare(sql).get(...values) ?? null,
    run: async () => ({ meta: { changes: Number(sqlite.prepare(sql).run(...values).changes) } }),
    all: async () => ({ results: sqlite.prepare(sql).all(...values) }),
  });
  return { prepare: statement, sqlite };
}
