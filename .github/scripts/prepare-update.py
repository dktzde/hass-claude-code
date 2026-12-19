#!/usr/bin/env python3
"""Prepares a pull request for an update that the weekly "Update add-on"
only reports as an issue: a new major version of an npm package of the MCP
server, or a new base image. Used by .github/workflows/prepare-update-run.yml;
run from the repository root.

  plan ISSUE OUT [--force]  read the issue, look up the current versions and
                            the open pull requests, decide what to do:
                            OUT/plan.json
  apply OUT RUN_URL         change the files on a new branch: one commit per
                            update and a release commit (minor version):
                            OUT/apply.json, OUT/update.patch
  report OUT RESULTS        compare the test results of main and of the update
                            for each architecture, rate the risk:
                            OUT/body.md (pull request text), OUT/risk.json
  coderabbit PR             ask CodeRabbit for a review 70 minutes after the
                            last pull request of the owner at the earliest,
                            wait for it and note the outcome in the PR text

Needs git, docker (plan, apply), and gh with GH_TOKEN and GH_REPO.
"""
import argparse
import difflib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

NPM_TITLE = "New major versions of npm packages"
BASE_TITLE = "Base image:"  # prefix: "… new version" or "… end of support"
LABEL = "prepared-update"
SUPERSEDED = "superseded"
MCP = Path("addon/mcp-server")
REGISTRY = os.environ.get("NPM_REGISTRY", "https://registry.npmjs.org")
CODERABBIT_SLOT = timedelta(minutes=70)
BUDGET_MINUTES = 285  # the coderabbit job may run 300 minutes
BODY_LIMIT = 60000
CR_START = "<!-- coderabbit -->"
CR_END = "<!-- /coderabbit -->"
# One marker per finding in a CodeRabbit review body (new and old layout)
CR_FINDING = re.compile(r"<!-- (?:cr-comment:v1|actionable-inline):[\w-]+ -->")


# --- helpers ---------------------------------------------------------------

def run(cmd, check=True, input=None, env=None):
    result = subprocess.run(cmd, capture_output=True, text=True, input=input,
                            env={**os.environ, **(env or {})})
    if check and result.returncode != 0:
        raise SystemExit(f"::error::{' '.join(cmd[:4])} … failed ({result.returncode}): "
                         f"{(result.stderr or result.stdout).strip()[-1500:]}")
    return result.stdout


def gh_json(args):
    return json.loads(run(["gh", *args]) or "null")


