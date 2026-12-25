#!/usr/bin/env python3
"""End-to-end test of a built add-on image against mock-supervisor.py.

1. MCP server: every Home Assistant tool against the mock (REST API, the
   areas template, websocket API), a wrong token, and the docs tools.
2. Add-on start: the image starts with its own s6-overlay and the options the
   mock Supervisor hands out (mobile_tabs and friends on). ttyd must serve its
   page with the browser scripts, a terminal connection must start tmux and
   Claude Code, init-claude must write its files, and "docker stop" must end
   the container cleanly.

Used by check-image.sh, so it runs for both architectures in "Test build"
and in the weekly "Update add-on". With --facts DIR it also writes what it
saw (tool answers, docs search results, start log, versions, packages,
compiled MCP server, ...); prepare-update.py compares these between the
image of main and the image with an update.

Needs docker and the image for the runner's architecture.
Usage: addon-test.py IMAGE [--facts DIR] [--no-fail]
"""
import argparse
import io
import json
import os
import queue
import re
import subprocess
import sys
import tarfile
import threading
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO = SCRIPT_DIR.parent.parent
TOKEN = "mock-token"
INGRESS_PORT = 8099

# Searches whose results are compared between two images: plain words, a
# phrase, identifiers with dots, a typo, and a doc set filter
DOCS_QUERIES = [
    ("config flow", None), ("light.turn_on", None), ("automaton trigger", None),
    ("template sensor", None), ("mqtt discovery", None), ("entity registry", None),
    ("data update coordinator", "hass-developer"), ("blueprint input", "hass-user"),
    ("energy dashboard", None), ("restore state", None), ("backup", None), ("script fields", None),
]


class Checks:
    def __init__(self):
        self.results = []

    def add(self, name, ok, detail=""):
        self.results.append({"name": name, "ok": bool(ok), "detail": detail})
        if ok:
            print(f"ok   {name}")
        else:
            print(f"::error::{name}: {detail}")
        return ok

    @property
    def failed(self):
        return [r for r in self.results if not r["ok"]]


def docker(*args, input=None, timeout=180, check=True, binary=False):
    result = subprocess.run(["docker", *args], input=input, capture_output=True, timeout=timeout,
                            text=not binary)
    if check and result.returncode != 0:
        err = result.stderr if not binary else result.stderr.decode(errors="replace")
        raise RuntimeError(f"docker {' '.join(args[:3])} … failed: {err.strip()[-500:]}")
    return result


def wait_for(predicate, timeout, interval=0.5):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = predicate()
        if value:
            return value
        time.sleep(interval)
    return predicate()


# --- MCP server ---------------------------------------------------------------

