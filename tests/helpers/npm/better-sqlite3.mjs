// better-sqlite3 replaced by the SQLite of Node.js, with the few functions the
// MCP server uses and the same error codes.
import { DatabaseSync } from "node:sqlite";

function translate(run) {
  try {
    return run();
  } catch (error) {
    if (error.errcode === 1) error.code = "SQLITE_ERROR";
    throw error;
  }
}

export default class Database {
  constructor(file) { this.db = new DatabaseSync(file); }
  defaultSafeIntegers() {}
  pragma(text) { this.db.prepare(`PRAGMA ${text}`).all(); }
  exec(sql) { translate(() => this.db.exec(sql)); }
  prepare(sql) {
    const statement = translate(() => this.db.prepare(sql));
    return Object.fromEntries(["all", "get", "run"].map((name) => [name, (...args) => translate(() => statement[name](...args))]));
  }
  transaction(run) {
    return () => {
      this.db.exec("BEGIN");
      try { run(); this.db.exec("COMMIT"); } catch (error) { this.db.exec("ROLLBACK"); throw error; }
    };
  }
}
