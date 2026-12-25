// init-claude: options -> environment, protected files, MCP configuration,
// generated CLAUDE.md, persistent login, old options.
import assert from "node:assert/strict";
import { lstatSync, readlinkSync } from "node:fs";
import { describe, test } from "node:test";
import { readYaml, toolNames } from "./helpers/repo.mjs";
import { Sandbox, TOKEN } from "./helpers/sandbox.mjs";

const SCRIPT = "etc/s6-overlay/s6-rc.d/init-claude/run";
const DEFAULTS = readYaml("addon/config.yaml").options;
const INFO = "http://supervisor/addons/self/info";
const SAVE = "http://supervisor/addons/self/options";
const CLAUDE_MD = "etc/claude-code/CLAUDE.md";
const SETTINGS = "etc/claude-code/managed-settings.json";
const DENIED = [
  "Edit(//homeassistant/.storage/**)",
  "Edit(//homeassistant/.cloud/**)",
  "Edit(//homeassistant/deps/**)",
  "Edit(//homeassistant/tts/**)",
  "Edit(//homeassistant/home-assistant_v2.db*)",
];

function sandbox(t, options = {}, stored = options) {
  const box = new Sandbox(t);
  box.options({ ...DEFAULTS, ...options });
  // The Supervisor API: GET .../info gives the stored options, POST .../options saves them
  box.write("stub/info.json", { result: "ok", data: { options: { ...DEFAULTS, ...stored } } });
  box.stub("curl", `
case "$*" in
  *${SAVE}*) cat > "${box.path("stub/saved.json")}"; [[ ! -f "${box.path("stub/save-fails")}" ]] || exit 22 ;;
  *${INFO}*) cat "${box.path("stub/info.json")}" ;;
  *) exit 7 ;;
esac`);
  return box;
}

function start(box) {
  const result = box.run(SCRIPT);
  assert.equal(result.status, 0, result.output);
  return result;
}

describe("options become environment variables", () => {
  test("default options", (t) => {
    const box = sandbox(t);
    start(box);
    const env = box.profile();
    assert.equal(env.SUPERVISOR_TOKEN, TOKEN);
    assert.equal(env.ANTHROPIC_MODEL, DEFAULTS.anthropic_model);
    assert.equal(env.DISABLE_AUTOUPDATER, "1");
    assert.equal(env.CLAUDE_CODE_DISABLE_AGENT_VIEW, "1");
    assert.equal(env.GH_CONFIG_DIR, "/data/.config/gh");
    assert.equal(env.GIT_CONFIG_GLOBAL, "/data/.gitconfig");
    for (const name of ["ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_DISABLE_MOUSE", "MQTT_HOST"]) {
      assert.ok(!(name in env), `${name} must not be set`);
    }
  });

  test("an empty model leaves the choice to Claude Code", (t) => {
    const box = sandbox(t, { anthropic_model: "" });
    start(box);
    assert.ok(!("ANTHROPIC_MODEL" in box.profile()));
    assert.match(box.read(CLAUDE_MD), /ANTHROPIC_MODEL`\): `Claude Code default`/);
  });

  test("disable_mouse and agent_view", (t) => {
    const box = sandbox(t, { disable_mouse: true, agent_view: true });
    start(box);
    const env = box.profile();
    assert.equal(env.CLAUDE_CODE_DISABLE_MOUSE, "1");
    assert.ok(!("CLAUDE_CODE_DISABLE_AGENT_VIEW" in env));
  });

  test("agent_view missing in the stored options counts as off", (t) => {
    const box = sandbox(t, { agent_view: undefined });
    start(box);
    assert.equal(box.profile().CLAUDE_CODE_DISABLE_AGENT_VIEW, "1");
  });

  test("values with spaces, quotes and shell characters arrive unchanged and run nothing", (t) => {
    const nasty = `a b"c'd$HOME\`touch run-me\`$(touch run-me);#é\\`;
    const box = sandbox(t, { anthropic_auth_token: nasty, anthropic_model: nasty, anthropic_base_url: `https://api.example.com/${nasty}` });
    start(box);
    const env = box.profile();
    assert.equal(env.ANTHROPIC_AUTH_TOKEN, nasty);
    assert.equal(env.ANTHROPIC_MODEL, nasty);
    assert.equal(env.ANTHROPIC_BASE_URL, `https://api.example.com/${nasty}`);
    assert.ok(!box.exists("tmp/run-me") && !box.exists("homeassistant/run-me"));
  });

  test("MQTT credentials of the broker, also with special characters", (t) => {
    const box = sandbox(t);
    box.service("mqtt", { host: "core-mosquitto", port: 1883, username: "addons", password: "p w$1'\"" });
    const { output } = start(box);
    const env = box.profile();
    assert.deepEqual([env.MQTT_HOST, env.MQTT_PORT, env.MQTT_USERNAME, env.MQTT_PASSWORD], ["core-mosquitto", "1883", "addons", "p w$1'\""]);
    assert.ok(!output.includes("p w$1"), "password in the log");
    assert.ok(!box.read(CLAUDE_MD).includes("p w$1"), "password in CLAUDE.md");
    assert.match(box.read(CLAUDE_MD), /broker add-on\) is available/);
  });

  test("without a broker CLAUDE.md says so", (t) => {
    const box = sandbox(t);
    start(box);
    assert.match(box.read(CLAUDE_MD), /no MQTT broker credentials/);
  });
});