def fetch(url, as_json=True):
    request = urllib.request.Request(url, headers={"User-Agent": "prepare-update", "Accept": "*/*"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                data = response.read().decode()
            return json.loads(data) if as_json else data
        except urllib.error.HTTPError as err:
            if err.code == 404:
                return None
            if attempt == 2:
                raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(5 * (attempt + 1))
    return None


def output(**values):
    path = os.environ.get("GITHUB_OUTPUT")
    for key, value in values.items():
        print(f"{key}={value}")
        if path:
            with open(path, "a") as f:
                f.write(f"{key}={value}\n")


def summary(text):
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a") as f:
            f.write(text + "\n")


def load_json(path, default=None):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return default


def read_text(path, default=None):
    try:
        return Path(path).read_text()
    except OSError:
        return default


def version_tuple(version):
    match = re.match(r"v?(\d+)\.(\d+)\.(\d+)", str(version))
    return tuple(int(x) for x in match.groups()) if match else None


def caret_range(version):
    """The range that follows a version within its major line, as npm writes it."""
    major, minor, _ = version_tuple(version)
    return f"^{major}.0.0" if major > 0 else f"^0.{minor}.0"


def line_key(version):
    """Comparable release line: (major,) or (0, minor) for 0.x."""
    major, minor, _ = version_tuple(version)
    return (major,) if major > 0 else (0, minor)


def line_of(version):
    major, minor, _ = version_tuple(version)
    return f"{major}" if major > 0 else f"0.{minor}"


def satisfies(version, spec):
    """Minimal semver range check (||, spaces, ^ ~ >= > <= < =, x-ranges and
    partial versions), enough for engines and peerDependencies."""
    v = version_tuple(version)
    if v is None or not spec or spec.strip() in ("*", "x", ""):
        return True

    def partial(text):
        parts = [p for p in re.split(r"\.", text.strip().lstrip("v=")) if p not in ("", "x", "X", "*")]
        return [int(p) for p in parts if p.isdigit()]

    def bound(parts, upper=False):
        if upper:
            if not parts:
                return (10 ** 9, 0, 0)
            bumped = parts[:-1] + [parts[-1] + 1]
            return tuple(bumped + [0] * (3 - len(bumped)))
        return tuple(parts + [0] * (3 - len(parts)))

    def comparator(token):
        match = re.match(r"(\^|~|>=|<=|>|<|=)?\s*(.*)", token)
        op, rest = match.group(1) or "", match.group(2)
        parts = partial(rest)
        if op == "^":
            low = bound(parts)
            if parts and parts[0] > 0:
                high = (parts[0] + 1, 0, 0)
            elif len(parts) > 1 and parts[1] > 0:
                high = (0, parts[1] + 1, 0)
            else:
                high = bound(parts, upper=True)
            return low <= v < high
        if op == "~":
            low = bound(parts)
            high = bound(parts[:2] if len(parts) > 1 else parts, upper=True)
            return low <= v < high
        if op == ">=":
            return v >= bound(parts)
        if op == ">":
            return v >= bound(parts, upper=True) if len(parts) < 3 else v > bound(parts)
        if op == "<=":
            return v < bound(parts, upper=True) if len(parts) < 3 else v <= bound(parts)
        if op == "<":
            return v < bound(parts)
        if len(parts) < 3:  # "20" or "20.x" means the whole line
            return bound(parts) <= v < bound(parts, upper=True)
        return v == bound(parts)

    for alternative in spec.split("||"):
        alternative = re.sub(r"(\^|~|>=|<=|>|<|=)\s+", r"\1", alternative.strip())
        if " - " in alternative:
            low, high = alternative.split(" - ", 1)
            if bound(partial(low)) <= v < bound(partial(high), upper=True):
                return True
            continue
        if all(comparator(t) for t in alternative.split() or ["*"]):
            return True
    return False


def lockfile_version(name, lockfile=MCP / "pnpm-lock.yaml"):
    """The installed version of a direct dependency (pnpm lockfile, importers)."""
    in_importers = found = False
    for line in Path(lockfile).read_text().splitlines():
        if line.startswith("importers:"):
            in_importers = True
        elif line.startswith("packages:"):
            break
        elif in_importers and line.strip().strip("'\":") == name and line.startswith("      ") \
                and not line.startswith("        "):
            found = True
        elif found and line.startswith("        version:"):
            return line.split(":", 1)[1].strip().split("(")[0]
    return None


def lockfile_versions(text):
    """The "name@version" keys of a pnpm lockfile, without peer suffixes."""
    return set(re.findall(r"^  '?([^ '(]+@[0-9][^ '(:]*)", text, re.M))


def repo_url(doc):
    url = (doc.get("repository") or {}).get("url", "") if isinstance(doc.get("repository"), dict) \
        else str(doc.get("repository") or "")
    # Repository names may contain dots (owner/tool.js); only a final .git goes
    match = re.search(r"github\.com[/:]([^/]+)/([^/#?]+?)(?:\.git)?(?:[/#?].*)?$", url)
    return f"https://github.com/{match.group(1)}/{match.group(2)}" if match else None


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def next_minor(version):
    major, minor, _ = version_tuple(version)
    return f"{major}.{minor + 1}.0"


def addon_version():
    return re.search(r"^version: (\S+)", Path("addon/config.yaml").read_text(), re.M).group(1)


def unified(before, after, name, limit=80):
    lines = list(difflib.unified_diff(before.splitlines(), after.splitlines(), f"main/{name}", f"update/{name}",
                                      lineterm="", n=2))
    if len(lines) > limit:
        lines = lines[:limit] + [f"… {len(lines) - limit} more lines"]
    return "\n".join(lines)


# --- plan --------------------------------------------------------------------

def plan_npm(body, plan):
    package = json.loads((MCP / "package.json").read_text())
    dev = package.get("devDependencies", {})
    deps = {**package.get("dependencies", {}), **dev}
    named = re.findall(r"^- `([^`]+)` \S+ \(allowed `[^`]+`\): (?:new major version|the add-on image runs)",
                       body, re.M)
    node_major = None
    match = re.search(r"^nodejs-(\d+)\.", read_text("addon/packages.txt", ""), re.M)
    if match:
        node_major = int(match.group(1))
    updates = []
    for name in dict.fromkeys(named):
        if name not in deps:
            plan["notes"].append(f"`{name}` is named in the issue but is no dependency of the MCP server.")
            continue
        doc = fetch(f"{REGISTRY}/{name.replace('/', '%2F')}")
        if not doc:
            raise SystemExit(f"::error::Could not read {name} from the npm registry")
        stable = [v for v in doc.get("versions", {}) if re.fullmatch(r"\d+\.\d+\.\d+", v)]
        stable.sort(key=version_tuple)
        if name == "@types/node":
            if node_major is None:
                plan["notes"].append("`@types/node`: the Node.js version of the image is unknown.")
                continue
            line = [v for v in stable if version_tuple(v)[0] == node_major]
            if not line:
                continue
            target = line[-1]
        else:
            target = doc.get("dist-tags", {}).get("latest")
            if not re.fullmatch(r"\d+\.\d+\.\d+", str(target)):
                # A prerelease on "latest": the newest stable release instead
                target = stable[-1] if stable else None
            if not target:
                continue
            current = lockfile_version(name) or deps[name].lstrip("^~=v")
            if version_tuple(current) and line_key(target) <= line_key(current):
                plan["notes"].append(f"`{name}`: the newest stable release {target} is no newer major version "
                                     f"than the installed {current}.")
                continue
        target_range = caret_range(target)
        if deps[name] == target_range:
            plan["notes"].append(f"`{name}` already allows `{target_range}`.")
            continue
        info = doc["versions"].get(target, {})
        installed = lockfile_version(name)
        updates.append({
            "type": "npm", "name": name, "dev": name in dev, "range_from": deps[name], "range_to": target_range,
            "version_from": installed, "version_to": target, "line_from": line_of(installed or deps[name].lstrip("^~")),
            "line_to": line_of(target), "engines_node": (info.get("engines") or {}).get("node"),
            "peer_dependencies": info.get("peerDependencies") or {}, "repository": repo_url(doc),
            "released": (doc.get("time") or {}).get(target, "")[:10],
        })
    # Packages that name an updated package as a peer must accept its new version
    for update in updates:
        for other in deps:
            if other == update["name"]:
                continue
            installed = lockfile_version(other)
            doc = fetch(f"{REGISTRY}/{other.replace('/', '%2F')}") if installed else None
            peers = ((doc or {}).get("versions", {}).get(installed, {}) or {}).get("peerDependencies") or {}
            if update["name"] in peers:
                update.setdefault("peers_of_others", []).append({
                    "package": f"{other}@{installed}", "range": peers[update["name"]],
                    "ok": satisfies(update["version_to"], peers[update["name"]])})
    if not updates:
        return
    plan["updates"] = updates
    plan["branch"] = "auto/npm-" + "-".join(f"{slug(u['name'])}-{u['line_to']}" for u in updates)
    names = ", ".join(f"{u['name']} to version {u['line_to']}" for u in updates)
    plan["title"] = f"chore(mcp-server): update {names}"


def plan_base(plan):
    dockerfile = Path("addon/Dockerfile").read_text()
    current = re.search(r"^FROM ghcr\.io/hassio-addons/base:(\S+)", dockerfile, re.M).group(1)
    builder = re.search(r"^FROM alpine:(\S+) AS mcp-builder", dockerfile, re.M).group(1)
    release = gh_json(["release", "view", "--repo", "hassio-addons/app-base", "--json", "tagName,url"])
    latest = release["tagName"].lstrip("v")
    if not re.fullmatch(r"\d+\.\d+\.\d+", latest):
        raise SystemExit(f"::error::Unexpected base image release tag {release['tagName']}")
    if version_tuple(latest) <= version_tuple(current):
        plan["reason"] = (f"There is no newer base image than {current}; the issue is about the support dates "
                          "only. Nothing to prepare until a new base image is out.")
        return
    image = f"ghcr.io/hassio-addons/base:{latest}"
    alpine = run(["docker", "run", "--rm", "--entrypoint", "cat", image, "/etc/alpine-release"]).strip()
    if not re.fullmatch(r"\d+\.\d+(\.\d+)?", alpine):
        raise SystemExit(f"::error::Could not read the Alpine version of {image}")
    notes = []
    for item in gh_json(["api", "repos/hassio-addons/app-base/releases?per_page=50"]) or []:
        tag = (item.get("tag_name") or "").lstrip("v")
        if version_tuple(tag) and version_tuple(current) < version_tuple(tag) <= version_tuple(latest):
            notes.append({"tag": item["tag_name"], "url": item.get("html_url"), "body": item.get("body") or ""})
    notes.sort(key=lambda n: version_tuple(n["tag"]))
    alpine_line = ".".join(alpine.split(".")[:2])
    plan["updates"] = [{
        "type": "base", "name": "base image", "version_from": current, "version_to": latest,
        "alpine_from": builder, "alpine_to": alpine_line, "alpine_full": alpine, "release_notes": notes,
        "compare_url": f"https://github.com/hassio-addons/app-base/compare/v{current}...v{latest}",
    }]
    plan["branch"] = f"auto/base-image-{latest}"
    alpine_text = f", Alpine {alpine_line}" if alpine_line != builder else ""
    plan["title"] = f"chore(addon): base image {latest}{alpine_text}"


def pull_requests(**filters):
    args = ["pr", "list", "--state", filters.get("state", "all"), "--limit", "50",
            "--json", "number,state,headRefName,headRepositoryOwner,labels,url,mergedAt,closedAt"]
    if "head" in filters:
        args += ["--head", filters["head"]]
    if "label" in filters:
        args += ["--label", filters["label"]]
    # Only branches of this repository: a fork may use the same branch name
    owner = os.environ.get("GH_REPO", "/").split("/")[0]
    return [pr for pr in gh_json(args) or []
            if (pr.get("headRepositoryOwner") or {}).get("login", owner) == owner]


def mergeable(number):
    state = "UNKNOWN"
    for _ in range(6):
        state = gh_json(["pr", "view", str(number), "--json", "mergeable"]).get("mergeable", "UNKNOWN")
        if state != "UNKNOWN":
            break
        time.sleep(10)
    return state


MARKER = re.compile(r"<!-- prepared-update (\{.*?\}) -->")


def marker_of(plan):
    """What a prepared PR updates, kept as a comment in its text."""
    if plan["kind"] == "base":
        return {"kind": "base", "packages": {"base image": plan["updates"][0]["version_to"]}}
    return {"kind": "npm", "packages": {u["name"]: u["version_to"] for u in plan["updates"]}}


def read_marker(body):
    match = MARKER.search(body)
    try:
        return json.loads(match.group(1)) if match else None
    except ValueError:
        return None


def cmd_plan(args):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    issue = gh_json(["issue", "view", str(args.issue), "--json", "number,title,body,state,url"])
    plan = {"issue": issue["number"], "issue_url": issue["url"], "issue_title": issue["title"],
            "action": "skip", "reason": "", "notes": [], "updates": [], "supersede": [],
            "base_sha": run(["git", "rev-parse", "HEAD"]).strip(), "version_from": addon_version()}
    plan["version_to"] = next_minor(plan["version_from"])
    if issue["state"] != "OPEN":
        plan["reason"] = "The issue is closed."
    elif issue["title"] == NPM_TITLE:
        plan["kind"] = "npm"
        plan_npm(issue["body"] or "", plan)
        if not plan["updates"] and not plan["reason"]:
            plan["reason"] = "No package in the issue needs a new major version any more."
    elif issue["title"].startswith(BASE_TITLE):
        plan["kind"] = "base"
        plan_base(plan)
    else:
        plan["reason"] = f"\"{issue['title']}\" is not an update this workflow prepares (only npm majors and the base image)."

    if plan["updates"]:
        plan["title"] += f" ({plan['version_to']})"
        plan["action"] = "prepare"
        history = pull_requests(head=plan["branch"])
        # The open PR decides; the closed ones only matter without one
        open_prs = [pr for pr in history if pr["state"] == "OPEN"]
        merged = [pr for pr in history if pr["state"] == "MERGED"]
        rejected = sorted((pr for pr in history if pr["state"] == "CLOSED"
                           and SUPERSEDED not in {label["name"] for label in pr.get("labels", [])}),
                          key=lambda pr: pr.get("closedAt") or "", reverse=True)
        if open_prs:
            pr = open_prs[0]
            state = mergeable(pr["number"])
            if state == "CONFLICTING":
                plan["supersede"].append(pr["number"])
                plan["notes"].append(f"#{pr['number']} has conflicts with main, so it is prepared again.")
            else:
                plan.update(action="skip", reason=f"#{pr['number']} is open for this update ({state.lower()}).")
        elif merged and not args.force:
            plan.update(action="skip", reason=f"#{merged[0]['number']} with this update is merged already.")
        elif rejected and not args.force:
            plan.update(action="skip", reason=(
                f"#{rejected[0]['number']} with this update was closed without merging on "
                f"{(rejected[0].get('closedAt') or '')[:10]}. Run the workflow by hand with \"force\" to prepare "
                "it again."))
        if plan["action"] == "prepare":
            # Other open PRs of this workflow that this plan replaces: an older
            # version of the base image, or npm updates of packages this plan
            # updates too (the marker in their text says which)
            mine = marker_of(plan)
            for pr in gh_json(["pr", "list", "--state", "open", "--label", LABEL, "--limit", "50",
                               "--json", "number,headRefName,isCrossRepository,body"]) or []:
                if pr.get("isCrossRepository") or pr["headRefName"] == plan["branch"]:
                    continue
                theirs = read_marker(pr.get("body") or "")
                if not theirs or theirs.get("kind") != mine["kind"]:
                    continue
                if mine["kind"] == "base" or set(theirs.get("packages", {})) <= set(mine["packages"]):
                    plan["supersede"].append(pr["number"])
                    plan["notes"].append(f"#{pr['number']} prepared an older version of this update.")

    (out / "plan.json").write_text(json.dumps(plan, indent=1) + "\n")
    summary(f"### Issue #{plan['issue']}: {plan['issue_title']}\n")
    if plan["action"] == "prepare":
        summary(f"Prepares `{plan['branch']}`: {plan['title']}")
    else:
        summary(f"Nothing to prepare: {plan['reason']}")
    for note in plan["notes"]:
        summary(f"- {note}")
    output(action=plan["action"], branch=plan.get("branch", ""), version=plan["version_to"],
           base_sha=plan["base_sha"])


# --- apply -------------------------------------------------------------------

def regenerate_lockfile(directory=MCP):
    """Like the weekly workflow: from scratch, with the Alpine and the pnpm
    major of the builder stage. Returns pnpm's output."""
    dockerfile = Path("addon/Dockerfile").read_text()
    builder = re.search(r"^FROM (\S+) AS mcp-builder", dockerfile, re.M).group(1)
    pnpm_major = re.search(r"npm install -g pnpm@(\d+)", dockerfile).group(1)
    (directory / "pnpm-lock.yaml").unlink(missing_ok=True)
    host_id = f"{os.getuid()}:{os.getgid()}"
    script = (f"apk add --no-cache nodejs npm >/dev/null && npm install -g pnpm@{pnpm_major} >/dev/null 2>&1 && "
              "pnpm install --lockfile-only 2>&1 && chown \"$HOST_ID\" pnpm-lock.yaml")
    result = subprocess.run(["docker", "run", "--rm", "-v", f"{directory.resolve()}:/w", "-w", "/w", "-e",
                             f"HOST_ID={host_id}", builder, "sh", "-c", script], capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"::error::pnpm could not resolve the dependencies:\n{result.stdout[-3000:]}"
                         f"{result.stderr[-2000:]}")
    return result.stdout


def commit(message, files):
    run(["git", "add", *files])
    run(["git", "commit", "-q", "-m", message])
    return run(["git", "rev-parse", "--short", "HEAD"]).strip()


def runtime_versions(image):
    """Python and Node.js of the packages the add-on installs on this base image."""
    script = ("apk add --no-cache -q python3 nodejs > /dev/null 2>&1; "
              "python3 -c 'import platform; print(platform.python_version())'; node --version")
    lines = run(["docker", "run", "--rm", "--entrypoint", "sh", image, "-c", script], check=False).split()
    return (lines + ["?", "?"])[:2]


def cmd_apply(args):
    out = Path(args.out)
    plan = load_json(out / "plan.json")
    run(["git", "config", "user.name", "github-actions[bot]"])
    run(["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"])
    run(["git", "checkout", "-q", "-b", plan["branch"]])
    old_lock = (MCP / "pnpm-lock.yaml").read_text()
    result = {"commits": [], "pnpm_output": "", "pnpm_baseline": "", "lockfile_changes": [], "changelog": []}
    if any(u["type"] == "npm" for u in plan["updates"]):
        # pnpm's warnings for main, so the report shows only new ones
        baseline = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "pnpm-baseline"
        baseline.mkdir(parents=True, exist_ok=True)
        for name in ("package.json", "pnpm-workspace.yaml"):
            (baseline / name).write_text((MCP / name).read_text())
        result["pnpm_baseline"] = regenerate_lockfile(baseline)

    for update in plan["updates"]:
        if update["type"] == "npm":
            path = MCP / "package.json"
            package = json.loads(path.read_text())
            section = "devDependencies" if update["dev"] else "dependencies"
            package[section][update["name"]] = update["range_to"]
            path.write_text(json.dumps(package, indent=2) + "\n")
            result["pnpm_output"] += regenerate_lockfile()
            sha = commit(f"chore(mcp-server): update {update['name']} to version {update['line_to']} (automated)",
                         [str(path), str(MCP / "pnpm-lock.yaml")])
            result["commits"].append(sha)
            kind = "development tool" if update["dev"] else "npm package"
            result["changelog"].append(
                f"- Update the {kind} `{update['name']}` of the MCP server to version {update['line_to']} "
                f"(was {update['line_from']})")
        else:
            path = Path("addon/Dockerfile")
            text = path.read_text()
            text = re.sub(r"^FROM ghcr\.io/hassio-addons/base:\S+", f"FROM ghcr.io/hassio-addons/base:{update['version_to']}",
                          text, count=1, flags=re.M)
            text = re.sub(r"^FROM alpine:\S+ AS mcp-builder", f"FROM alpine:{update['alpine_to']} AS mcp-builder",
                          text, count=1, flags=re.M)
            path.write_text(text)
            packages = read_text("addon/packages.txt", "")
            old_python = (re.search(r"^python3-(\d+\.\d+)", packages, re.M) or [None, "?"])[1]
            old_node = (re.search(r"^nodejs-(\d+)", packages, re.M) or [None, "?"])[1]
            python, node = runtime_versions(f"ghcr.io/hassio-addons/base:{update['version_to']}")
            python_line = ".".join(python.split(".")[:2])
            node_major = node.lstrip("v").split(".")[0]
            update["runtime"] = {"python_from": old_python, "python_to": python_line,
                                 "node_from": old_node, "node_to": node_major}
            alpine = (f"Alpine {update['alpine_from']} → {update['alpine_to']}" if update["alpine_from"] != update["alpine_to"]
                      else f"Alpine {update['alpine_full']}")
            runtime = []
            runtime.append(f"Python {old_python} → {python_line}" if python_line != old_python else f"Python {python_line}")
            runtime.append(f"Node.js {old_node} → {node_major}" if node_major != old_node else f"Node.js {node_major}")
            sha = commit(f"chore(addon): base image {update['version_to']} (automated)", [str(path)])
            result["commits"].append(sha)
            result["changelog"].append(
                f"- Update the base image to {update['version_to']} (was {update['version_from']}): {alpine}, "
                f"{', '.join(runtime)}")

    new_lock = (MCP / "pnpm-lock.yaml").read_text()
    result["lockfile_changes"] = sorted(lockfile_versions(new_lock) - lockfile_versions(old_lock))

    config = Path("addon/config.yaml")
    config.write_text(re.sub(r"^version: .*$", f"version: {plan['version_to']}", config.read_text(), count=1, flags=re.M))
    entry = (f"## {plan['version_to']}\n\n<sub>{datetime.now(timezone.utc):%Y-%m-%d}</sub>\n\n"
             f"- **Automated update** by the GitHub Action \"Prepare update PR\" ([workflow run]({args.run_url})), "
             "merged after review\n" + "\n".join(result["changelog"]) + "\n\n")
    changelog = Path("addon/CHANGELOG.md")
    changelog.write_text(entry + changelog.read_text())
    result["commits"].append(commit(f"chore: release {plan['version_to']}", [str(config), str(changelog)]))
    result["changelog_entry"] = entry

    patch = run(["git", "format-patch", "--binary", "--stdout", f"{plan['base_sha']}..HEAD"])
    (out / "update.patch").write_text(patch)
    (out / "plan.json").write_text(json.dumps(plan, indent=1) + "\n")
    (out / "apply.json").write_text(json.dumps(result, indent=1) + "\n")
    summary("```\n" + run(["git", "log", "--stat", "--format=%h %s", f"{plan['base_sha']}..HEAD"]) + "```")


# --- report ------------------------------------------------------------------

LEVELS = {"low": 0, "medium": 1, "high": 2}
BADGE = {"low": "🟢 Low", "medium": "🟡 Medium", "high": "🔴 High"}


class Report:
    def __init__(self):
        self.findings = []  # (level, text)
        self.details = []  # (title, markdown)
        self.failed = False  # a build or test of the update failed
        self.incomplete = []  # architectures without a comparison with main

    def flag(self, level, text):
        if (level, text) not in self.findings:
            self.findings.append((level, text))

    def detail(self, title, text):
        if text.strip():
            self.details.append((title, text))

    @property
    def level(self):
        return max((lvl for lvl, _ in self.findings), key=LEVELS.get, default="low")


def mark(value):
    return {"success": "✅", "failure": "❌", "skipped": "–", "cancelled": "⚪"}.get(value, value or "–")


def compare_tree(before, after):
    files = {}
    for root in (before, after):
        if root.is_dir():
            for path in root.rglob("*"):
                if path.is_file():
                    files.setdefault(str(path.relative_to(root)), None)
    changed = []
    for name in sorted(files):
        a, b = read_text(before / name), read_text(after / name)
        if a != b:
            changed.append((name, a or "", b or ""))
    return changed


def compare_arch(arch, path, plan, report, rows):
    before, after = path / "before", path / "after"
    outcome = load_json(path / "outcome.json", {})
    checks_after = load_json(after / "checks.json", [])
    checks_before = load_json(before / "checks.json", [])
    failed_before = {c["name"] for c in checks_before if not c["ok"]}
    failed_after = [c for c in checks_after if not c["ok"]]
    passed = len(checks_after) - len(failed_after)

    rows["Build of the update"][arch] = mark(outcome.get("build_after"))
    rows["Build of main (for the comparison)"][arch] = mark(outcome.get("build_before"))
    rows["Image checks (`check-image.sh`)"][arch] = mark(outcome.get("check"))
    rows["AppArmor profile in enforce mode"][arch] = mark(outcome.get("apparmor"))
    rows["End-to-end test (`addon-test.py`)"][arch] = (
        f"{'✅' if checks_after and not failed_after else '❌'} {passed}/{len(checks_after)}" if checks_after else "–")

    for step, label in (("build_after", "The update does not build"), ("check", "The image checks fail"),
                        ("apparmor", "The AppArmor test fails")):
        if outcome.get(step) != "success":
            report.failed = True
            report.flag("high", f"{label} on {arch} ({outcome.get(step) or 'not run'}).")
    for check in failed_after:
        if check["name"] in failed_before:
            report.flag("medium", f"{arch}: \"{check['name']}\" fails, on main too (not caused by this update).")
        else:
            report.failed = True
            report.flag("high", f"{arch}: \"{check['name']}\" fails: {check['detail'][:300]}")
    if failed_after:
        report.detail(f"Failed checks ({arch})", "\n".join(f"- **{c['name']}**: {c['detail'][:1500]}"
                                                           for c in failed_after))
    if outcome.get("build_after") == "success" and not checks_after:
        report.failed = True
        report.flag("high", f"The end-to-end test of the update left no results on {arch}, so it is not validated.")
    if not checks_before or not checks_after:
        report.incomplete.append(arch)
        for row in COMPARE_ROWS:
            rows[row][arch] = "not compared"
        return

    def facts_missing(*names):
        return [n for n in names if read_text(before / n) is None or read_text(after / n) is None]

    for row, names in (("Docs index (files, sections, links)", ["docs-files.tsv"]),
                       ("Program versions", ["versions.json"]), ("System packages", ["apk.txt"]),
                       ("npm packages in the image", ["node-modules.txt"]),
                       ("bashio functions the add-on uses", ["bashio.json"])):
        if facts_missing(*names):
            rows[row][arch] = "not compared (facts missing)"
            report.incomplete.append(f"{arch}: {row}")

    def same_json(name, row, level, what):
        if facts_missing(name):
            rows[row][arch] = "not compared (facts missing)"
            report.incomplete.append(f"{arch}: {row}")
            return
        a, b = read_text(before / name, ""), read_text(after / name, "")
        if a == b:
            rows[row][arch] = "same"
            return
        rows[row][arch] = "**differs**"
        report.flag(level, f"{what} ({arch}).")
        report.detail(f"{row} ({arch})", "```diff\n" + unified(a, b, name, 120) + "\n```")

    same_json("tools.json", "MCP tool list (what Claude sees)", "medium",
              "The tool list of the MCP server changed: names, descriptions or input schemas")
    same_json("mcp-calls.json", "Tool answers (mock Home Assistant)", "medium",
              "The MCP tools answer differently against the same mock Home Assistant")

    a, b = read_text(before / "docs-files.tsv", ""), read_text(after / "docs-files.tsv", "")
    # Both builds clone the docs from main; if main got new docs in between,
    # differences in the index and the search are not the update's
    docs_differ = not facts_missing("docs-tree.txt") and \
        read_text(before / "docs-tree.txt") != read_text(after / "docs-tree.txt")
    if docs_differ:
        for row in ("Docs index (files, sections, links)", SEARCH_ROW):
            rows[row][arch] = "not compared (main got new docs between the two builds)"
        report.incomplete.append(f"{arch}: docs (main got new docs between the builds; run again)")
    if facts_missing("docs-files.tsv") or docs_differ:
        pass
    elif a == b:
        rows["Docs index (files, sections, links)"][arch] = \
            f"same ({sum(1 for line in a.splitlines() if line.count(chr(9)) >= 4)} files)"
    else:
        files_a = {line.split("\t")[1] for line in a.splitlines() if line.count("\t") >= 4}
        files_b = {line.split("\t")[1] for line in b.splitlines() if line.count("\t") >= 4}
        rows["Docs index (files, sections, links)"][arch] = (
            f"**differs**: {len(files_a)} → {len(files_b)} files, "
            f"{len(files_b - files_a)} added, {len(files_a - files_b)} removed")
        report.flag("medium", f"The docs index differs ({arch}): the search sees other files or sections.")
        report.detail(f"Docs index ({arch})", "```diff\n" + unified(a, b, "docs-files.tsv", 80) + "\n```")

    searches_a = load_json(before / "docs-search.json", {})
    searches_b = load_json(after / "docs-search.json", {})
    other_order = [q for q in searches_a if searches_a[q] != searches_b.get(q)
                   and sorted(searches_a[q]) == sorted(searches_b.get(q) or [])]
    different = [q for q in searches_a if sorted(searches_a[q]) != sorted(searches_b.get(q) or [])]
    if docs_differ:
        pass
    elif different:
        rows[SEARCH_ROW][arch] = f"**{len(different)} of {len(searches_a)} differ**"
        report.flag("medium", f"Docs search finds other sections for {len(different)} queries ({arch}).")
        report.detail(f"Docs search ({arch})", "\n".join(
            f"- `{q}`: main {searches_a[q][:3]} … update {searches_b.get(q, [])[:3]} …" for q in different))
    elif other_order:
        rows[SEARCH_ROW][arch] = f"same hits, {len(other_order)} in another order"
        report.flag("low", f"Docs search: same hits, but {len(other_order)} of {len(searches_a)} queries show them "
                           f"in another order ({arch}; hits with equal scores keep the order the indexer added them).")
    else:
        rows[SEARCH_ROW][arch] = f"same ({len(searches_a)} queries)"

    changed = compare_tree(before / "dist", after / "dist")
    if not (before / "dist").is_dir() or not (after / "dist").is_dir():
        rows["Compiled MCP server (`dist/`)"][arch] = "not compared (facts missing)"
        report.incomplete.append(f"{arch}: compiled MCP server")
    elif not changed:
        rows["Compiled MCP server (`dist/`)"][arch] = "same"
    else:
        rows["Compiled MCP server (`dist/`)"][arch] = f"**{len(changed)} files differ**"
        report.flag("medium", f"The compiled MCP server (dist/) differs in {len(changed)} files ({arch}).")
        report.detail(f"Compiled MCP server ({arch})", "\n".join(
            "```diff\n" + unified(x, y, name, 60) + "\n```" for name, x, y in changed if name.endswith(".js"))[:8000]
            or ", ".join(name for name, _, _ in changed))

    log_a, log_b = read_text(before / "start-log.txt", ""), read_text(after / "start-log.txt", "")
    new_warnings = [line for line in set(log_b.splitlines()) - set(log_a.splitlines())
                    if re.search(r"warn|deprecat|error|fatal", line, re.I)]
    if log_a == log_b:
        rows["Add-on start log"][arch] = "same"
    elif sorted(log_a.splitlines()) == sorted(log_b.splitlines()):
        # s6 starts services in parallel, so their lines come in any order
        rows["Add-on start log"][arch] = "same lines, other order (s6 starts services in parallel)"
    else:
        rows["Add-on start log"][arch] = f"differs ({len(new_warnings)} new warnings)" if new_warnings else "differs"
        if new_warnings:
            report.flag("medium", f"New warnings in the start log ({arch}): " + "; ".join(new_warnings[:3]))
        report.detail(f"Add-on start log ({arch})", "```diff\n" + unified(log_a, log_b, "start-log.txt", 80) + "\n```")
    stop_a = (load_json(before / "start.json", {}) or {}).get("stop_seconds")
    stop_b = (load_json(after / "start.json", {}) or {}).get("stop_seconds")
    if stop_a is not None and stop_b is not None:
        rows["Stop time"][arch] = f"{stop_a} s → {stop_b} s"
        if stop_b > stop_a + 5:
            report.flag("medium", f"The add-on takes longer to stop: {stop_a} s → {stop_b} s ({arch}).")

    requests_a = load_json(before / "mock-requests.json", [])
    requests_b = load_json(after / "mock-requests.json", [])
    if requests_a == requests_b:
        rows["Supervisor and Home Assistant API requests"][arch] = "same"
    else:
        rows["Supervisor and Home Assistant API requests"][arch] = "differs"
        report.detail(f"API requests ({arch})", "```diff\n" + unified("\n".join(requests_a), "\n".join(requests_b),
                                                                       "mock-requests", 60) + "\n```")

    bashio_a = load_json(before / "bashio.json", {})
    bashio_b = load_json(after / "bashio.json", {})
    defined_a = {k for k, v in bashio_a.items() if v["state"] == "defined"}
    if facts_missing("bashio.json"):
        pass
    elif not defined_a:
        rows["bashio functions the add-on uses"][arch] = "not checked"
    else:
        missing = sorted(k for k in defined_a if bashio_b.get(k, {}).get("state") != "defined")
        deprecated = sorted(k for k, v in bashio_b.items() if v.get("deprecated") and not bashio_a.get(k, {}).get("deprecated"))
        changed_fn = sorted(k for k in defined_a - set(missing) if bashio_a[k]["hash"] != bashio_b[k]["hash"])
        parts = []
        if missing:
            parts.append(f"**{len(missing)} missing**")
            report.flag("high", f"bashio functions the add-on uses are gone ({arch}): {', '.join(missing)}")
        if deprecated:
            parts.append(f"**{len(deprecated)} deprecated**")
            report.flag("medium", f"bashio functions the add-on uses are deprecated now ({arch}): {', '.join(deprecated)}")
        if changed_fn:
            parts.append(f"{len(changed_fn)} changed: {', '.join(f'`{f}`' for f in changed_fn[:6])}")
        rows["bashio functions the add-on uses"][arch] = "; ".join(parts) or f"same ({len(defined_a)} functions)"

    versions_a = load_json(before / "versions.json", {})
    versions_b = load_json(after / "versions.json", {})
    changes = [f"{k} {versions_a.get(k) or '?'} → {versions_b.get(k) or '?'}"
               for k in sorted(set(versions_a) | set(versions_b)) if versions_a.get(k) != versions_b.get(k)]
    if not facts_missing("versions.json"):
        rows["Program versions"][arch] = "; ".join(changes) or "same"

    def line(value, parts):
        return ".".join(str(value or "").lstrip("v").split(".")[:parts])

    for key, parts, label in (("alpine", 2, "Alpine"), ("python", 2, "Python"), ("nodejs", 1, "Node.js")):
        if line(versions_a.get(key), parts) != line(versions_b.get(key), parts):
            report.flag("high", f"{label} changes: {versions_a.get(key)} → {versions_b.get(key)} ({arch}). "
                                "Check the release notes and the scripts that use it.")

    size_a = (load_json(before / "image.json", {}) or {}).get("size_bytes")
    size_b = (load_json(after / "image.json", {}) or {}).get("size_bytes")
    if size_a and size_b:
        change = (size_b - size_a) / size_a * 100
        rows["Image size"][arch] = f"{size_a / 1e6:.0f} MB → {size_b / 1e6:.0f} MB ({change:+.1f} %)"
        if change > 15:
            report.flag("medium", f"The image grows by {change:.0f} % ({arch}).")

    apk_a = read_text(before / "apk.txt", "").split()
    apk_b = read_text(after / "apk.txt", "").split()

    def names(packages):
        return {re.sub(r"-\d.*$", "", p) for p in packages}

    removed = sorted(names(apk_a) - names(apk_b))
    added = sorted(names(apk_b) - names(apk_a))
    updated = sorted(set(apk_b) - set(apk_a))
    if facts_missing("apk.txt"):
        pass
    elif apk_a == apk_b:
        rows["System packages"][arch] = f"same ({len(apk_a)})"
    else:
        rows["System packages"][arch] = (f"{len(updated)} new versions, {len(added)} added, {len(removed)} removed")
        if removed:
            report.flag("medium", f"System packages are gone ({arch}): {', '.join(removed[:10])}")
        report.detail(f"System packages ({arch})", f"New versions: {', '.join(f'`{p}`' for p in updated[:60])}\n\n"
                                                    f"Added: {', '.join(added) or 'none'}\n\nRemoved: {', '.join(removed) or 'none'}")

    modules_a = set(read_text(before / "node-modules.txt", "").split())
    modules_b = set(read_text(after / "node-modules.txt", "").split())
    if facts_missing("node-modules.txt"):
        pass
    elif modules_a == modules_b:
        rows["npm packages in the image"][arch] = f"same ({len(modules_a)})"
    else:
        rows["npm packages in the image"][arch] = f"{len(modules_b - modules_a)} new, {len(modules_a - modules_b)} gone"
        report.detail(f"npm packages in the image ({arch})",
                      f"New: {', '.join(f'`{m}`' for m in sorted(modules_b - modules_a))}\n\n"
                      f"Gone: {', '.join(f'`{m}`' for m in sorted(modules_a - modules_b))}")

    warn_a = build_warnings(read_text(path / "before-build.log", ""))
    warn_b = build_warnings(read_text(path / "after-build.log", ""))
    new = sorted(warn_b - warn_a)
    rows["Build warnings"][arch] = f"**{len(new)} new**" if new else "none new"
    if new:
        report.flag("medium", f"New warnings in the build ({arch}): " + "; ".join(new[:3]))
        report.detail(f"Build warnings ({arch})", "```\n" + "\n".join(new[:40]) + "\n```")

    for update in plan["updates"]:
        engines = update.get("engines_node")
        node = versions_b.get("nodejs")
        if update["type"] == "npm" and engines and node and not satisfies(node, engines):
            report.flag("high", f"`{update['name']}` {update['version_to']} needs Node.js {engines}, the image "
                                f"has {node} ({arch}).")


SEARCH_ROW = "Docs search (test queries)"
COMPARE_ROWS = ["MCP tool list (what Claude sees)", "Tool answers (mock Home Assistant)",
                "Docs index (files, sections, links)", SEARCH_ROW, "Compiled MCP server (`dist/`)",
                "Add-on start log", "Stop time", "Supervisor and Home Assistant API requests",
                "bashio functions the add-on uses", "Program versions", "Image size", "System packages",
                "npm packages in the image", "Build warnings"]


def build_warnings(log):
    found = set()
    for line in log.splitlines():
        text = re.sub(r"^#\d+ \d+\.\d+ ", "", line).strip()
        if re.search(r"\bWARN\b|warning|deprecated|Unsupported engine|unmet peer|missing peer", text, re.I) \
                and not text.startswith("#"):
            found.add(re.sub(r"\d+(\.\d+)?(ms|s)\b", "<time>", text)[:300])
    return found


def changelog_excerpt(update):
    """The upstream changes of the new major line(s): changelog file or releases."""
    repo = update.get("repository")
    if not repo:
        return None, None
    owner_repo = repo.split("github.com/", 1)[1]
    first = version_tuple(update.get("version_from") or "0.0.0") or (0, 0, 0)
    last = version_tuple(update["version_to"])

    def in_range(major, minor):
        low = (first[0], first[1]) if first[0] == 0 else (first[0], 99)
        return low < (major, minor) <= (last[0], last[1]) if last[0] == 0 else first[0] < major <= last[0]

    for name in ("CHANGELOG.md", "changelog.md", "History.md", "HISTORY.md", "CHANGES.md"):
        text = fetch(f"https://raw.githubusercontent.com/{owner_repo}/HEAD/{name}", as_json=False)
        if not text:
            continue
        keep, lines = False, []
        for line in text.splitlines():
            heading = re.match(r"^#{1,4}\s*\[?v?(\d+)(?:\.(\d+))?", line)
            if heading:
                keep = in_range(int(heading.group(1)), int(heading.group(2) or 0))
            if keep:
                lines.append(line)
        if lines:
            if len(lines) > 120:
                lines = lines[:120] + ["", f"… (shortened, see the full {name})"]
            return "\n".join(lines), f"{repo}/blob/HEAD/{name}"
    releases = gh_json(["api", f"repos/{owner_repo}/releases?per_page=50"]) or []
    parts = []
    for release in releases:
        v = version_tuple(release.get("tag_name", "").split("@")[-1])
        if v and in_range(v[0], v[1]):
            parts.append(f"#### {release['tag_name']}\n\n{(release.get('body') or '').strip()[:3000]}")
    if parts:
        return "\n\n".join(reversed(parts))[:12000], f"{repo}/releases"
    return None, f"{repo}/releases"


def usages(name):
    """Lines of the MCP server that import the package or call what they import."""
    found = []
    pattern = re.compile(r"""(from\s+|import\s*\(\s*|require\s*\(\s*)['"]""" + re.escape(name) + r"""(/[^'"]*)?['"]""")
    for path in sorted((MCP / "src").rglob("*.ts")):
        lines = path.read_text().splitlines()
        imported = set()
        for number, line in enumerate(lines, 1):
            if pattern.search(line):
                found.append(f"`{path}:{number}` `{line.strip()}`")
                braces = re.search(r"\{([^}]*)\}", line)
                names = braces.group(1).split(",") if braces else [re.sub(r"^import\s+(\*\s+as\s+)?", "", line).split()[0]]
                imported.update(n.split(" as ")[-1].strip() for n in names if n.strip())
        for number, line in enumerate(lines, 1):
            if imported and not pattern.search(line) and \
                    any(re.search(r"\b" + re.escape(n) + r"\s*[(.<]", line) for n in imported if n.isidentifier()):
                found.append(f"`{path}:{number}` `{line.strip()[:160]}`")
    return found[:25]


def cmd_report(args):
    out, results = Path(args.out), Path(args.results)
    plan = load_json(out / "plan.json")
    applied = load_json(out / "apply.json", {})
    report = Report()
    # Artifact directories are named update-<issue>-results-<arch>
    dirs = {p.name.rsplit("results-", 1)[-1]: p for p in results.iterdir() if p.is_dir()} if results.is_dir() else {}
    arches = sorted(dirs)
    test_rows = ["Build of the update", "Build of main (for the comparison)", "Image checks (`check-image.sh`)",
                 "AppArmor profile in enforce mode", "End-to-end test (`addon-test.py`)"]
    rows = {row: {} for row in test_rows + COMPARE_ROWS}
    for arch in ("amd64", "aarch64"):
        if arch not in arches:
            report.failed = True
            report.flag("high", f"No test results for {arch} (the test job did not finish).")
            continue
        compare_arch(arch, dirs[arch], plan, report, rows)

    def pnpm_warnings(text):
        return {re.sub(r"\s+", " ", line.strip()) for line in (text or "").splitlines()
                if re.search(r"WARN|peer|deprecated", line)}

    new_pnpm = sorted(pnpm_warnings(applied.get("pnpm_output")) - pnpm_warnings(applied.get("pnpm_baseline")))
    if new_pnpm:
        report.flag("medium", "pnpm warns about the update: " + "; ".join(new_pnpm[:3]))
        report.detail("New pnpm warnings", "```\n" + "\n".join(new_pnpm[:40]) + "\n```")
    for update in plan["updates"]:
        for peer in update.get("peers_of_others", []):
            if not peer["ok"]:
                report.flag("high", f"{peer['package']} needs `{update['name']}` {peer['range']} "
                                    f"(peer dependency), not {update['version_to']}.")
        if update["type"] == "base" and update["alpine_from"] != update["alpine_to"]:
            report.flag("high", f"New Alpine version {update['alpine_from']} → {update['alpine_to']}: "
                                "package names, Python and Node.js can change (see MAINTENANCE.md).")

    level = report.level
    failed = report.failed
    total = passed = 0
    for arch in arches:
        checks = load_json(dirs[arch] / "after" / "checks.json", [])
        total += len(checks)
        passed += sum(1 for c in checks if c["ok"])

    run_url = args.run_url
    lines = [f"<!-- prepared-update {json.dumps(marker_of(plan))} -->",
             f"Prepared by the Action \"Prepare update PR\" from #{plan['issue']} ([workflow run]({run_url})). "
             f"Refs #{plan['issue']}", "", "## Update", ""]
    for update in plan["updates"]:
        if update["type"] == "npm":
            kind = "development tool (build only)" if update["dev"] else "runtime dependency of the MCP server"
            lines.append(f"- `{update['name']}` `{update['range_from']}` → `{update['range_to']}` "
                         f"({update.get('version_from') or '?'} → {update['version_to']}, released "
                         f"{update.get('released') or '?'}), {kind}")
        else:
            lines.append(f"- Base image `ghcr.io/hassio-addons/base` {update['version_from']} → {update['version_to']} "
                         f"(Alpine {update['alpine_full']}; builder stage `alpine:{update['alpine_to']}`)")
    lines.append(f"- App version {plan['version_from']} → {plan['version_to']}")
    changes = applied.get("lockfile_changes", [])
    if changes:
        shown = ", ".join(f"`{c}`" for c in changes[:15]) + (f" and {len(changes) - 15} more" if len(changes) > 15 else "")
        lines.append(f"- Lockfile regenerated from scratch (like the weekly run), new versions: {shown}")
    for note in plan.get("notes", []):
        lines.append(f"- Note: {note}")

    lines += ["", f"## Risk: {BADGE[level]}", ""]
    if not failed and not report.incomplete and not report.findings:
        lines.append("All tests pass on both architectures, and the update behaves like main in every comparison "
                     "below.")
    elif not failed and level == "low" and not report.incomplete:
        lines.append("All tests pass on both architectures; the comparisons with main show only the minor points "
                     "below.")
    elif not failed and report.incomplete:
        lines.append("All tests of the update pass, but not everything could be compared with main: "
                     + ", ".join(report.incomplete) + ". Look at these by hand.")
    for lvl in ("high", "medium", "low"):
        for found_level, text in report.findings:
            if found_level == lvl:
                lines.append(f"- {BADGE[lvl].split()[0]} {text}")
    lines += ["", "<sub>🔴 something fails, or a runtime changes (Alpine, Python, Node.js) · 🟡 everything passes, "
              "but something behaves differently than on main · 🟢 everything passes and behaves like main</sub>"]

    lines += ["", "## Tests", "", "| Test | amd64 | aarch64 |", "|---|---|---|"]
    for row in test_rows:
        lines.append(f"| {row} | {rows[row].get('amd64', '–')} | {rows[row].get('aarch64', '–')} |")
    lines += ["", "The end-to-end test runs every MCP tool against a mock Home Assistant (REST, template and "
              "websocket API, wrong token), and starts the app like the Supervisor does: s6-overlay, ttyd with the "
              "browser scripts, a terminal connection with tmux and Claude Code, the files `init-claude` writes, "
              "and `docker stop`. " + (
                  "\"Test build\" runs on this PR as on any other, in addition to this run."
                  if os.environ.get("PR_AS_USER") == "true" else
                  "GitHub starts no workflows for a pull request that a workflow opens, so \"Test build\" does not "
                  "run here; this run built and tested the same and more (status \"Prepare update PR\" of the "
                  "commit). After a push to this branch, \"Test build\" runs as usual."),
              "", "## Compared with main", "",
              "Both images were built in the same run and checked to contain the same docs, so any difference "
              "comes from the update.",
              "", "| What | amd64 | aarch64 |", "|---|---|---|"]
    for row in COMPARE_ROWS:
        lines.append(f"| {row} | {rows[row].get('amd64', '–')} | {rows[row].get('aarch64', '–')} |")

    if report.details:
        lines += ["", "## Differences", ""]
        for title, text in report.details:
            lines += [f"<details><summary>{title}</summary>", "", text[:15000], "", "</details>", ""]

    lines += ["", "## Upstream changes", ""]
    for update in plan["updates"]:
        if update["type"] == "npm":
            excerpt, link = changelog_excerpt(update)
            title = f"{update['name']} {update['line_from']} → {update['line_to']}"
            if excerpt:
                lines += [f"<details><summary>Changes in {title} (from the upstream {('changelog' if 'blob' in link else 'releases')})</summary>",
                          "", excerpt, "", f"Source: {link}", "", "</details>", ""]
            else:
                lines.append(f"- {title}: no changelog found{f', see {link}' if link else ''}.")
            used = usages(update["name"])
            if used:
                lines.append(f"Where the MCP server uses `{update['name']}`:")
                lines += [f"- {u}" for u in used]
            elif update["dev"]:
                lines.append(f"`{update['name']}` is only used to build the MCP server (TypeScript, tsx, type "
                             "definitions); the build above shows whether it still compiles.")
            if update.get("engines_node"):
                lines.append(f"- Needs Node.js `{update['engines_node']}`.")
            for peer in update.get("peers_of_others", []):
                lines.append(f"- {peer['package']} accepts `{update['name']}` `{peer['range']}`: "
                             f"{'✅' if peer['ok'] else '❌'}")
            lines.append("")
        else:
            lines.append(f"Changes: {update['compare_url']}")
            for note in update.get("release_notes", []):
                lines += [f"<details><summary>{note['tag']}</summary>", "", note["body"][:6000], "",
                          f"Source: {note['url']}", "", "</details>", ""]
            lines.append(f"[MAINTENANCE.md](https://github.com/{os.environ.get('GH_REPO', 'dktzde/hass-claude-code')}"
                         "/blob/main/MAINTENANCE.md) has the checklist for base image switches "
                         "(package names, bashio, Python, Node.js).")
            lines.append("")

    lines += ["## CodeRabbit", "", CR_START,
              "Not asked (draft: tests failed)." if failed else "Waiting for the 70-minute slot, then the workflow "
              "asks for a review and notes the outcome here.", CR_END, "",
              "## After merging", "",
              "- The merge publishes the release; the Action \"Release\" then runs \"Update add-on\" on main once, "
              "which refreshes the package list (a patch version may follow a few minutes later) and closes "
              f"#{plan['issue']} when nothing is left.",
              "- Update the app in Home Assistant (with a backup) after that run, then check: the app starts, Claude "
              "switches a light with `call_service`, `search_docs` finds something.",
              "- If something breaks, revert the merge commit (each commit of this PR can also be reverted alone).",
              "", "<sub>Push fixes to this branch like to any other PR; \"Test build\" then runs as usual. A conflict "
              "with main makes the next run of this workflow prepare the update again in a new PR.</sub>"]

    body = "\n".join(lines) + "\n"
    if len(body) > BODY_LIMIT:
        body = body[:BODY_LIMIT - 200] + "\n\n… (shortened; the workflow run has everything)\n"
    (out / "body.md").write_text(body)
    risk = {"level": level, "failed": failed, "checks_passed": passed, "checks_total": total,
            "findings": [{"level": lvl, "text": text} for lvl, text in report.findings]}
    (out / "risk.json").write_text(json.dumps(risk, indent=1) + "\n")
    summary(body)
    output(level=level, failed=str(failed).lower(), checks=f"{passed}/{total}")


# --- coderabbit --------------------------------------------------------------

def parse_time(text):
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def iso(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def last_coderabbit_use(repo, pr):
    """The latest pull request of the owner (any public repository) or request
    to CodeRabbit on one, apart from this PR. CodeRabbit reviews about one PR
    an hour for free, so requests keep 70 minutes apart. Uses the REST lists,
    not the search API, which refuses owner-wide searches with GITHUB_TOKEN."""
    owner = repo.split("/")[0]
    since = datetime.now(timezone.utc) - CODERABBIT_SLOT
    latest = None
    try:
        repos = [r["full_name"] for r in gh_json(["api", f"users/{owner}/repos?type=owner&per_page=100"]) or []
                 if not r.get("archived")]
    except SystemExit as err:
        print(f"::warning::Could not list the repositories of {owner}, looking at {repo} only: {err}")
        repos = [repo]
    for name in repos:
        try:
            # Newest updates first; page on until one is older than the window
            pulls = []
            for page in range(1, 11):
                batch = gh_json(["api", f"repos/{name}/pulls?state=all&sort=updated&direction=desc&per_page=100"
                                        f"&page={page}"]) or []
                pulls += batch
                if len(batch) < 100 or parse_time(batch[-1]["updated_at"]) < since:
                    break
        except SystemExit as err:
            print(f"::warning::Could not list the pull requests of {name}: {err}")
            continue
        for item in pulls:
            if parse_time(item["updated_at"]) < since:
                break
            created = parse_time(item["created_at"])
            # This PR's own creation does not count, its earlier requests do
            if created >= since and not (name == repo and item.get("number") == pr):
                latest = max(latest or created, created)
            try:
                comments = []
                for page in range(1, 11):
                    batch = gh_json(["api", f"repos/{name}/issues/{item['number']}/comments?since={iso(since)}"
                                            f"&per_page=100&page={page}"]) or []
                    comments += batch
                    if len(batch) < 100:
                        break
            except SystemExit:
                continue
            for comment in comments:
                if (comment.get("body") or "").strip().startswith("@coderabbitai"):
                    asked = parse_time(comment["created_at"])
                    latest = max(latest or asked, asked)
    return latest


def set_coderabbit_note(pr, text):
    body = gh_json(["pr", "view", str(pr), "--json", "body"])["body"]
    pattern = re.compile(re.escape(CR_START) + r".*?" + re.escape(CR_END), re.S)
    new = pattern.sub(lambda _: f"{CR_START}\n{text}\n{CR_END}", body) if pattern.search(body) \
        else body + f"\n\n## CodeRabbit\n\n{CR_START}\n{text}\n{CR_END}\n"
    run(["gh", "pr", "edit", str(pr), "--body-file", "-"], input=new)
    print(text)


def coderabbit_finding_count(body):
    """Number of findings named in a CodeRabbit review body, or None when the
    body has none so that the caller fetches the review comments. Not every
    finding becomes a review comment of its own: comments outside the diff and
    "additional comments" appear only in the review body. Newer bodies end
    every finding with an HTML marker (counted once per marker); older ones
    name the count in the text."""
    body = body or ""
    marked = len(set(CR_FINDING.findall(body)))
    if marked:
        return marked
    match = re.search(r"Actionable comments posted:\s*(\d+)", body, re.I)
    if match:
        return int(match.group(1))
    named = [int(n) for n in re.findall(r"(\d+)\s+actionable comments?", body, re.I)]
    for match in re.finditer(r"(?:(\d+)\s+)?additional findings?(?:\s*\((\d+)\))?", body, re.I):
        value = match.group(1) or match.group(2)
        if value:
            named.append(int(value))
    if named:
        return sum(named)
    badges = [int(n) for n in re.findall(r"</sub>\s*·\s*(\d+)\s*</summary>", body, re.I)]
    if badges:
        return sum(badges)
    return None


def cmd_coderabbit(args):
    repo = os.environ["GH_REPO"]
    pr = args.pr
    # The job may run 300 minutes; keep a few for the last note
    budget_end = time.monotonic() + BUDGET_MINUTES * 60

    def remaining():
        return budget_end - time.monotonic()

    # Wait for the slot, and again if another PR came up while waiting
    while (latest := last_coderabbit_use(repo, pr)) is not None:
        wait = (latest + CODERABBIT_SLOT - datetime.now(timezone.utc)).total_seconds()
        if wait <= 0:
            break
        if wait > remaining():
            set_coderabbit_note(pr, "The 70-minute slot for CodeRabbit did not come up in time; ask by hand with a "
                                    "comment `@coderabbitai review`.")
            return 0
        ready = datetime.now(timezone.utc) + timedelta(seconds=wait)
        set_coderabbit_note(pr, f"Waiting until {iso(ready)} (70 minutes after the last pull request of the "
                                "owner, so that CodeRabbit reviews each one), then the workflow asks for a review.")
        time.sleep(wait + 5)
    retries = 0
    since = datetime.now(timezone.utc).replace(microsecond=0)
    run(["gh", "pr", "comment", str(pr), "--body", "@coderabbitai review"])
    set_coderabbit_note(pr, f"Review requested at {iso(since)}; the outcome follows here.")
    seen = set()
    deadline = min(time.monotonic() + 60 * 60, budget_end)
    while time.monotonic() < deadline:
        time.sleep(60)
        reviews = [r for r in gh_json(["api", f"repos/{repo}/pulls/{pr}/reviews?per_page=100"]) or []
                   if "coderabbit" in r.get("user", {}).get("login", "") and r.get("submitted_at")
                   and parse_time(r["submitted_at"]) >= since
                   # Replies in review threads come as reviews with an empty text
                   and (r.get("body") or "").strip()]
        if reviews:
            review = reviews[-1]
            count = coderabbit_finding_count(review.get("body"))
            if count is None:
                inline = gh_json(["api", f"repos/{repo}/pulls/{pr}/reviews/{review['id']}/comments"
                                         "?per_page=100"]) or []
                count = len(inline)
            text = (f"CodeRabbit reviewed this PR: **{count} comment{'s' if count != 1 else ''}** "
                    f"([review]({review.get('html_url')})).") if count else \
                f"CodeRabbit reviewed this PR: no comments ([review]({review.get('html_url')}))."
            set_coderabbit_note(pr, text)
            return 0
        comments = gh_json(["api", f"repos/{repo}/issues/{pr}/comments?since={iso(since)}&per_page=100"]) or []
        for comment in comments:
            if "coderabbit" not in comment.get("user", {}).get("login", "") or comment["id"] in seen:
                continue
            if parse_time(comment["created_at"]) < since:
                continue
            seen.add(comment["id"])
            text = re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", comment.get("body") or "")).strip()
            if re.search(r"limit reached|rate limit|review limit", text, re.I):
                match = re.search(r"available in (\d+) (minute|hour)", text, re.I)
                minutes = int(match.group(1)) * (60 if match and match.group(2).lower() == "hour" else 1) if match else 10
                if retries >= 3:
                    set_coderabbit_note(pr, f"CodeRabbit's review limit was reached three times; ask again by hand "
                                            "with a comment `@coderabbitai review`.")
                    return 0
                if (minutes + 2 + 10) * 60 > remaining():
                    set_coderabbit_note(pr, "CodeRabbit's review limit is reached, and the next review would come "
                                            "too late for this job; ask by hand with a comment `@coderabbitai review`.")
                    return 0
                retries += 1
                set_coderabbit_note(pr, f"CodeRabbit's review limit is reached; the workflow asks again in "
                                        f"{minutes + 2} minutes.")
                time.sleep((minutes + 2) * 60)
                since = datetime.now(timezone.utc).replace(microsecond=0)
                run(["gh", "pr", "comment", str(pr), "--body", "@coderabbitai review"])
                deadline = min(time.monotonic() + 60 * 60, budget_end)
                break
            if re.search(r"review triggered|actions performed|action performed", text, re.I):
                continue
            if re.search(r"no actionable comments", text, re.I):
                set_coderabbit_note(pr, f"CodeRabbit reviewed this PR: no comments ([comment]"
                                        f"({comment.get('html_url')})).")
                return 0
            # The walkthrough summary is long and may mention anything; refusals are short notes
            if len(text) < 1500 and "walkthrough" not in text.lower() and \
                    re.search(r"skipp|paused|seat|not (be )?review|unable|failed|error", text, re.I):
                set_coderabbit_note(pr, f"CodeRabbit did not review: \"{text[:300]}\" ([comment]"
                                        f"({comment.get('html_url')})). Ask again by hand with `@coderabbitai review`.")
                return 0
    set_coderabbit_note(pr, "CodeRabbit did not answer in time; ask by hand with a comment `@coderabbitai review`.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("plan")
    p.add_argument("issue", type=int)
    p.add_argument("out")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("apply")
    p.add_argument("out")
    p.add_argument("run_url")
    p = sub.add_parser("report")
    p.add_argument("out")
    p.add_argument("results")
    p.add_argument("run_url")
    p = sub.add_parser("coderabbit")
    p.add_argument("pr", type=int)
    args = parser.parse_args()
    return {"plan": cmd_plan, "apply": cmd_apply, "report": cmd_report, "coderabbit": cmd_coderabbit}[
        args.command](args) or 0


if __name__ == "__main__":
    sys.exit(main())