def mcp_session(image, network, token, calls, timeout=120):
    """Runs the MCP server like Claude Code does (stdio) and makes the tool
    calls [(id, tool, arguments)]. Returns ({id: reply}, stderr)."""
    proc = subprocess.Popen(
        ["docker", "run", "-i", "--rm", "--network", network, "-e", f"SUPERVISOR_TOKEN={token}",
         "--entrypoint", "node", image, "/opt/mcp-server/dist/index.js"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
    lines = queue.Queue()
    stderr = []
    threading.Thread(target=lambda: [lines.put(line) for line in proc.stdout], daemon=True).start()
    threading.Thread(target=lambda: stderr.extend(proc.stderr), daemon=True).start()

    def send(message):
        proc.stdin.write(json.dumps(message) + "\n")
        proc.stdin.flush()

    replies = {}
    wanted = {"init"} | {call_id for call_id, _, _ in calls}
    end = time.monotonic() + timeout
    send({"jsonrpc": "2.0", "id": "init", "method": "initialize",
          "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                     "clientInfo": {"name": "addon-test", "version": "1"}}})
    sent = False
    try:
        while wanted - replies.keys() and time.monotonic() < end:
            try:
                line = lines.get(timeout=1)
            except queue.Empty:
                if proc.poll() is not None:
                    break
                continue
            try:
                message = json.loads(line)
            except ValueError:
                continue
            if "id" in message:
                replies[message["id"]] = message
            if "init" in replies and not sent:
                sent = True
                send({"jsonrpc": "2.0", "method": "notifications/initialized"})
                for call_id, tool, arguments in calls:
                    if tool == "tools/list":
                        send({"jsonrpc": "2.0", "id": call_id, "method": "tools/list"})
                    else:
                        send({"jsonrpc": "2.0", "id": call_id, "method": "tools/call",
                              "params": {"name": tool, "arguments": arguments}})
    finally:
        try:
            proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
    return replies, "".join(stderr)


def outcome(reply):
    """A tool reply as data: {"ok": parsed content} or {"error": text}."""
    if reply is None:
        return {"error": "no reply"}
    if "error" in reply:
        return {"error": reply["error"].get("message", "")}
    result = reply.get("result", {})
    texts = [c.get("text", "") for c in result.get("content", [])]
    parsed = []
    for text in texts:
        try:
            parsed.append(json.loads(text))
        except ValueError:
            parsed.append(text)
    if result.get("isError"):
        return {"error": " ".join(str(p) for p in parsed)}
    return {"ok": parsed[0] if len(parsed) == 1 else parsed}


def test_mcp(image, network, mock, checks, facts):
    calls = [
        ("tools", "tools/list", None),
        ("entities_all", "search_entities", {}),
        ("entities_light", "search_entities", {"domain": "light"}),
        ("entities_area_id", "search_entities", {"area": "kitchen"}),
        ("entities_area_alias", "search_entities", {"area": "Cookhouse"}),
        ("entities_area_part", "search_entities", {"area": "living"}),
        ("entities_area_unknown", "search_entities", {"area": "attic"}),
        ("entities_query", "search_entities", {"query": "temperature", "limit": 5}),
        ("state", "get_entity_state", {"entity_id": "sensor.outdoor_temperature"}),
        ("state_missing", "get_entity_state", {"entity_id": "light.missing"}),
        ("service", "call_service", {"domain": "light", "service": "turn_on",
                                     "data": {"entity_id": "light.living_room", "brightness": 200}}),
        ("service_unknown", "call_service", {"domain": "light", "service": "explode"}),
        ("automations", "search_automations", {"query": "night"}),
        ("config", "get_ha_config", {}),
        ("areas", "list_areas", {}),
        ("devices", "search_devices", {"query": "acme"}),
        ("devices_all", "search_devices", {}),
        ("entries", "get_config_entries", {}),
        ("doc_stats", "get_doc_stats", {}),
        ("read_doc_missing", "read_doc", {"file_path": "does-not-exist.md"}),
    ]
    for i, (query, doc_set) in enumerate(DOCS_QUERIES):
        arguments = {"query": query, "limit": 5}
        if doc_set:
            arguments["doc_set"] = doc_set
        calls.append((f"docs_{i}", "search_docs", arguments))

    replies, stderr = mcp_session(image, network, TOKEN, calls)
    got = {call_id: outcome(replies.get(call_id)) for call_id, _, _ in calls if call_id != "tools"}
    tools = replies.get("tools", {}).get("result", {}).get("tools", [])
    tool_names = sorted(t.get("name") for t in tools)
    if not checks.add("MCP server answers every request", len(replies) == len(calls) + 1,
                      f"{len(replies)} of {len(calls) + 1} replies; stderr: {stderr[-800:]}"):
        print(stderr[-3000:])

    expected_tools = sorted(["search_entities", "get_entity_state", "call_service", "search_automations",
                             "get_ha_config", "list_areas", "search_devices", "get_config_entries",
                             "search_docs", "read_doc", "get_doc_stats"])
    checks.add("tools/list offers the 11 tools", tool_names == expected_tools, f"got {tool_names}")

    def ok(call_id):
        return got[call_id].get("ok")

    def error(call_id):
        return got[call_id].get("error", "")

    def ids(call_id):
        value = ok(call_id)
        return sorted(e.get("entity_id") for e in value) if isinstance(value, list) else None

    everything = ok("entities_all") or []
    areas = {e.get("entity_id"): e.get("area") for e in everything if isinstance(e, dict)}
    checks.add("search_entities lists all states with their area",
               len(everything) == 6 and areas.get("light.kitchen") == "kitchen"
               and areas.get("switch.coffee_maker") == "kitchen" and areas.get("sensor.outdoor_temperature") is None,
               json.dumps(got["entities_all"])[:500])
    checks.add("search_entities filters by domain", ids("entities_light") == ["light.kitchen", "light.living_room"],
               json.dumps(got["entities_light"])[:300])
    checks.add("search_entities filters by area id", ids("entities_area_id") == ["light.kitchen", "switch.coffee_maker"],
               json.dumps(got["entities_area_id"])[:300])
    checks.add("search_entities filters by area alias",
               ids("entities_area_alias") == ["light.kitchen", "switch.coffee_maker"],
               json.dumps(got["entities_area_alias"])[:300])
    checks.add("search_entities filters by part of an area name", ids("entities_area_part") == ["light.living_room"],
               json.dumps(got["entities_area_part"])[:300])
    checks.add("search_entities with an unknown area finds nothing", ids("entities_area_unknown") == [],
               json.dumps(got["entities_area_unknown"])[:300])
    checks.add("search_entities searches names", ids("entities_query") == ["sensor.outdoor_temperature"],
               json.dumps(got["entities_query"])[:300])
    state = ok("state") or {}
    checks.add("get_entity_state returns state and attributes",
               state.get("state") == "21.5" and state.get("attributes", {}).get("unit_of_measurement") == "°C",
               json.dumps(got["state"])[:300])
    checks.add("get_entity_state reports an unknown entity", "404" in error("state_missing"),
               json.dumps(got["state_missing"])[:300])
    checks.add("call_service reports success", "light.turn_on" in str(ok("service") or ""),
               json.dumps(got["service"])[:300])
    checks.add("call_service reports an unknown service", "400" in error("service_unknown"),
               json.dumps(got["service_unknown"])[:300])
    automations = ok("automations") or []
    checks.add("search_automations finds by name",
               [a.get("entity_id") for a in automations] == ["automation.night_mode"],
               json.dumps(got["automations"])[:300])
    config = ok("config") or {}
    checks.add("get_ha_config returns the core configuration",
               config.get("location_name") == "Mock Home" and config.get("time_zone") == "Europe/Berlin",
               json.dumps(got["config"])[:300])
    checks.add("list_areas works over the websocket API",
               [a.get("area_id") for a in ok("areas") or []] == ["kitchen", "living_room"],
               json.dumps(got["areas"])[:300])
    checks.add("search_devices filters by manufacturer",
               [d.get("id") for d in ok("devices") or []] == ["mockdevice01"], json.dumps(got["devices"])[:300])
    checks.add("search_devices prefers the user's name",
               "Hall bridge" in [d.get("name") for d in ok("devices_all") or []], json.dumps(got["devices_all"])[:300])
    checks.add("get_config_entries lists the entries", len(ok("entries") or []) == 3, json.dumps(got["entries"])[:300])
    stats = ok("doc_stats") or {}
    sets = {s.get("name"): s.get("files", 0) for s in stats.get("doc_sets", [])}
    checks.add("get_doc_stats shows both indexed doc sets",
               sets.get("hass-developer", 0) > 50 and sets.get("hass-user", 0) > 50, json.dumps(stats)[:300])
    checks.add("read_doc reports a missing file", "not found" in error("read_doc_missing").lower(),
               json.dumps(got["read_doc_missing"])[:300])
    empty = [q for i, (q, _) in enumerate(DOCS_QUERIES) if not ok(f"docs_{i}")]
    checks.add("search_docs finds results for every test query", not empty, f"no results for {empty}")

    # What reached "Home Assistant": the service data unchanged, the token always
    requests = mock_requests(mock)
    service_calls = [r for r in requests if r.get("path") == "/core/api/services/light/turn_on"]
    checks.add("call_service sends the service data to Home Assistant",
               len(service_calls) == 1 and service_calls[0].get("body") == {"entity_id": "light.living_room",
                                                                             "brightness": 200},
               json.dumps(service_calls)[:300])
    checks.add("the MCP server sends the Supervisor token",
               bool(requests) and all(r.get("auth", True) for r in requests if r.get("path") != "/core/websocket"),
               json.dumps([r for r in requests if not r.get("auth", True)])[:300])

    # A wrong token must fail visibly, not as an empty result
    bad, _ = mcp_session(image, network, "wrong-token", [
        ("entities", "search_entities", {}), ("areas", "list_areas", {})])
    checks.add("a wrong token fails the REST tools", "401" in outcome(bad.get("entities")).get("error", ""),
               json.dumps(outcome(bad.get("entities")))[:300])
    checks.add("a wrong token fails the websocket tools",
               "authentication failed" in outcome(bad.get("areas")).get("error", ""),
               json.dumps(outcome(bad.get("areas")))[:300])

    if facts:
        write_json(facts / "tools.json", sorted(tools, key=lambda t: t.get("name", "")))
        ha = {k: v for k, v in got.items() if not k.startswith("docs_") and k != "doc_stats"}
        write_json(facts / "mcp-calls.json", ha)
        write_json(facts / "doc-stats.json", stats)
        searches = {}
        for i, (query, doc_set) in enumerate(DOCS_QUERIES):
            results = ok(f"docs_{i}")
            hits = results[0] if isinstance(results, list) and results and isinstance(results[0], list) else results
            searches[f"{query} ({doc_set or 'all'})"] = [
                f"{h.get('file_path')} § {h.get('section_heading') or ''}".strip()
                for h in (hits or []) if isinstance(h, dict)]
        write_json(facts / "docs-search.json", searches)


def mock_requests(mock):
    out = docker("logs", mock, check=False).stdout
    requests = []
    for line in out.splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if "path" in entry:
            requests.append(entry)
    return requests


# --- add-on start --------------------------------------------------------------

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
TIMESTAMP = re.compile(r"^\[\d\d:\d\d:\d\d\] ")

# Connects to ttyd like the browser does (WebSocket protocol "tty", then the
# terminal size as the first message), which makes ttyd start tmux.
TERMINAL_CLIENT = """
const ws = new WebSocket('ws://127.0.0.1:%d/ws', ['tty']);
ws.binaryType = 'arraybuffer';
ws.onopen = () => ws.send(new TextEncoder().encode(JSON.stringify({AuthToken: '', columns: 120, rows: 40})));
ws.onerror = (e) => { console.error('websocket error', e.message); process.exit(1); };
setTimeout(() => process.exit(0), 45000);
""" % INGRESS_PORT


# The Claude Code process (exec claude in claude-entrypoint.sh), not tmux's
# "new -A -s claude" or the entrypoint script
CLAUDE_PROCESS = "pgrep -x claude > /dev/null || pgrep -f '^claude( |$)' > /dev/null"


def normalize_log(text):
    lines = []
    for line in text.splitlines():
        line = TIMESTAMP.sub("", ANSI.sub("", line)).rstrip()
        # Durations and process ids change on every start
        line = re.sub(r"\b\d+(\.\d+)? ?(ms|s)\b", "<time>", line)
        line = re.sub(r"\bpid \d+\b", "pid <n>", line)
        if line:
            lines.append(line)
    return "\n".join(lines) + "\n"


def test_start(image, network, checks, facts):
    name = f"{network}-addon"
    docker("run", "-d", "--name", name, "--network", network, "-e", f"SUPERVISOR_TOKEN={TOKEN}",
           "--tmpfs", "/data", "--tmpfs", "/homeassistant", "--tmpfs", "/share", "--tmpfs", "/config",
           image)
    try:
        def started():
            logs = docker("logs", name, check=False)
            text = logs.stdout + logs.stderr
            if "service s6-has-started successfully started" in text:
                return "started"
            running = docker("inspect", "-f", "{{.State.Running}}", name, check=False).stdout.strip()
            return "exited" if running == "false" else None

        status = wait_for(started, 120, interval=1)
        logs = docker("logs", name, check=False)
        if not checks.add("the add-on starts (s6-has-started)", status == "started",
                          f"status {status}; log tail:\n{(logs.stdout + logs.stderr)[-2000:]}"):
            print(logs.stdout[-4000:] + logs.stderr[-4000:])
            return

        page = docker("exec", name, "curl", "-fsS", f"http://127.0.0.1:{INGRESS_PORT}/", check=False).stdout
        missing = [m for m in ("window.term", "ClaudeCodeWebSocket", "claudeCodeClipboard", "claudeCodeTouchScroll")
                   if m not in page]
        checks.add("ttyd serves its page with the browser scripts", page and not missing,
                   f"missing in the page: {missing}" if page else "no page on the ingress port")

        inspection = docker("exec", name, "sh", "-c",
                            "for f in /etc/claude-code/CLAUDE.md /etc/claude-code/managed-mcp.json "
                            "/etc/claude-code/managed-settings.json /etc/profile.d/claude.sh /homeassistant/CLAUDE.md; "
                            "do test -s \"$f\" || echo \"$f\"; done", check=False)
        files = inspection.stdout.split()
        checks.add("init-claude writes its files", inspection.returncode == 0 and not files,
                   f"missing or empty: {files}" if inspection.returncode == 0
                   else f"could not look: {inspection.stderr.strip()[-300:]}")
        # The values as the shell reads them; only the names go into the report
        values = docker("exec", name, "bash", "-c", "source /etc/profile.d/claude.sh && "
                        "printf '%s\\n' \"$MQTT_HOST\" \"$MQTT_PORT\" \"$MQTT_USERNAME\" \"$MQTT_PASSWORD\"",
                        check=False)
        expected = {"MQTT_HOST": "core-mosquitto", "MQTT_PORT": "1883", "MQTT_USERNAME": "addons",
                    "MQTT_PASSWORD": "mock-password"}
        got_values = dict(zip(expected, values.stdout.split("\n"))) if values.returncode == 0 else {}
        wrong = [key for key, value in expected.items() if got_values.get(key) != value]
        checks.add("init-claude takes the MQTT credentials from the Supervisor", not wrong,
                   f"wrong or missing in /etc/profile.d/claude.sh: {', '.join(wrong)}")
        mcp_config = docker("exec", name, "cat", "/etc/claude-code/managed-mcp.json", check=False).stdout
        try:
            server = json.loads(mcp_config)["mcpServers"]["home-assistant"]
            mcp_ok = server.get("args", [None])[0] == "/opt/mcp-server/dist/index.js" or \
                "/opt/mcp-server/dist/index.js" in json.dumps(server)
        except (ValueError, KeyError, TypeError):
            mcp_ok = False
        checks.add("the MCP configuration points to the built server", mcp_ok, mcp_config[:300])

        docker("exec", "-d", name, "node", "-e", TERMINAL_CLIENT)

        def claude_running():
            result = docker("exec", name, "sh", "-c", f"tmux has-session -t claude && ({CLAUDE_PROCESS})", check=False)
            return result.returncode == 0

        running = wait_for(claude_running, 45, interval=1)
        pane = docker("exec", name, "tmux", "capture-pane", "-p", "-t", "claude", check=False).stdout
        checks.add("a terminal connection starts tmux and Claude Code", running,
                   f"no tmux session or claude process; pane:\n{pane[-800:]}")
        if running:
            time.sleep(5)
            still = docker("exec", name, "sh", "-c", CLAUDE_PROCESS, check=False).returncode == 0
            pane = docker("exec", name, "tmux", "capture-pane", "-p", "-t", "claude", check=False).stdout
            checks.add("Claude Code keeps running in the terminal", still, f"pane:\n{pane[-800:]}")
        tab_info = docker("exec", name, "tmux", "show", "-gqv", "@hcc_tab_info", check=False).stdout.strip()
        checks.add("tmux loads the mobile_tabs configuration", tab_info == "on", f"@hcc_tab_info = {tab_info!r}")

        # Option test_browser: installed in the background, so wait for it
        def browser_logged():
            result = docker("logs", name, check=False)
            text = result.stdout + result.stderr
            return next((s for s in ("The test browser is ready", "Could not install the test browser")
                         if s in text), None)

        browser = wait_for(browser_logged, 420, interval=2)
        if checks.add("test_browser installs Chromium", browser == "The test browser is ready",
                      browser or "not done after 420 s"):
            dom = docker("exec", name, "chromium", "--headless", "--no-sandbox", "--dump-dom",
                         "data:text/html,<script>document.write('sum '+(40+2))</script>", check=False)
            checks.add("the test browser renders a page", dom.returncode == 0 and "sum 42" in dom.stdout,
                       f"exit code {dom.returncode}; {dom.stderr[-500:]}")

        begin = time.monotonic()
        docker("stop", "-t", "40", name, timeout=90)
        stop_seconds = round(time.monotonic() - begin, 1)
        exit_code = int(docker("inspect", "-f", "{{.State.ExitCode}}", name).stdout.strip())
        checks.add("docker stop ends the add-on without an error code", exit_code == 0, f"exit code {exit_code}")
        checks.add("the add-on stops within 20 s", stop_seconds < 20, f"took {stop_seconds} s")

        logs = docker("logs", name, check=False)
        # The test browser logs at a different point on every start
        log_text = "".join(line for line in normalize_log(logs.stdout + logs.stderr).splitlines(True)
                           if "test browser" not in line)
        bad = [line for line in log_text.splitlines() if re.search(r"\b(FATAL|ERROR)\b|\[error\]", line)]
        checks.add("the start log has no errors", not bad, "\n".join(bad[:10]))
        if facts:
            (facts / "start-log.txt").write_text(log_text)
            (facts / "terminal.txt").write_text(normalize_log(pane))
            write_json(facts / "start.json", {"stop_seconds": stop_seconds, "exit_code": exit_code})
    finally:
        docker("rm", "-f", name, check=False)


# --- image facts ---------------------------------------------------------------

def run_in(image, script, timeout=120):
    """stdout of a bash script in the image; raises if the script fails."""
    return docker("run", "--rm", "--entrypoint", "bash", image, "-c", "set -o pipefail\n" + script,
                  timeout=timeout).stdout


VERSIONS_SCRIPT = r"""
set +o pipefail
v() { printf '%s=%s\n' "$1" "$(eval "$2" 2>/dev/null | head -1)"; }
v alpine 'cat /etc/alpine-release'
v python 'python3 -c "import platform; print(platform.python_version())"'
v nodejs 'node --version'
v claude_code 'claude --version | cut -d" " -f1'
v ttyd 'ttyd --version | awk "{print \$NF}"'
v tmux 'tmux -V | cut -d" " -f2'
v git 'git --version | cut -d" " -f3'
v gh 'gh --version | head -1 | cut -d" " -f3'
v jq 'jq --version'
v ripgrep 'rg --version | head -1 | cut -d" " -f2'
v curl 'curl --version | head -1 | cut -d" " -f2'
v bash 'bash --version | head -1 | sed "s/.*version \([^ ]*\).*/\1/"'
v s6_overlay 'ls /package/admin | sed -n "s/^s6-overlay-\([0-9]\)/\1/p" | sort -V | tail -1'
v sqlite_in_mcp_server 'cd /opt/mcp-server && node -e "console.log(require(\"better-sqlite3\")(\":memory:\").prepare(\"select sqlite_version() as v\").get().v)"'
v pyyaml 'python3 -c "import yaml; print(yaml.__version__)"'
"""

DOCS_FILES_SCRIPT = r"""
python3 - << 'PY'
import sqlite3
db = sqlite3.connect('file:/opt/mcp-server/data/docs-search.db?mode=ro', uri=True)
rows = db.execute('''SELECT f.doc_set, f.file_path, f.content_hash, COALESCE(f.title, ''),
                            (SELECT COUNT(*) FROM chunks c WHERE c.file_id = f.id)
                     FROM files f ORDER BY f.doc_set, f.file_path''')
for row in rows:
    print('\t'.join(str(x) for x in row))
print('links\t' + str(db.execute('SELECT COUNT(*) FROM links').fetchone()[0]))
PY
"""


def bashio_functions():
    """The bashio functions the add-on's scripts use."""
    names = set()
    for path in (REPO / "addon" / "rootfs").rglob("*"):
        if path.is_file():
            try:
                text = path.read_text(errors="ignore")
            except OSError:
                continue
            names.update(re.findall(r"bashio::[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*(?![.\w*])", text))
    return sorted(names)


def collect_facts(image, facts, checks):
    """Each fact that cannot be read is a failed check and has no file, so a
    comparison never mistakes it for an empty result."""
    def fact(name, collect):
        try:
            collect()
        except Exception as err:  # noqa: BLE001 - reported as a failed check
            checks.add(f"fact {name} could be read", False, f"{type(err).__name__}: {str(err)[-500:]}")

    fact("versions", lambda: collect_versions(image, facts))
    fact("apk.txt", lambda: (facts / "apk.txt").write_text(
        run_in(image, "apk list --installed 2>/dev/null | awk '{print $1}' | LC_ALL=C sort")))
    fact("node-modules.txt", lambda: (facts / "node-modules.txt").write_text(
        run_in(image, "ls /opt/mcp-server/node_modules/.pnpm | grep -v -e '^node_modules$' -e '^lock.yaml$' "
                      "| LC_ALL=C sort")))
    fact("docs-files.tsv", lambda: (facts / "docs-files.tsv").write_text(run_in(image, DOCS_FILES_SCRIPT)))
    # One hash over the bundled docs, to see whether two images have the same
    fact("docs-tree.txt", lambda: (facts / "docs-tree.txt").write_text(
        run_in(image, "cd /opt/docs && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum")))
    fact("bashio.json", lambda: collect_bashio(image, facts))
    fact("dist", lambda: collect_dist(image, facts))


def collect_versions(image, facts):
    versions = {}
    for line in run_in(image, VERSIONS_SCRIPT).splitlines():
        key, _, value = line.partition("=")
        versions[key] = value.strip()
    inspect = json.loads(docker("image", "inspect", image).stdout)[0]
    labels = inspect.get("Config", {}).get("Labels") or {}
    versions["base_image"] = labels.get("io.hass.base.version", "")
    write_json(facts / "versions.json", versions)
    write_json(facts / "image.json", {"size_bytes": inspect.get("Size"),
                                      "labels": {k: v for k, v in labels.items() if "date" not in k.lower()}})


def collect_bashio(image, facts):
    functions = bashio_functions()
    script = ("source /usr/lib/bashio/bashio.sh > /dev/null 2>&1 || true\n"
              "set +o errexit +o nounset +o pipefail\n"
              "for f in " + " ".join(functions) + "; do\n"
              "  if declare -F \"$f\" > /dev/null; then\n"
              "    body=$(declare -f \"$f\")\n"
              "    dep=no; grep -qi deprecat <<< \"$body\" && dep=yes\n"
              "    echo \"$f defined $(sha256sum <<< \"$body\" | cut -c1-12) $dep\"\n"
              "  else echo \"$f missing - no\"; fi\n"
              "done\n")
    bashio = {}
    for line in run_in(image, script).splitlines():
        parts = line.split()
        if len(parts) == 4:
            bashio[parts[0]] = {"state": parts[1], "hash": parts[2], "deprecated": parts[3] == "yes"}
    if not bashio:
        raise RuntimeError("no bashio function could be looked up")
    write_json(facts / "bashio.json", bashio)


def collect_dist(image, facts):
    tar = docker("run", "--rm", "--entrypoint", "tar", image, "-C", "/opt/mcp-server", "-cf", "-", "dist",
                 binary=True).stdout
    with tarfile.open(fileobj=io.BytesIO(tar)) as archive:
        archive.extractall(facts, filter="data")


def write_json(path, data):
    path.write_text(json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description="End-to-end test of a built add-on image")
    parser.add_argument("image")
    parser.add_argument("--facts", type=Path, help="write what the tests saw into this directory")
    parser.add_argument("--no-fail", action="store_true", help="exit 0 even if checks fail (facts only)")
    args = parser.parse_args()

    checks = Checks()
    facts = args.facts
    if facts:
        facts.mkdir(parents=True, exist_ok=True)
    network = f"addon-test-{os.getpid()}"
    mock = f"{network}-mock"
    created = False
    try:
        docker("network", "create", network)
        created = True
        docker("run", "-d", "--name", mock, "--network", network, "--network-alias", "supervisor",
               "-v", f"{SCRIPT_DIR / 'mock-supervisor.py'}:/mock-supervisor.py:ro",
               "--entrypoint", "python3", args.image, "-I", "-u", "/mock-supervisor.py",
               "--port", "80", "--token", TOKEN)
        ready = wait_for(lambda: '"ready": true' in docker("logs", mock, check=False).stdout, 30)
        if checks.add("the mock Supervisor starts", ready, docker("logs", mock, check=False).stderr[-1000:]):
            print("::group::MCP server against the mock Home Assistant")
            test_mcp(args.image, network, mock, checks, facts)
            print("::endgroup::")
            print("::group::Add-on start against the mock Supervisor")
            test_start(args.image, network, checks, facts)
            print("::endgroup::")
            if facts:
                write_json(facts / "mock-requests.json", sorted(
                    {f"{r.get('method')} {r.get('path')}" for r in mock_requests(mock)}))
        if facts:
            collect_facts(args.image, facts, checks)
    except Exception as err:  # noqa: BLE001 - every failure must end up as a failed check
        checks.add("the test itself ran through", False, f"{type(err).__name__}: {err}")
    finally:
        cleanup = [("rm", "-f", mock)] + ([("network", "rm", network)] if created else [])
        for step in cleanup:
            try:
                docker(*step, check=False, timeout=60)
            except Exception as err:  # noqa: BLE001 - a hanging cleanup is a failure too
                checks.add(f"docker {' '.join(step[:2])} cleans up", False, f"{type(err).__name__}: {err}")
        if facts:
            write_json(facts / "checks.json", checks.results)

    failed = checks.failed
    print(f"{len(checks.results) - len(failed)} of {len(checks.results)} checks passed")
    if failed and not args.no_fail:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