describe("secrets stay out of the log and of CLAUDE.md", () => {
  const cases = [
    ["login", "https://user:url-secret@api.example.com:8443/v1", "https://api.example.com:8443"],
    ["login with @", "https://user:url-secret@x@api.example.com/v1", "https://api.example.com"],
    ["query", "https://api.example.com?key=url-secret", "https://api.example.com"],
    ["path and fragment", "https://api.example.com/url-secret#url-secret", "https://api.example.com"],
    ["no scheme", "api.example.com/url-secret", "(not a URL with scheme://host)"],
  ];
  for (const [name, url, shown] of cases) {
    test(`base URL: ${name}`, (t) => {
      const box = sandbox(t, { anthropic_base_url: url, anthropic_auth_token: "token-secret" });
      const { output } = start(box);
      const text = output + box.read(CLAUDE_MD) + box.read(SETTINGS);
      assert.ok(!text.includes("url-secret"), "secret of the URL is visible");
      assert.ok(!text.includes("token-secret"), "token is visible");
      assert.ok(!text.includes(TOKEN), "Supervisor token is visible");
      assert.ok(output.includes(`API requests go to ${shown} `));
      assert.ok(box.read(CLAUDE_MD).includes(`(\`ANTHROPIC_BASE_URL\`): \`${shown}\``));
      assert.equal(box.profile().ANTHROPIC_BASE_URL, url);
    });
  }

  test("a token over plain http:// is warned about, https:// is not", (t) => {
    const warned = (url, token) => {
      const box = sandbox(t, { anthropic_base_url: url, anthropic_auth_token: token });
      return /WARNING: anthropic_base_url uses http/.test(start(box).output);
    };
    assert.ok(warned("HTTP://gateway.example.com", "x"));
    assert.ok(!warned("https://gateway.example.com", "x"));
    assert.ok(!warned("http://gateway.example.com", ""));
  });
});

describe("protect_internal_files", () => {
  test("on: deny rules for Home Assistant's internal files, nothing else", (t) => {
    const box = sandbox(t);
    start(box);
    assert.deepEqual(box.json(SETTINGS), { permissions: { deny: DENIED } });
    assert.match(box.read(CLAUDE_MD), /\*\*Protect internal files\*\* makes them read-only/);
    assert.match(box.read(CLAUDE_MD), /- Protect internal files: `true`/);
  });

  test("only false turns it off: a missing value counts as on", (t) => {
    const box = sandbox(t, { protect_internal_files: undefined });
    start(box);
    assert.deepEqual(box.json(SETTINGS).permissions.deny, DENIED);
  });

  test("off: the rules of the last start are gone, the log and CLAUDE.md warn", (t) => {
    const box = sandbox(t);
    start(box);
    box.options({ ...DEFAULTS, protect_internal_files: false });
    const { output } = start(box);
    assert.deepEqual(box.json(SETTINGS), {});
    assert.match(output, /WARNING: protect_internal_files is off/);
    assert.match(box.read(CLAUDE_MD), /Do not edit files in `\/homeassistant\/\.storage\/` while Home Assistant is running/);
    assert.match(box.read(CLAUDE_MD), /- Protect internal files: `false`/);
  });
});

