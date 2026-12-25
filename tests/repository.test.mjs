// Things that have to agree with each other: options, translations and
// documentation, version and changelog, and the pins of the weekly update.
import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { chmodSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, test } from "node:test";
import { REPO, ROOTFS, read, readYaml, repoPath, table } from "./helpers/repo.mjs";

const config = readYaml("addon/config.yaml");
const OPTIONS = Object.keys(config.options).sort();
const LANGUAGES = readdirSync(repoPath("addon/translations"));
const translation = (file) => readYaml("addon/translations", file).configuration;
const changelog = read("addon/CHANGELOG.md");
const dockerfile = read("addon/Dockerfile");
const files = (dir) => readdirSync(dir, { recursive: true, withFileTypes: true }).filter((e) => e.isFile()).map((e) => path.join(e.parentPath, e.name));

describe("options", () => {
  test("every option has a default and a type", () => {
    assert.deepEqual(Object.keys(config.schema).sort(), OPTIONS);
    for (const [name, type] of Object.entries(config.schema)) {
      if (type === "bool") assert.equal(typeof config.options[name], "boolean", name);
    }
    assert.match(config.schema.anthropic_auth_token, /^password/, "shown as a password field");
  });
  for (const file of LANGUAGES) {
    test(`${file}: name and description for every option, none left over`, () => {
      const texts = translation(file);
      assert.deepEqual(Object.keys(texts).sort(), OPTIONS);
      for (const [name, { name: title, description }] of Object.entries(texts)) assert.ok(title && description, name);
    });
  }
  test("the README table has every option with its real default", () => {
    const rows = table(read("README.md"), "## Configuration");
    assert.deepEqual(rows.map(([name]) => name).sort(), OPTIONS);
    for (const [name, , value] of rows) {
      const real = config.options[name];
      assert.equal(value, real === "" ? "empty" : typeof real === "object" ? JSON.stringify(real) : String(real), name);
    }
  });

  const documented = () => [...read("addon/DOCS.md").split("## Options")[1].split("\n## ")[0].matchAll(/^- \*\*(.+?)\*\*/gm)].map((m) => m[1]);
  test("DOCS.md lists only options that exist", () => {
    const titles = Object.values(translation("en.yaml")).map((t) => t.name);
    for (const title of documented()) assert.ok(titles.includes(title), title);
  });
  test("DOCS.md lists every option", { expectFailure: { label: "Agent view (agent_view) is missing", match: /Agent view/ } }, () => {
    const titles = Object.values(translation("en.yaml")).map((t) => t.name);
    assert.deepEqual(titles.filter((title) => !documented().includes(title)), []);
  });

  test("the scripts read every option, and no other", () => {
    const code = files(path.join(ROOTFS, "etc/s6-overlay")).map((f) => read(path.relative(REPO, f))).join("\n");
    const used = new Set([...code.matchAll(/bashio::config(?:\.\w+)? '([^']+)'/g)].map((m) => m[1]));
    assert.deepEqual([...used].sort(), OPTIONS);
  });
});

describe("version and changelog", () => {
  const entries = changelog.split(/^## /m).slice(1).map((entry) => {
    const [version, ...rest] = entry.split("\n");
    return { version, date: rest.join("\n").match(/^\n<sub>(\d{4}-\d\d-\d\d)<\/sub>\n/)?.[1], text: rest.join("\n") };
  });
  // Versions up to 0.1.11 are by the original author and have no date
  const own = entries.slice(0, entries.findIndex((e) => e.version === "0.1.11"));
  const number = (version) => version.split(".").reduce((sum, part) => sum * 1000 + Number(part), 0);

  test("the newest entry is the version of the add-on", () => {
    assert.match(config.version, /^\d+\.\d+\.\d+$/);
    assert.equal(entries[0].version, config.version);
  });
  test("each version has a date and a text, newest first, none twice", () => {
    assert.ok(own.length > 10);
    for (const { version, date, text } of own) assert.ok(date && /^- /m.test(text), version);
    for (let i = 1; i < own.length; i++) {
      assert.ok(number(own[i].version) < number(own[i - 1].version), `${own[i - 1].version} above ${own[i].version}`);
      assert.ok(own[i].date <= own[i - 1].date, `date of ${own[i].version}`);
    }
  });

  // Runs release.sh in a copy, with a gh that knows no release yet
  function release(t, { version, text, exists = false }) {
    const dir = mkdtempSync(path.join(tmpdir(), "hcc-release-"));
    t.after(() => rmSync(dir, { recursive: true, force: true }));
    mkdirSync(path.join(dir, "addon"));
    mkdirSync(path.join(dir, "bin"));
    writeFileSync(path.join(dir, "addon/config.yaml"), `name: x\nversion: ${version}\n`);
    writeFileSync(path.join(dir, "addon/CHANGELOG.md"), text);
    writeFileSync(path.join(dir, "bin/gh"), `#!/bin/sh\nif [ "$2" = view ]; then exit ${exists ? 0 : 1}; fi\nfor arg; do printf '%s\\037' "$arg"; done >> "${dir}/calls"\n`);
    chmodSync(path.join(dir, "bin/gh"), 0o755);
    const { status, stdout } = spawnSync("bash", [repoPath(".github/scripts/release.sh"), "abc123"],
      { cwd: dir, encoding: "utf8", env: { PATH: `${dir}/bin:/usr/bin:/bin`, LANG: "C.UTF-8" } });
    let created = null;
    try { created = readFileSync(path.join(dir, "calls"), "utf8").split("\x1f").slice(0, -1); } catch { /* not called */ }
    return { status, stdout, created, notes: created?.[created.indexOf("--notes") + 1] };
  }

  test("the GitHub release has the entry of this version and nothing of the next one", (t) => {
    const { status, created, notes } = release(t, { version: config.version, text: changelog });
    assert.equal(status, 0);
    assert.deepEqual(created.slice(0, 7), ["release", "create", `v${config.version}`, "--target", "abc123", "--title", config.version]);
    assert.ok(notes.startsWith(entries[0].text.trim()));
    assert.ok(!notes.includes(`## ${entries[1].version}`));
  });
  test("a version that only starts the same is not mixed up", (t) => {
    const text = "## 0.1.20\n\nlong\n\n## 0.1.2\n\nshort\n";
    assert.match(release(t, { version: "0.1.2", text }).notes, /^short\n/);
  });
  test("no entry: no release; release exists: nothing to do", (t) => {
    const missing = release(t, { version: "9.9.9", text: changelog });
    assert.deepEqual([missing.status, missing.created], [1, null]);
    const existing = release(t, { version: config.version, text: changelog, exists: true });
    assert.deepEqual([existing.status, existing.created], [0, null]);
  });
});

