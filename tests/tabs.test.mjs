// Start of Claude Code in a tab (claude-entrypoint.sh) and what the tab shows
// about its session (tmux-tab-info, options mobile_tabs and mobile_tab_status).
import assert from "node:assert/strict";
import { describe, test } from "node:test";
import { Sandbox } from "./helpers/sandbox.mjs";

const PANE = "%3";

// A tmux that knows only the user options of one pane, its title and the host name
function tmux(box, values = {}) {
  box.write("stub/tmux/keep", "");
  for (const [name, value] of Object.entries(values)) box.write(`stub/tmux/${name}`, value);
  box.stub("tmux", `
store="${box.path("stub/tmux")}"
value() { cat "$store/$1" 2> /dev/null || true; }
case "$1" in
  show) value "\${@: -1}" ;;
  display)
    [[ -f "$store/gone" ]] && exit 1
    text="\${@: -1}"
    while [[ "$text" =~ \\#\\{([^}]*)\\} ]]; do text="\${text/"\${BASH_REMATCH[0]}"/$(value "\${BASH_REMATCH[1]}")}"; done
    printf '%s\\n' "$text" ;;
  set)
    while [[ $# -gt 0 ]]; do
      [[ "$1 $2 $3 $4" == "set -p -t ${PANE}" ]] || exit 1
      printf '%s' "$6" > "$store/$5"; shift 6; [[ "\${1:-}" != ";" ]] || shift
    done ;;
esac`);
}
const shown = (box, name) => (box.exists(`stub/tmux/@hcc_${name}`) ? box.read(`stub/tmux/@hcc_${name}`) : null);

describe("claude-entrypoint.sh", () => {
  function start(t, { on = [], env = { TMUX: "x" }, files = {} } = {}) {
    const box = new Sandbox(t);
    tmux(box, Object.fromEntries(on.map((name) => [`@hcc_${name}`, "on"])));
    box.write("etc/profile.d/claude.sh", 'export ANTHROPIC_MODEL="from-options"\n');
    box.stub("claude", `printf '%s' "$ANTHROPIC_MODEL" > "${box.path("stub/model")}"`);
    for (const [file, content] of Object.entries(files)) box.write(file, content);
    const result = box.run("usr/bin/claude-entrypoint.sh", { bashio: false, env });
    assert.equal(result.status, 0, result.output);
    const [args] = box.calls("claude");
    if (args.length) assert.equal(args[0], "--settings");
    return { box, settings: args.length ? JSON.parse(args[1]) : null };
  }
  const STATUS_LINE = { type: "command", command: "/usr/bin/tmux-tab-info" };

  test("without mobile_tabs Claude Code starts without extra settings, with the environment of the options", (t) => {
    const { box, settings } = start(t);
    assert.equal(settings, null);
    assert.equal(box.read("stub/model"), "from-options");
  });
  test("outside tmux nothing is set either", (t) => {
    assert.equal(start(t, { on: ["tab_info", "tab_status"], env: {} }).settings, null);
  });
  test("mobile_tabs: model and effort come through the status line", (t) => {
    assert.deepEqual(start(t, { on: ["tab_info"] }).settings, { statusLine: STATUS_LINE });
  });
  test("a status line of the user wins, wherever it is set", (t) => {
    const own = { statusLine: { type: "command", command: "mine" } };
    for (const file of ["root/.claude/settings.json", "homeassistant/.claude/settings.json", "homeassistant/.claude/settings.local.json"]) {
      assert.equal(start(t, { on: ["tab_info"], files: { [file]: own } }).settings, null, file);
    }
  });
  test("other or broken user settings do not count as a status line", (t) => {
    for (const content of [{ model: "opus" }, { statusLine: null }, "{broken"]) {
      assert.deepEqual(start(t, { on: ["tab_info"], files: { "root/.claude/settings.json": content } }).settings, { statusLine: STATUS_LINE });
    }
  });
  test("mobile_tab_status: hooks also next to a status line of the user", (t) => {
    const files = { "root/.claude/settings.json": { statusLine: { type: "command", command: "mine" } } };
    const { settings } = start(t, { on: ["tab_info", "tab_status"], files });
    assert.deepEqual(Object.keys(settings), ["hooks"]);
    assert.equal(settings.hooks.PreToolUse[0].matcher, "AskUserQuestion|ExitPlanMode");
  });

  test("a session from start to end: the hooks set the right character in the tab", (t) => {
    const { box, settings } = start(t, { on: ["tab_info", "tab_status"] });
    const fire = (event, input = {}) => {
      for (const { hooks } of settings.hooks[event]) {
        for (const { command } of hooks) {
          const [program, ...args] = command.split(" ");
          assert.equal(program, "/usr/bin/tmux-tab-info");
          const { status, output } = box.run("usr/bin/tmux-tab-info", { bashio: false, args, env: { TMUX_PANE: PANE }, input: JSON.stringify(input) });
          assert.deepEqual([status, output], [0, ""], "a hook must not fail or print");
        }
      }
      return shown(box, "state_char");
    };
    assert.equal(fire("SessionStart", { source: "startup" }), " ");
    assert.equal(fire("Notification", { notification_type: "idle_prompt" }), " ", "still new after a minute without a message");
    assert.equal(fire("UserPromptSubmit"), "*");
    assert.equal(fire("PermissionRequest"), "!");
    assert.equal(fire("PostToolUse"), "*");
    assert.equal(fire("PreToolUse"), "!");
    assert.equal(fire("PostToolUseFailure"), "*");
    assert.equal(fire("Notification", { notification_type: "something_new" }), "*", "unknown notifications change nothing");
    assert.equal(fire("Stop"), "_");
    assert.equal(fire("Notification", { notification_type: "permission_prompt" }), "!");
    assert.equal(fire("Notification", { notification_type: "idle_prompt" }), "_");
    assert.equal(fire("StopFailure"), "_");
    assert.equal(fire("SessionStart", { source: "clear" }), " ");
    assert.equal(fire("SessionStart", { source: "resume" }), "_");
  });
});

