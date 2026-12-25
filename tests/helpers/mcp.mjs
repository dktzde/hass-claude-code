// Loads the TypeScript source of the MCP server without a build and without
// its npm packages: Node.js strips the types, helpers/npm/ stands in for the
// packages. Home Assistant is a table of answers, every other address fails.
import { mkdtempSync, rmSync } from "node:fs";
import { registerHooks } from "node:module";
import { tmpdir } from "node:os";
import path from "node:path";
import { after } from "node:test";
import { pathToFileURL } from "node:url";
import { repoPath } from "./repo.mjs";

export const TOKEN = "made-up-supervisor-token";
const SRC = repoPath("addon/mcp-server/src");
const npm = (file) => pathToFileURL(path.join(import.meta.dirname, "npm", file)).href;
const PACKAGES = {
  "better-sqlite3": npm("better-sqlite3.mjs"),
  glob: npm("glob.mjs"),
  zod: npm("zod.mjs"),
  "@modelcontextprotocol/sdk/server/mcp.js": npm("sdk.mjs"),
  "@modelcontextprotocol/sdk/server/stdio.js": npm("sdk.mjs"),
};

registerHooks({
  resolve(specifier, context, next) {
    if (specifier in PACKAGES) return { url: PACKAGES[specifier], shortCircuit: true };
    // The source names the compiled files (./db.js)
    if (specifier.startsWith("./") && context.parentURL?.endsWith(".ts")) return next(specifier.replace(/\.js$/, ".ts"), context);
    return next(specifier, context);
  },
});

// The server reads its settings while it is loaded
export const dir = mkdtempSync(path.join(tmpdir(), "hcc-mcp-"));
after(() => rmSync(dir, { recursive: true, force: true }));
process.env.SUPERVISOR_TOKEN = TOKEN;
process.env.DOCS_PATH = path.join(dir, "docs");
process.env.DOCS_DB_PATH = path.join(dir, "data/docs.db");

export const load = (file) => import(pathToFileURL(path.join(SRC, file)).href);

// The server logs to stderr; keep it to check it for secrets
export const logged = [];
console.error = (...args) => logged.push(args.map(String).join(" "));

// ha.rest: "METHOD /path" -> value, or a Response. ha.requests: what was asked.
export const ha = { rest: {}, socket: null, requests: [] };

globalThis.fetch = async (url, { method = "GET", headers = {}, body } = {}) => {
  const [, route] = url.match(/^http:\/\/supervisor\/core\/api(\/.*)$/) ?? [];
  if (!route) throw new Error(`unexpected address ${url}`);
  ha.requests.push({ route: `${method} ${route}`, headers, body: body && JSON.parse(body) });
  const answer = ha.rest[`${method} ${route}`];
  if (answer === undefined) return new Response("404: Not Found", { status: 404 });
  return answer instanceof Response ? answer.clone() : Response.json(answer);
};

// ha.socket(message, reply, close, fail): the Home Assistant side of a WebSocket
globalThis.WebSocket = class extends EventTarget {
  static open = 0;
  #closed = false;
  constructor(url) {
    super();
    if (url !== "ws://supervisor/core/websocket") throw new Error(`unexpected address ${url}`);
    WebSocket.open++;
    setImmediate(() => this.#serve({ type: "connect" }));
  }
  #serve(message) {
    if (this.#closed) return;
    const reply = (data) => this.dispatchEvent(new MessageEvent("message", { data: JSON.stringify(data) }));
    ha.socket(message, reply, () => this.close(), () => this.dispatchEvent(new Event("error")));
  }
  send(text) { ha.requests.push({ route: "WS", body: JSON.parse(text) }); setImmediate(() => this.#serve(JSON.parse(text))); }
  close() {
    if (this.#closed) return;
    this.#closed = true;
    WebSocket.open--;
    setImmediate(() => this.dispatchEvent(new Event("close")));
  }
};