describe("MCP server and CLAUDE.md", () => {
  test("the MCP server gets its token and the docs", (t) => {
    const box = sandbox(t);
    start(box);
    assert.deepEqual(box.json("etc/claude-code/managed-mcp.json"), {
      mcpServers: {
        "home-assistant": {
          command: "node",
          args: ["/opt/mcp-server/dist/index.js"],
          env: { SUPERVISOR_TOKEN: TOKEN, DOCS_DB_PATH: "/opt/mcp-server/data/docs-search.db", DOCS_PATH: "/opt/docs" },
        },
      },
    });
  });

  test("CLAUDE.md names exactly the tools the MCP server has", (t) => {
    const box = sandbox(t);
    start(box);
    const section = box.read(CLAUDE_MD).split("## MCP tools")[1].split("\n## ")[0];
    const named = [...section.matchAll(/`([a-z]+(?:_[a-z]+)+)`/g)].map((m) => m[1]);
    assert.deepEqual(named.sort(), toolNames().sort());
  });

  test("the user's own CLAUDE.md is created once and never changed", (t) => {
    const box = sandbox(t);
    start(box);
    assert.match(box.read("homeassistant/CLAUDE.md"), /^# Notes for Claude Code/);
    box.write("homeassistant/CLAUDE.md", "my notes\n");
    start(box);
    assert.equal(box.read("homeassistant/CLAUDE.md"), "my notes\n");
  });
});

describe("the login and the history survive a restart", () => {
  const link = (box, file) => box.real(readlinkSync(box.path(file)));

  test("first start: the installer's folder gives way to a link into /data", (t) => {
    const box = sandbox(t);
    box.write("root/.claude/downloads/x", "installer");
    box.write("root/.claude.json", '{"installMethod":"native"}');
    start(box);
    assert.equal(link(box, "root/.claude"), "/data/.claude");
    assert.equal(link(box, "root/.claude.json"), "/data/.claude.json");
    assert.equal(link(box, "root/.bash_history"), "/data/.bash_history");
    assert.deepEqual(box.json("data/.claude.json"), { installMethod: "native" });
  });

  test("first start without a file of the installer: valid empty JSON", (t) => {
    const box = sandbox(t);
    start(box);
    assert.deepEqual(box.json("data/.claude.json"), {});
  });

  test("after an update of the image the stored login is used, not the installer's files", (t) => {
    const box = sandbox(t);
    box.write("data/.claude/.credentials.json", "login");
    box.write("data/.claude.json", '{"mine":true}');
    box.write("data/.gitconfig", "[user]");
    box.write("root/.claude/new", "installer");
    box.write("root/.claude.json", "{}");
    start(box);
    assert.equal(box.read("root/.claude/.credentials.json"), "login");
    assert.deepEqual(box.json("root/.claude.json"), { mine: true });
    assert.equal(box.read("data/.gitconfig"), "[user]");
  });

  test("a restart without a new container keeps links and data", (t) => {
    const box = sandbox(t);
    start(box);
    box.write("data/.claude/.credentials.json", "login");
    start(box);
    assert.equal(box.read("root/.claude/.credentials.json"), "login");
    // `ln -sf` on an existing link would create the link inside the folder
    for (const inside of ["data/.claude/.claude", "homeassistant/homeassistant", "share/share"]) {
      assert.equal(lstatSync(box.path(inside), { throwIfNoEntry: false }), undefined, inside);
    }
  });

  test("the old embedding model is removed, other data is not", (t) => {
    const box = sandbox(t);
    box.write("data/models/model.onnx", "x");
    box.write("data/keep", "x");
    start(box);
    assert.ok(!box.exists("data/models"));
    assert.ok(box.exists("data/keep"));
  });
});

describe("options of earlier versions", () => {
  const saved = (box) => (box.exists("stub/saved.json") ? box.json("stub/saved.json") : null);

  test("nothing old stored: nothing is written back", (t) => {
    const box = sandbox(t);
    start(box);
    assert.equal(saved(box), null);
  });

  test("removed options are dropped, all others are kept", (t) => {
    const box = sandbox(t, {}, { yolo_mode: true, enable_embeddings: false, mobile_tabs: true, additional_packages: ["vim"] });
    start(box);
    assert.deepEqual(saved(box), { options: { ...DEFAULTS, mobile_tabs: true, additional_packages: ["vim"] } });
  });

  test("the old model selection moves to anthropic_model, already for this start", (t) => {
    const box = sandbox(t, {}, { model: "haiku" });
    start(box);
    assert.equal(saved(box).options.anthropic_model, "haiku");
    assert.ok(!("model" in saved(box).options));
    assert.equal(box.profile().ANTHROPIC_MODEL, "haiku");
  });

  test("the old model \"default\" keeps the new default", (t) => {
    const box = sandbox(t, {}, { model: "default" });
    start(box);
    assert.deepEqual(saved(box), { options: DEFAULTS });
    assert.equal(box.profile().ANTHROPIC_MODEL, DEFAULTS.anthropic_model);
  });

  test("a stored api_key is never deleted or logged", (t) => {
    const box = sandbox(t, {}, { api_key: "old-secret", model: "sonnet", yolo_mode: true });
    const { output } = start(box);
    assert.equal(saved(box), null);
    assert.match(output, /WARNING: The old option api_key/);
    assert.ok(!output.includes("old-secret"));
    assert.equal(box.profile().ANTHROPIC_MODEL, "sonnet");
  });

  test("the start goes on when the Supervisor does not answer or refuses", (t) => {
    const silent = sandbox(t);
    silent.stub("curl", "exit 7");
    start(silent);
    assert.equal(silent.profile().ANTHROPIC_MODEL, DEFAULTS.anthropic_model);
    const refusing = sandbox(t, {}, { yolo_mode: true });
    refusing.write("stub/save-fails", "");
    assert.match(start(refusing).output, /WARNING: Could not remove old options/);
    assert.ok(refusing.exists(CLAUDE_MD));
  });
});