describe("weekly update: what its sed commands look for is there exactly once", () => {
  const once = (text, pattern) => {
    const found = [...text.matchAll(pattern)];
    assert.equal(found.length, 1, String(pattern));
    return found[0][1];
  };

  test("Claude Code version in the Dockerfile and the README", () => {
    const pinned = once(dockerfile, /^ARG CLAUDE_CODE_VERSION=(\d+\.\d+\.\d+)$/gm);
    assert.equal(once(read("README.md"), /\(currently \*\*([0-9.]*)\*\*\)/g), pinned);
  });
  test("version line in config.yaml", () => {
    assert.equal(once(read("addon/config.yaml"), /^version: (.*)$/gm), config.version);
  });
  test("PACKAGES_STAMP belongs to packages.txt, or devices keep old packages", () => {
    const hash = createHash("sha256").update(read("addon/packages.txt")).digest("hex").slice(0, 12);
    assert.equal(once(dockerfile, /^ARG PACKAGES_STAMP=(.*)$/gm), hash);
  });
  test("DOCS_STAMP belongs to docs/, or devices keep old docs", (t) => {
    const git = spawnSync("git", ["-C", REPO, "rev-parse", "HEAD:docs"], { encoding: "utf8" });
    if (git.status !== 0) return t.skip("no git checkout");
    assert.equal(once(dockerfile, /^ARG DOCS_STAMP=(.*)$/gm), git.stdout.trim());
  });
});

describe("syntax", () => {
  const shell = [...files(ROOTFS), ...files(repoPath(".github/scripts")), ...files(repoPath("examples"))]
    .map((file) => path.relative(REPO, file)).filter((file) => !file.includes("__pycache__") && /^#!.*(bash|bashio|\/sh)\n|^# shellcheck shell=bash/.test(read(file)));
  test("shell scripts", () => {
    assert.ok(shell.length >= 15, `only ${shell.length} scripts found`);
    for (const file of shell) {
      const { status, stderr } = spawnSync(/^#!\/bin\/sh/.test(read(file)) ? "sh" : "bash", ["-n", repoPath(file)], { encoding: "utf8" });
      assert.equal(status, 0, `${file}: ${stderr}`);
    }
  });
  test("browser scripts and examples", () => {
    const scripts = [...files(path.join(ROOTFS, "usr/share/ttyd-addon")), ...files(repoPath("examples"))].filter((f) => f.endsWith(".js"));
    assert.ok(scripts.length >= 5);
    for (const file of scripts) execFileSync(process.execPath, ["--check", file]);
  });
});
