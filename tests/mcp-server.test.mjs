// The tools of the MCP server: what they ask Home Assistant, what they answer,
// how errors show, and the docs search with a small set of documents.
import assert from "node:assert/strict";
import { mkdirSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import path from "node:path";
import { before, beforeEach, describe, mock, test } from "node:test";
import { TOKEN, dir, ha, load, logged } from "./helpers/mcp.mjs";
import { tools } from "./helpers/npm/sdk.mjs";
import { read, table } from "./helpers/repo.mjs";

const docs = (file) => path.join(dir, "docs", file);
function doc(file, text) {
  mkdirSync(path.dirname(docs(file)), { recursive: true });
  writeFileSync(docs(file), text);
}

doc("hass-user/light.md", "# Lights\n\nIntro.\n\n## Turn on\n\nThe action light.turn_on switches a lamp on. See [scenes](scenes.md#x), [web](https://example.com).\n\n## Colors\n\nThe brightness of a lamp.\n");
doc("hass-user/scenes.md", "# Scenes\n\nA scene stores the brightness of many lights.\n");
doc("hass-developer/core/config_flow.md", "# Config flow\n\nThe options flow of an integration.\n\n## Unique ID\n\nSet a unique_id in the config-flow handler.\n");
doc("hass-user/CLAUDE.md", "index lamp\n");
doc("hass-user/CHANGELOG.md", "changelog lamp\n");
doc("secret.txt", "outside the doc sets\n");

before(async () => {
  await load("index.ts");
  const { indexDocSet } = await load("indexer.ts");
  await indexDocSet(docs("hass-developer"), "hass-developer");
  await indexDocSet(docs("hass-user"), "hass-user");
});

const call = async (name, args = {}) => (await tools.get(name).run(args)).content.map((c) => c.text);
const json = async (name, args) => JSON.parse((await call(name, args))[0]);
async function failure(name, args) {
  const error = await tools.get(name).run(args ?? {}).then(() => assert.fail(`${name} did not fail`), (e) => e);
  assert.ok(!String(error.stack).includes(TOKEN), "token in an error message");
  return error.message;
}

const entity = (entity_id, state, attributes = {}) => ({ entity_id, state, attributes });
const STATES = [
  entity("light.kitchen_ceiling", "on", { friendly_name: "Ceiling", brightness: 120 }),
  entity("light.desk", "off", { friendly_name: "Kitchenette lamp" }),
  entity("sensor.outside", "7.5"),
  entity("automation.good_night", "on", { friendly_name: "Good night", last_triggered: "2026-01-01T22:00:00+00:00" }),
  entity("lighting.odd", "on"),
];
const AREAS = [
  { id: "kitchen", name: "Kitchen", entities: ["light.kitchen_ceiling"] },
  { id: "room_2", name: "Office", entities: ["light.desk", "sensor.outside"] },
];

beforeEach(() => {
  logged.length = 0;
  ha.requests = [];
  ha.rest = { "GET /states": STATES, "POST /template": { areas: AREAS, lookup: null } };
  ha.socket = null;
});

describe("tools list", () => {
  test("the README describes exactly the tools there are", () => {
    assert.deepEqual(table(read("README.md"), "## MCP tools").map(([name]) => name).sort(), [...tools.keys()].sort());
  });
  test("each argument has a description, only the necessary ones are required", () => {
    const required = {};
    for (const [name, { description, schema }] of tools) {
      assert.ok(description, name);
      for (const [argument, type] of Object.entries(schema)) assert.ok(type.description, `${name}.${argument}`);
      required[name] = Object.keys(schema).filter((argument) => schema[argument].required);
    }
    assert.deepEqual(Object.fromEntries(Object.entries(required).filter(([, r]) => r.length)),
      { get_entity_state: ["entity_id"], call_service: ["domain", "service"], search_docs: ["query"], read_doc: ["file_path"] });
  });
});

describe("search_entities", () => {
  const ids = async (args) => (await json("search_entities", args)).map((e) => e.entity_id);

  test("short summary with name and area", async () => {
    assert.deepEqual((await json("search_entities", {})).slice(1, 4), [
      { entity_id: "light.desk", state: "off", name: "Kitchenette lamp", area: "room_2" },
      { entity_id: "sensor.outside", state: "7.5", name: null, area: "room_2" },
      { entity_id: "automation.good_night", state: "on", name: "Good night", area: null },
    ]);
  });
  test("domain, text in id or name, and both", async () => {
    assert.deepEqual(await ids({ domain: "light" }), ["light.kitchen_ceiling", "light.desk"]);
    assert.deepEqual(await ids({ query: "KITCHEN" }), ["light.kitchen_ceiling", "light.desk"]);
    assert.deepEqual(await ids({ query: "good", domain: "light" }), []);
  });
  test("area by part of its name or id, and by an alias Home Assistant knows", async () => {
    assert.deepEqual(await ids({ area: "offi" }), ["light.desk", "sensor.outside"]);
    assert.deepEqual(await ids({ area: "ROOM_2", domain: "light" }), ["light.desk"]);
    ha.rest["POST /template"] = { areas: AREAS, lookup: "kitchen" };
    assert.deepEqual(await ids({ area: "cook's place" }), ["light.kitchen_ceiling"]);
  });
  test("an unknown area finds nothing, not the entities without an area", async () => {
    assert.deepEqual(await ids({ area: "cellar" }), []);
  });
  test("the area goes to Home Assistant as a variable, never into the template", async () => {
    const area = '") }}{{ states("sensor.outside") }}';
    await ids({ area });
    const { body } = ha.requests.find((r) => r.route === "POST /template");
    assert.equal(body.variables.lookup, area);
    assert.ok(!body.template.includes("sensor.outside"));
  });
  test("areas not available: the search works without them, the filter reports the error", async () => {
    ha.rest["POST /template"] = new Response("broken", { status: 500 });
    assert.equal((await ids({})).length, 5);
    assert.match(await failure("search_entities", { area: "kitchen" }), /HA API 500 while resolving areas/);
    assert.ok(!logged.join().includes(TOKEN));
  });
  test("50 results at most unless a limit is given", async () => {
    ha.rest["GET /states"] = Array.from({ length: 80 }, (_, i) => entity(`sensor.s${i}`, "1"));
    assert.equal((await ids({})).length, 50);
    assert.equal((await ids({ limit: 70 })).length, 70);
    assert.deepEqual(await ids({ limit: 2 }), ["sensor.s0", "sensor.s1"]);
  });
});

describe("states, services and configuration", () => {
  test("requests carry the Supervisor token", async () => {
    await call("search_automations");
    assert.equal(ha.requests[0].headers.Authorization, `Bearer ${TOKEN}`);
  });
  test("get_entity_state returns all attributes", async () => {
    ha.rest["GET /states/light.desk"] = STATES[1];
    assert.deepEqual(await json("get_entity_state", { entity_id: "light.desk" }), STATES[1]);
  });
  test("an unknown entity is an error", async () => {
    assert.match(await failure("get_entity_state", { entity_id: "light.nope" }), /HA API 404/);
  });
  test("ids and service names cannot leave their path", async () => {
    await failure("get_entity_state", { entity_id: "../config" });
    await failure("call_service", { domain: "../states", service: "a/b?c" });
    assert.deepEqual(ha.requests.map((r) => r.route), ["GET /states/..%2Fconfig", "POST /services/..%2Fstates/a%2Fb%3Fc"]);
    ha.requests = [];
    assert.equal(await failure("get_entity_state", { entity_id: "." }), "Invalid name: .");
    assert.equal(await failure("call_service", { domain: "..", service: "template" }), "Invalid name: ..");
    assert.equal(await failure("call_service", { domain: "light", service: ".." }), "Invalid name: ..");
    assert.deepEqual(ha.requests, []);
  });
  test("call_service sends the data once, without data an empty object", async () => {
    ha.rest["POST /services/light/turn_on"] = [];
    const data = { entity_id: ["light.desk"], brightness: 255 };
    assert.deepEqual(await call("call_service", { domain: "light", service: "turn_on", data }), ["Service light.turn_on called successfully."]);
    await call("call_service", { domain: "light", service: "turn_on" });
    assert.deepEqual(ha.requests.map((r) => r.body), [data, {}]);
  });
  test("a refused service call is reported, not called successful, and not repeated", async () => {
    ha.rest["POST /services/light/turn_on"] = new Response("400: Bad Request", { status: 400 });
    assert.equal(await failure("call_service", { domain: "light", service: "turn_on" }), "HA API 400: 400: Bad Request");
    assert.equal(ha.requests.length, 1);
  });
  test("search_automations finds automations only", async () => {
    const [found, ...rest] = await json("search_automations", { query: "NIGHT" });
    assert.deepEqual(rest, []);
    assert.deepEqual(found, { entity_id: "automation.good_night", state: "on", name: "Good night", last_triggered: "2026-01-01T22:00:00+00:00" });
    assert.deepEqual(await json("search_automations", { query: "ceiling" }), []);
  });
  test("get_ha_config leaves out what is not listed", async () => {
    ha.rest["GET /config"] = { version: "2026.12.1", time_zone: "UTC", components: ["light"], allowlist_external_dirs: ["/x"] };
    assert.deepEqual(await json("get_ha_config"), { version: "2026.12.1", time_zone: "UTC", components: ["light"] });
  });
});

describe("areas, devices and config entries (websocket)", () => {
  // Home Assistant's side: login, then one result
  const answer = (results) => (message, reply) => {
    if (message.type === "connect") reply({ type: "auth_required" });
    else if (message.type === "auth") reply(message.access_token === TOKEN ? { type: "auth_ok" } : { type: "auth_invalid", message: "Invalid access token" });
    else if (message.type in results) reply({ id: message.id, type: "result", success: true, result: results[message.type] });
    else reply({ id: message.id, type: "result", success: false, error: { code: "unknown_command", message: "Unknown command." } });
  };
  const DEVICES = [
    { id: "1", name: "Plug", name_by_user: "Washer", area_id: null, manufacturer: "Acme", model: "P1", sw_version: "1" },
    { id: "2", name: "Lamp", name_by_user: null, area_id: "kitchen", manufacturer: null, model: null },
  ];

  test("login, one command, connection closed", async () => {
    ha.socket = answer({ "config/area_registry/list": [{ area_id: "kitchen", name: "Kitchen", floor_id: "ground", aliases: ["x"] }] });
    assert.deepEqual(await json("list_areas"), [{ area_id: "kitchen", name: "Kitchen", floor_id: "ground" }]);
    assert.deepEqual(ha.requests.map((r) => r.body), [{ type: "auth", access_token: TOKEN }, { id: 1, type: "config/area_registry/list" }]);
    assert.equal(WebSocket.open, 0);
  });
  test("search_devices: name of the user first, search in all names, missing fields", async () => {
    ha.socket = answer({ "config/device_registry/list": DEVICES });
    assert.equal((await json("search_devices")).length, 2);
    for (const query of ["washer", "PLUG", "acme", "p1"]) {
      assert.deepEqual(await json("search_devices", { query }), [{ id: "1", name: "Washer", area_id: null, manufacturer: "Acme", model: "P1" }]);
    }
  });
  test("get_config_entries gives no data or options of an integration", async () => {
    ha.socket = answer({ "config_entries/get": [{ entry_id: "e", domain: "demo", title: "Demo", state: "loaded", data: { password: "x" } }] });
    assert.deepEqual(await json("get_config_entries"), [{ entry_id: "e", domain: "demo", title: "Demo", state: "loaded" }]);
  });
  test("errors are reported instead of an empty list", async () => {
    const cases = [
      [answer({}), /unknown_command: Unknown command/],
      [(message, reply) => reply(message.type === "connect" ? { type: "auth_required" } : { type: "auth_invalid", message: "Invalid" }), /authentication failed: Invalid/],
      [(message, reply, close) => close(), /connection closed before the result/],
      [(message, reply, close, error) => error(), /cannot connect/],
    ];
    for (const [socket, expected] of cases) {
      ha.socket = socket;
      assert.match(await failure("list_areas"), expected);
      assert.equal(WebSocket.open, 0);
    }
  });
  test("no answer: gives up after 30 s", async () => {
    ha.socket = () => {};
    mock.timers.enable({ apis: ["setTimeout"] });
    try {
      const result = failure("list_areas");
      mock.timers.tick(29_999);
      assert.equal(WebSocket.open, 1);
      mock.timers.tick(1);
      assert.equal(WebSocket.open, 0);
      assert.match(await result, /no answer within 30 s/);
    } finally {
      mock.timers.reset();
    }
  });
});

describe("docs", () => {
  const files = async (args) => (await json("search_docs", args)).map((r) => r.file_path);

  test("finds a section with its file, title and heading", async () => {
    const [hit] = await json("search_docs", { query: "switches lamp" });
    assert.deepEqual([hit.file_path, hit.title, hit.section_heading], ["light.md", "Lights", "Turn on"]);
  });
  test("names with a dot, dash or underscore, which FTS5 cannot parse", async () => {
    assert.deepEqual(await files({ query: "light.turn_on" }), ["light.md"]);
    assert.deepEqual([...new Set(await files({ query: "config-flow" }))], ["core/config_flow.md"]);
    assert.deepEqual(await files({ query: 'unique_id "' }), ["core/config_flow.md"]);
  });
  test("a typo is corrected, and the answer says so", async () => {
    const [hits, note] = await call("search_docs", { query: "brigthness" });
    assert.equal(JSON.parse(hits).length, 2);
    assert.equal(note, 'No exact match for "brigthness"; these results are for "brightness".');
    assert.equal((await call("search_docs", { query: "brightness" })).length, 1);
    assert.match((await call("search_docs", { query: "lapm" }))[1], /for "lamp"/, "swapped letters in a short word");
  });
  test("words that never occur together: any of them", async () => {
    assert.deepEqual((await files({ query: "scene integration" })).sort(), ["core/config_flow.md", "scenes.md"]);
  });
  test("doc set and limit", async () => {
    assert.deepEqual(await files({ query: "flow", doc_set: "hass-user" }), []);
    assert.equal((await files({ query: "brightness", limit: 1 })).length, 1);
  });
  test("nothing found or nothing to search: an empty list, no error", async () => {
    for (const query of ["xyzzyxyzzy", "", "?!", "*"]) assert.deepEqual(await files({ query }), []);
  });
  test("the index leaves out CLAUDE.md and CHANGELOG.md", async () => {
    const stats = await json("get_doc_stats");
    assert.deepEqual([stats.total_files, stats.total_chunks, stats.total_links], [3, 6, 1]);
    assert.deepEqual(stats.doc_sets, [{ name: "hass-developer", files: 1, chunks: 2 }, { name: "hass-user", files: 2, chunks: 4 }]);
  });
  test("indexing again takes over changed and deleted files", async () => {
    const { indexDocSet } = await load("indexer.ts");
    doc("hass-more/a.md", "# A\n\nquokka\n");
    doc("hass-more/b.md", "# B\n\nwombat\n");
    await indexDocSet(docs("hass-more"), "hass-more");
    doc("hass-more/a.md", "# A\n\nnumbat\n");
    rmSync(docs("hass-more/b.md"));
    await indexDocSet(docs("hass-more"), "hass-more");
    assert.deepEqual(await files({ query: "numbat" }), ["a.md"]);
    for (const query of ["quokka", "wombat"]) assert.deepEqual(await files({ query, doc_set: "hass-more" }), []);
    rmSync(docs("hass-more/a.md"));
    await indexDocSet(docs("hass-more"), "hass-more");
  });
  test("read_doc returns the file, from either doc set", async () => {
    assert.match((await call("read_doc", { file_path: "scenes.md" }))[0], /^# Scenes/);
    assert.match((await call("read_doc", { file_path: "core/config_flow.md" }))[0], /^# Config flow/);
    assert.match(await failure("read_doc", { file_path: "scenes.md", doc_set: "hass-developer" }), /Document not found: scenes\.md/);
  });
  test("read_doc: a path within the doc set may contain ../ or start with a slash", async () => {
    for (const file_path of ["core/../core/config_flow.md", "/core/config_flow.md", "./core//config_flow.md"]) {
      assert.match((await call("read_doc", { file_path }))[0], /^# Config flow/, file_path);
    }
  });
  test("read_doc reads nothing outside the doc set, and does not tell what exists there", async () => {
    doc("hass-user-old/a.md", "# A folder whose name only starts like the doc set\n");
    for (const file_path of ["../secret.txt", "../missing.txt", "core/../../secret.txt", "../../../../../../etc/passwd", "..", "../hass-user-old/a.md"]) {
      for (const doc_set of [undefined, "hass-user"]) {
        const error = await failure("read_doc", { file_path, doc_set });
        assert.equal(error, `Invalid file_path: ${file_path} is outside the documentation folder ${doc_set ?? "hass-developer"}`);
      }
    }
  });
  test("read_doc follows a symbolic link only within the doc set", async (t) => {
    const links = { "out.md": "../secret.txt", "out": "..", "in.md": "scenes.md" };
    for (const [link, target] of Object.entries(links)) symlinkSync(target, docs(`hass-user/${link}`));
    t.after(() => Object.keys(links).forEach((link) => rmSync(docs(`hass-user/${link}`))));
    for (const file_path of ["out.md", "out/secret.txt"]) {
      assert.match(await failure("read_doc", { file_path }), /outside the documentation folder hass-user$/, file_path);
    }
    assert.match((await call("read_doc", { file_path: "in.md" }))[0], /^# Scenes/);
  });
  test("read_doc: a folder or an empty path is no document, an unknown doc set is refused", async () => {
    for (const file_path of ["core", "", "."]) assert.match(await failure("read_doc", { file_path }), /^Document not found/);
    const { readDoc } = await load("docs-search.ts");
    await assert.rejects(readDoc({ file_path: "secret.txt", doc_set: ".." }), /^Error: Invalid doc_set: \.\./);
  });
});
