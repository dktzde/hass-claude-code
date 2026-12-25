// Paths and readers for the files of this repository.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import path from "node:path";

export const REPO = path.resolve(import.meta.dirname, "../..");
export const ROOTFS = path.join(REPO, "addon/rootfs");
export const repoPath = (...parts) => path.join(REPO, ...parts);
export const read = (...parts) => readFileSync(repoPath(...parts), "utf8");

// Node.js has no YAML parser; python3 with PyYAML is also in the add-on image.
export function readYaml(...parts) {
  const code = "import json, sys, yaml; print(json.dumps(yaml.safe_load(sys.stdin)))";
  return JSON.parse(execFileSync("python3", ["-I", "-c", code], { input: read(...parts), encoding: "utf8" }));
}

// Rows (lists of cells) of the first Markdown table after a heading
export function table(markdown, heading) {
  const section = markdown.split(`\n${heading}\n`)[1];
  if (!section) throw new Error(`no heading "${heading}"`);
  const rows = section.split(/\n#+ /)[0].split("\n").filter((line) => line.startsWith("|"));
  return rows.slice(2).map((row) => row.split("|").slice(1, -1).map((cell) => cell.trim().replace(/^`(.*)`$/, "$1")));
}

// Names of the MCP tools as registered in index.ts
export const toolNames = () =>
  [...read("addon/mcp-server/src/index.ts").matchAll(/server\.tool\(\s*'([^']+)'/g)].map((m) => m[1]);
