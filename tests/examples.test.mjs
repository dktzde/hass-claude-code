// The example scripts people copy: chat log hook and daily token statistics.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, test } from "node:test";
import { repoPath } from "./helpers/repo.mjs";

function folder(t) {
  const dir = mkdtempSync(path.join(tmpdir(), "hcc-example-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  return dir;
}
const jsonl = (lines) => lines.map((line) => (typeof line === "string" ? line : JSON.stringify(line))).join("\n") + "\n";
// "Now" for this file and all scripts it runs
const NOW = new Date().toISOString();
function node(script, args, env, input = "") {
  const { status, stdout, stderr } = spawnSync(process.execPath, ["--require", repoPath("tests/helpers/clock.cjs"), repoPath("examples", script), ...args],
    { env: { PATH: "/usr/bin:/bin", TEST_NOW: NOW, ...env }, input, encoding: "utf8", timeout: 30_000 });
  return { status, output: stdout + stderr };
}

describe("chat-log-hook", () => {
  const SESSION = "12345678-aaaa-bbbb-cccc-000000000000";
  const said = (type, content, extra = {}) => ({ type, timestamp: "2026-01-05T08:15:02Z", message: { content }, ...extra });

  function setup(t) {
    const dir = folder(t);
    const log = path.join(dir, "log");
    const transcript = path.join(dir, "t.jsonl");
    const hook = (lines, { env = {}, input } = {}) => {
      if (lines) writeFileSync(transcript, jsonl(lines));
      const result = node("chat-log-hook/log_transcript.js", [], { CHAT_LOG_DIR: log, TZ: "UTC", ...env },
        input ?? JSON.stringify({ transcript_path: transcript, session_id: SESSION }));
      assert.deepEqual(result, { status: 0, output: "" }, "a hook must not fail or print");
    };
    const names = () => (existsSync(log) ? readdirSync(log).filter((f) => f.endsWith(".md")).sort() : []);
    const text = (name = names()[0]) => readFileSync(path.join(log, name), "utf8");
    return { dir, hook, names, text };
  }

  test("prompts and answers with speaker, time and session; no tools, no subagents", (t) => {
    const { hook, names, text } = setup(t);
    hook([
      said("user", "Which lights are on?"),
      said("assistant", [{ type: "tool_use", name: "x" }]),
      said("user", [{ type: "tool_result", content: "tool output" }]),
      said("assistant", "subagent talk", { isSidechain: true }),
      "{broken line",
      { type: "summary", summary: "no message" },
      said("assistant", [{ type: "thinking", thinking: "hidden" }, { type: "text", text: "Two." }, { type: "text", text: "Kitchen and desk." }]),
      said("user", "what happened so far", { isCompactSummary: true }),
    ]);
    assert.match(names()[0], /^\d{4}-\d\d-\d\d\.md$/);
    assert.equal(text().split("\n").slice(2).join("\n"), [
      "### USER — 08:15:02 · session 12345678\n\nWhich lights are on?\n",
      "### CLAUDE — 08:15:02 · session 12345678\n\nTwo.\nKitchen and desk.\n",
      "### SUMMARY (/compact) — 08:15:02 · session 12345678\n\nwhat happened so far\n",
    ].join("\n---\n\n") + "\n");
  });

  test("runs after every answer but writes each line once", (t) => {
    const { hook, text } = setup(t);
    const lines = [said("user", "one"), said("assistant", "two")];
    hook(lines);
    hook(lines);
    hook([...lines, said("user", "three")]);
    for (const word of ["one", "two", "three"]) assert.equal(text().split(`\n${word}\n`).length, 2, word);
    assert.equal(text().match(/^# /gm).length, 1, "one heading per file");
  });

  test("each tmux window has its own file; without an answer from tmux the first one", (t) => {
    const { dir, hook, names } = setup(t);
    const tmux = path.join(dir, "tmux");
    const window = (body) => { writeFileSync(tmux, `#!/bin/sh\n${body}\n`); chmodSync(tmux, 0o755); };
    const env = { TMUX_PANE: "%1", PATH: `${dir}:/usr/bin:/bin` };
    window("echo 2");
    hook([said("user", "one")], { env });
    assert.match(names()[0], /_claude3\.md$/);
    window("exit 1");
    hook([said("user", "one"), said("user", "two")], { env });
    assert.match(names()[0], /^\d{4}-\d\d-\d\d\.md$/);
  });

  test("broken input or a missing transcript is ignored", (t) => {
    const { hook, names } = setup(t);
    hook(null, { input: "{broken" });
    hook(null, { input: "{}" });
    hook(null);
    assert.deepEqual(names(), []);
  });
});

describe("usage-tracker: token_daily_stats.js", () => {
  // One answer of the API as Claude Code logs it
  let id = 0;
  const answer = (timestamp, model, usage, extra = {}) => ({
    type: "assistant", timestamp, requestId: `req${++id}`, effort: "high", message: { id: `msg${id}`, model, usage }, ...extra,
  });

  function setup(t) {
    const dir = folder(t);
    const data = path.join(dir, "usage");
    const projects = path.join(dir, ".claude/projects/x");
    mkdirSync(path.join(projects, "subagents"), { recursive: true });
    const run = (mode = "run") => {
      const result = node("usage-tracker/token_daily_stats.js", [mode], { HOME: dir, CLAUDE_USAGE_DIR: data, TZ: "Europe/Berlin" });
      assert.equal(result.status, 0, result.output);
    };
    const file = (name) => readFileSync(path.join(data, name), "utf8");
    return {
      data, run, file,
      transcript: (name, lines) => writeFileSync(path.join(projects, name), jsonl(lines)),
      rows: () => file("claude_token_usage.csv").trim().split("\n").slice(1),
    };
  }

  test("a row per day, model and effort, with the cost of each kind of token", (t) => {
    const { transcript, run, rows, file } = setup(t);
    transcript("a.jsonl", [
      answer("2026-01-05T10:00:00Z", "claude-haiku-4-5", { input_tokens: 1e6, output_tokens: 1e6, output_tokens_details: { thinking_tokens: 5 } }),
      answer("2026-01-05T11:00:00Z", "claude-haiku-4-5", {
        cache_read_input_tokens: 1e6, cache_creation_input_tokens: 2e6, cache_creation: { ephemeral_1h_input_tokens: 1e6, ephemeral_5m_input_tokens: 1e6 },
      }),
      answer("2026-01-05T12:00:00Z", "claude-haiku-4-5", { input_tokens: 10 }, { effort: undefined }),
    ]);
    transcript("subagents/b.jsonl", [answer("2026-01-05T12:00:00Z", "claude-haiku-4-5", { input_tokens: 1e6 })]);
    run();
    assert.equal(file("claude_token_usage.csv").split("\n")[0], "date,model,effort,requests,input,cache_write_1h,cache_write_5m,cache_read,output,thinking,cost_usd");
    // 2 x 1 input + 5 output + 2 (1 h) + 1.25 (5 min) + 0.10 cache read, in USD per million
    assert.deepEqual(rows(), [
      "2026-01-05,claude-haiku-4-5,high,3,2000000,1000000,1000000,1000000,1000000,5,10.3500",
      "2026-01-05,claude-haiku-4-5,unknown,1,10,0,0,0,0,0,0.0000",
    ]);
  });

  test("the day changes at midnight local time, today waits until it is over", (t) => {
    const { transcript, run, rows } = setup(t);
    transcript("a.jsonl", [
      answer("2026-01-05T22:59:59Z", "claude-haiku-4-5", { input_tokens: 1 }),
      answer("2026-01-05T23:00:00Z", "claude-haiku-4-5", { input_tokens: 2 }),
      answer(NOW, "claude-haiku-4-5", { input_tokens: 3 }),
    ]);
    run();
    assert.deepEqual(rows().map((r) => r.split(",").filter((_, i) => i === 0 || i === 4).join(" ")), ["2026-01-05 1", "2026-01-06 2"]);
  });

  test("an answer logged several times counts once, with its final numbers", (t) => {
    const { transcript, run, rows } = setup(t);
    const final = answer("2026-01-05T10:00:00Z", "claude-haiku-4-5", { input_tokens: 7, output_tokens: 90 });
    const early = structuredClone(final);
    early.message.usage.output_tokens = 1;
    transcript("a.jsonl", [early, final, early]);
    transcript("resumed.jsonl", [final]);
    run();
    assert.match(rows()[0], /,1,7,0,0,0,90,/);
  });

  test("cache writes without a split count as 1 h", (t) => {
    const { transcript, run, rows } = setup(t);
    transcript("a.jsonl", [answer("2026-01-05T10:00:00Z", "claude-haiku-4-5", { cache_creation_input_tokens: 1e6 })]);
    run();
    assert.equal(rows()[0], "2026-01-05,claude-haiku-4-5,high,1,0,1000000,0,0,0,0,2.0000");
  });

  test("the higher price for long prompts is decided per request, not per day", (t) => {
    const { transcript, run, rows } = setup(t);
    const usage = (cached) => ({ input_tokens: 40_000, cache_read_input_tokens: cached });
    transcript("short.jsonl", [1, 2, 3].map(() => answer("2026-01-05T10:00:00Z", "claude-haiku-5-5", usage(60_000))));
    transcript("long.jsonl", [answer("2026-01-06T10:00:00Z", "claude-haiku-5-5", usage(60_001))]);
    run();
    const [short, long] = rows().map((row) => Number(row.split(",").at(-1)));
    // 0.10 and 0.01 USD per million up to 100,000 tokens, 0.50 and 0.05 above
    assert.equal(short, 0.0138);
    assert.equal(long, 0.023);
  });

  test("a model without a price: empty cost instead of 0, and named in the log", (t) => {
    const { transcript, run, rows, file } = setup(t);
    transcript("a.jsonl", [answer("2026-01-05T10:00:00Z", "example-model-pro", { input_tokens: 5 }), answer("2026-01-05T10:00:00Z", "<synthetic>", { input_tokens: 5 })]);
    run();
    assert.deepEqual(rows(), ["2026-01-05,example-model-pro,high,1,5,0,0,0,0,0,"]);
    assert.match(file("token_daily_stats.log"), /NO PRICE for: example-model-pro/);
  });

  test("a second run adds only new days and keeps what is no longer in the transcripts", (t) => {
    const { transcript, run, rows } = setup(t);
    transcript("a.jsonl", [answer("2026-01-05T10:00:00Z", "claude-haiku-4-5", { input_tokens: 1 })]);
    run();
    run();
    assert.equal(rows().length, 1);
    transcript("a.jsonl", [answer("2026-01-07T10:00:00Z", "claude-haiku-4-5", { input_tokens: 2 })]);
    run("cron");
    assert.deepEqual(rows().map((r) => r.slice(0, 10)), ["2026-01-05", "2026-01-07"]);
  });

  test("rebuild keeps the old file as a copy; a run already going on is not disturbed", (t) => {
    const { data, transcript, run, rows, file } = setup(t);
    transcript("a.jsonl", [answer("2026-01-05T10:00:00Z", "claude-haiku-4-5", { input_tokens: 1 })]);
    run();
    writeFileSync(path.join(data, "claude_token_usage.csv"), "date\n2026-01-01,old\n");
    writeFileSync(path.join(data, ".token_daily_stats.lock"), "1");
    run("rebuild");
    assert.deepEqual(rows(), ["2026-01-01,old"]);
    assert.match(file("token_daily_stats.log"), /skipped: already running/);
    rmSync(path.join(data, ".token_daily_stats.lock"));
    run("rebuild");
    assert.match(rows()[0], /^2026-01-05,/);
    const [copy] = readdirSync(data).filter((name) => name.includes(".bak_"));
    assert.match(file(copy), /2026-01-01,old/);
  });
});
