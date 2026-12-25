// Runs the shell scripts of addon/rootfs in a temporary directory.
//
// The scripts use fixed paths (/data, /root, /etc, /homeassistant, ...) and
// may run on a machine where these exist, for example inside the add-on
// itself. So a copy runs in which every absolute path in the code points into
// the sandbox. Texts in here-documents stay as they are. Three guards keep the
// real system out:
//   - a script with an absolute path that was not moved is refused,
//   - rm, ln, cp, mkdir and touch refuse paths outside the sandbox,
//   - the programs that reach other systems (curl, tmux, ttyd, claude, apk, ...)
//     are always stubs that only record their call.
import { spawnSync } from "node:child_process";
import { chmodSync, cpSync, existsSync, lstatSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { ROOTFS } from "./repo.mjs";

// An absolute path begins after a space, a quote, = ( < or >, but `~ /x/` is a
// pattern of awk; /dev/null is no danger
const ABSOLUTE = /(^|(?<!~)[\s"'=<>(])\/(?!dev\/)(?=[a-z])/g;
// A slash within a path, a URL, ${variable}/ or an escaped one in a pattern begins none
const LEFT_OVER = /(?<![\w./}\\]|~ )\/(?!dev\/)[a-z]/;
const STUBS = ["apk", "claude", "curl", "gh", "halt", "mosquitto_pub", "node", "sleep", "tmux", "ttyd"];

export const TOKEN = "made-up-supervisor-token";

// Moves the absolute paths in the code of a script into root
export function relocate(script, root) {
  const lines = script.split("\n");
  let end = null;
  return lines.map((line, index) => {
    if (end !== null) {
      if (line === end) end = null;
      return line;
    }
    if (/^\s*#/.test(line)) return line;
    end = line.match(/<<\s*'?(\w+)'?/)?.[1] ?? null;
    // The mark keeps root, itself an absolute path, from being moved again
    const moved = line.replace(ABSOLUTE, "$1\0/");
    if (LEFT_OVER.test(moved.replaceAll("\0", "ROOT"))) throw new Error(`line ${index + 1} still has a real path: ${line}`);
    return moved.replaceAll("\0", root);
  }).join("\n");
}

// What bashio offers, reading the options from a file instead of the Supervisor.
// The shell options are those of /usr/bin/bashio.
const prelude = (root) => `
echo "$$" > "${root}/stub/pid"
for guarded in rm ln cp mkdir touch; do
  eval "\${guarded}() {
    local arg
    for arg in \\"\\$@\\"; do
      case \\"\\$arg\\" in -*|'${root}'/*) ;; *) echo \\"refused: \${guarded} \\$arg\\" >&2; exit 97 ;; esac
    done
    command \${guarded} \\"\\$@\\"
  }"
done
bashio::log.info() { echo "INFO: $*"; }
bashio::log.warning() { echo "WARNING: $*"; }
bashio::log.fatal() { echo "FATAL: $*"; }
bashio::exit.nok() { bashio::log.fatal "$*"; exit 1; }
bashio::debug() { return 1; }
bashio::fs.file_exists() { [[ -f "$1" ]]; }
bashio::config() {
  local value
  value=$(jq -r --arg key "$1" '.[$key] | if type == "array" then .[] else . end' "${root}/stub/options.json")
  printf '%s' "$value"
}
bashio::config.has_value() { local value; value=$(bashio::config "$1"); [[ "$value" != null && -n "$value" ]]; }
bashio::config.true() { [[ "$(bashio::config "$1")" == true ]]; }
bashio::services.available() { [[ -f "${root}/stub/service-$1.json" ]]; }
bashio::services() { jq -j --arg key "$2" '.[$key]' "${root}/stub/service-$1.json"; }
bashio::app.ingress_port() { echo 8099; }
set -o errexit -o errtrace -o nounset -o pipefail
shopt -s inherit_errexit
`;

export class Sandbox {
  constructor(t) {
    this.root = realpathSync(mkdtempSync(path.join(tmpdir(), "hcc-test-")));
    t.after(() => rmSync(this.root, { recursive: true, force: true }));
    for (const dir of ["data", "etc/profile.d", "homeassistant", "root", "run", "share", "stub/bin", "tmp", "usr/bin", "var/run/s6/container_environment"]) {
      mkdirSync(this.path(dir), { recursive: true });
    }
    this.options({});
    for (const name of STUBS) this.stub(name);
  }

  path(...parts) { return path.join(this.root, ...parts); }
  exists(file) { return existsSync(this.path(file)); }
  isLink(file) { return lstatSync(this.path(file)).isSymbolicLink(); }
  // Content of a file with the paths as the add-on would write them
  read(file) { return this.real(readFileSync(this.path(file), "utf8")); }
  json(file) { return JSON.parse(this.read(file)); }
  real(text) { return text.replaceAll(this.root, ""); }
  write(file, content) {
    mkdirSync(path.dirname(this.path(file)), { recursive: true });
    writeFileSync(this.path(file), typeof content === "string" ? content : JSON.stringify(content));
  }

  // The app options as the Supervisor would hand them over
  options(values) { this.write("stub/options.json", values); }
  service(name, values) { this.write(`stub/service-${name}.json`, values); }

  // A program that records its call; body (bash) decides what it does
  stub(name, body = "", file = `stub/bin/${name}`) {
    this.write(file, `#!/usr/bin/env bash
{ printf '%s\\x1f' "${name}" "$@"; printf '\\x1e'; } >> "${this.root}/stub/calls"
${body}
`);
    chmodSync(this.path(file), 0o755);
  }

  // [[program, argument, ...], ...] in the order of the calls
  calls(name) {
    if (!this.exists("stub/calls")) return [];
    const all = this.read("stub/calls").split("\x1e").slice(0, -1).map((call) => call.split("\x1f").slice(0, -1));
    return name ? all.filter((call) => call[0] === name).map((call) => call.slice(1)) : all;
  }

  // Runs a script of addon/rootfs. bashio: true for the s6 scripts.
  run(script, { args = [], env = {}, input = "", bashio = true, cwd = "homeassistant" } = {}) {
    const copy = `stub/scripts/${script}`;
    this.write(copy, relocate(readFileSync(path.join(ROOTFS, script), "utf8"), this.root));
    this.write("stub/prelude.sh", bashio ? prelude(this.root) : "");
    const result = spawnSync("bash", ["-c", 'source "$1"; script=$2; shift 2; source "$script" "$@"', "bash",
      this.path("stub/prelude.sh"), this.path(copy), ...args], {
      cwd: this.path(cwd), input, encoding: "utf8", timeout: 30_000,
      env: { PATH: `${this.path("stub/bin")}:/usr/local/bin:/usr/bin:/bin`, HOME: this.path("root"), LANG: "C.UTF-8", SUPERVISOR_TOKEN: TOKEN, ...env },
    });
    if (result.error) throw result.error;
    if (result.status === 97) throw new Error(result.stderr);
    return { status: result.status, signal: result.signal, stdout: this.real(result.stdout), stderr: this.real(result.stderr), output: this.real(result.stdout + result.stderr) };
  }

  // The environment a shell gets from /etc/profile.d/claude.sh
  profile() {
    const result = spawnSync("bash", ["-c", 'source "$1" && env -0', "bash", this.path("etc/profile.d/claude.sh")],
      { cwd: this.path("tmp"), encoding: "utf8", env: { PATH: "/usr/bin:/bin" } });
    if (result.status !== 0) throw new Error(result.stderr);
    return Object.fromEntries(result.stdout.split("\0").filter(Boolean).map((line) => {
      const at = line.indexOf("=");
      return [line.slice(0, at), this.real(line.slice(at + 1))];
    }));
  }

  copyRootfs(file) { cpSync(path.join(ROOTFS, file), this.path(file), { recursive: true }); }
}