describe("tmux-tab-info", () => {
  const run = (box, options) => box.run("usr/bin/tmux-tab-info", { bashio: false, env: { TMUX_PANE: PANE }, ...options });
  function box(t, values) {
    const created = new Sandbox(t);
    tmux(created, values);
    return created;
  }

  test("letters for model and effort", (t) => {
    const cases = [
      ["claude-opus-5-6", "medium", "om"], ["claude-sonnet-5-6", "low", "sl"], ["claude-haiku-5-5", "high", "hh"],
      ["claude-fable-5-2", "xhigh", "fx"], ["claude-opus-5-6[1m]", "max", "oX"], ["Example-Model-PRO", undefined, "p?"],
      ["example-model-flash", "high", "fh"], ["claude-opus-pro", "high", "oh"], ["example", "strange", "??"],
    ];
    for (const [id, level, letters] of cases) {
      const b = box(t);
      const { status, output } = run(b, { input: JSON.stringify({ model: { id }, effort: { level } }) });
      assert.deepEqual([status, output], [0, ""]);
      assert.equal(shown(b, "model") + shown(b, "effort"), letters, `${id} ${level}`);
      assert.equal(shown(b, "model_name"), id, "without a display name the popup shows the id");
    }
  });

  test("outside tmux or with broken input it does nothing and does not fail", (t) => {
    const b = box(t);
    assert.equal(run(b, { env: {}, input: "{}" }).status, 0);
    assert.equal(run(b, { env: {}, args: ["--state", "busy"], input: "{}" }).status, 0);
    assert.equal(run(b, { args: ["--state", "nonsense"], input: "{}" }).status, 0);
    assert.equal(run(b, { args: ["--state", "notification"], input: "{broken" }).status, 0);
    assert.equal(shown(b, "state"), null);
  });

  describe("an interrupt with Esc, which runs no hook", () => {
    const line = (type, text) => JSON.stringify({ parentUuid: null, type, message: { role: type, content: [{ type: "text", text }] } });
    const INTERRUPTED = [line("user", "go"), line("assistant", "ok"), line("user", "[Request interrupted by user]"), '{"type":"file-history-snapshot"}', ""].join("\n");
    const cases = [
      ["interrupted while busy", "busy", INTERRUPTED, "idle"],
      ["a question cancelled", "ask", INTERRUPTED.replace("by user", "by user for tool use"), "idle"],
      ["a new session stays new", "new", INTERRUPTED, "new"],
      ["already going on", "busy", `${INTERRUPTED}${line("user", "go on")}\n`, "busy"],
      ["no transcript", "busy", null, "busy"],
    ];
    for (const [name, state, transcript, expected] of cases) {
      test(name, (t) => {
        const b = box(t, { "@hcc_state": state });
        b.write("stub/tmux/@hcc_transcript", b.path("data/t.jsonl"));
        if (transcript !== null) b.write("data/t.jsonl", transcript);
        assert.equal(run(b, { args: ["--check", PANE] }).status, 0);
        assert.equal(shown(b, "state"), expected);
      });
    }
    test("the next status line update notices it as well", (t) => {
      const b = box(t, { "@hcc_state": "busy" });
      b.write("data/t.jsonl", INTERRUPTED);
      run(b, { input: JSON.stringify({ model: { id: "claude-opus-5-6" }, transcript_path: b.path("data/t.jsonl") }) });
      assert.equal(shown(b, "state_char"), "_");
    });
  });

  describe("popup", () => {
    const show = (t, values) => run(box(t, { host: "abc-claude", ...values }), { args: ["--show", "2"] }).stdout;
    const FULL = { "@hcc_model_name": "Opus", "@hcc_model_id": "claude-opus-5-6", "@hcc_effort_name": "high", "@hcc_state": "ask", "@hcc_tab_status": "on", pane_title: "✳ Fix the lights: kitchen" };

    test("title without the symbol, model, effort and status", (t) => {
      const text = show(t, FULL);
      assert.match(text, /^Tab 2\n\nFix the lights: kitchen\n\nModel: {2}Opus \(claude-opus-5-6\)\nEffort: high\nStatus: ! waiting for your answer/);
    });
    test("new session: no title, no model yet, empty fields do not shift the others", (t) => {
      for (const pane_title of ["abc-claude", "✳ Claude Code", ""]) {
        const text = show(t, { "@hcc_tab_status": "on", pane_title });
        assert.match(text, /New session, no title yet\.\n\nModel and effort: not known yet.*\nStatus: unknown/);
      }
    });
    test("no status line without mobile_tab_status", (t) => {
      assert.ok(!show(t, { ...FULL, "@hcc_tab_status": "" }).includes("Status:"));
    });
    test("a tab that was closed meanwhile", (t) => {
      assert.match(show(t, { gone: "" }), /^Tab 2 is gone\./);
    });
  });
});
