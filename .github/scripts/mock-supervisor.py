#!/usr/bin/env python3
"""Stand-in for the Supervisor and the Home Assistant API behind it, for tests.

The add-on reaches everything at http://supervisor: the Core REST API under
/core/api, the Core websocket API at /core/websocket and the Supervisor API
(add-on info and options, the MQTT service, ...). This server answers all of
them on one port with fixed, made-up data, so the MCP server and the add-on's
start scripts can run in CI without Home Assistant (see addon-test.py).

- Every request needs "Authorization: Bearer <token>", like the real proxy.
- Nothing is stored: call_service answers with the new state but keeps the
  old one, so requests that run at the same time always get the same answers.
- Each request is printed to stdout as one JSON line (method, path, body), so
  a test can check what reached "Home Assistant".

Standard library only. Usage: mock-supervisor.py [--port 80] [--token TOKEN]
"""
import argparse
import base64
import hashlib
import json
import re
import struct
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = "mock-token"
WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
TIME = "2026-01-01T00:00:00+00:00"


def state(entity_id, value, **attributes):
    return {
        "entity_id": entity_id,
        "state": value,
        "attributes": attributes,
        "last_changed": TIME,
        "last_updated": TIME,
        "context": {"id": "01MOCK" + entity_id.upper().replace(".", "_"), "parent_id": None, "user_id": None},
    }


STATES = [
    state("light.kitchen", "on", friendly_name="Kitchen light", brightness=128),
    state("light.living_room", "off", friendly_name="Living room light"),
    state("switch.coffee_maker", "off", friendly_name="Coffee maker"),
    state("sensor.outdoor_temperature", "21.5", friendly_name="Outdoor temperature",
          unit_of_measurement="°C", device_class="temperature"),
    state("automation.morning_lights", "on", friendly_name="Morning lights", last_triggered=TIME),
    state("automation.night_mode", "off", friendly_name="Night mode", last_triggered=None),
]

# Area membership as Home Assistant's template functions see it: the coffee
# maker has no area of its own and gets it from its device.
AREAS = [
    {"area_id": "kitchen", "name": "Kitchen", "aliases": ["Cookhouse"], "floor_id": "ground_floor",
     "icon": None, "labels": [], "picture": None,
     "entities": ["light.kitchen", "switch.coffee_maker"]},
    {"area_id": "living_room", "name": "Living room", "aliases": [], "floor_id": "ground_floor",
     "icon": "mdi:sofa", "labels": [], "picture": None,
     "entities": ["light.living_room"]},
]

DEVICES = [
    {"id": "mockdevice01", "name": "Coffee maker", "name_by_user": None, "area_id": "kitchen",
     "manufacturer": "Acme", "model": "Brew 2000", "sw_version": "1.2", "config_entries": ["mockentry02"],
     "identifiers": [["acme", "brew-1"]], "labels": []},
    {"id": "mockdevice02", "name": "Bridge", "name_by_user": "Hall bridge", "area_id": None,
     "manufacturer": "Example Lighting", "model": "B2", "sw_version": None, "config_entries": ["mockentry01"],
     "identifiers": [["example", "bridge-1"]], "labels": []},
]

CONFIG_ENTRIES = [
    {"entry_id": "mockentry01", "domain": "example_lighting", "title": "Hall bridge", "state": "loaded",
     "source": "user", "disabled_by": None},
    {"entry_id": "mockentry02", "domain": "acme", "title": "Coffee maker", "state": "setup_retry",
     "source": "zeroconf", "disabled_by": None},
    {"entry_id": "mockentry03", "domain": "mqtt", "title": "Mosquitto broker", "state": "loaded",
     "source": "hassio", "disabled_by": None},
]

CORE_CONFIG = {
    "location_name": "Mock Home",
    "latitude": 52.52,
    "longitude": 13.4,
    "elevation": 34,
    "unit_system": {"length": "km", "mass": "g", "temperature": "°C", "volume": "L"},
    "time_zone": "Europe/Berlin",
    "version": "2026.12.0",
    "state": "RUNNING",
    "components": ["automation", "light", "mqtt", "sensor", "switch"],
    "config_dir": "/config",
}

# Services that exist; light and switch services answer with the new state
SERVICES = {
    "light": {"turn_on", "turn_off", "toggle"},
    "switch": {"turn_on", "turn_off", "toggle"},
    "automation": {"trigger", "turn_on", "turn_off"},
    "persistent_notification": {"create", "dismiss"},
}

ADDON_OPTIONS = {
    "anthropic_base_url": "",
    "anthropic_auth_token": "",
    "anthropic_model": "opus",
    "protect_internal_files": True,
    "mobile_login": False,
    "mobile_tabs": True,
    "mobile_tab_titles": True,
    "mobile_tab_status": True,
    "mobile_scroll": True,
    "disable_mouse": False,
    "agent_view": False,
    "test_browser": True,
    "additional_packages": [],
}

INGRESS_PORT = 8099

SUPERVISOR = {
    "/supervisor/ping": {},
    "/addons/self/info": {
        "name": "Claude Code", "slug": "local_claude_code", "hostname": "local-claude-code",
        "description": "Test run", "version": "test", "version_latest": "test", "update_available": False,
        "state": "started", "boot": "auto", "ingress": True, "ingress_port": INGRESS_PORT,
        "ingress_entry": "/api/hassio_ingress/mock", "ingress_url": "/api/hassio_ingress/mock/",
        "ip_address": "172.30.33.2", "arch": "amd64", "options": ADDON_OPTIONS, "services": ["mqtt:want"],
    },
    "/addons/self/options/config": ADDON_OPTIONS,
    "/services": {"services": [{"slug": "mqtt", "available": True, "providers": ["core_mosquitto"]}]},
    "/services/mqtt": {"host": "core-mosquitto", "port": 1883, "ssl": False, "protocol": "3.1.1",
                       "username": "addons", "password": "mock-password", "addon": "core_mosquitto"},
    "/info": {"supervisor": "2026.12.0", "homeassistant": "2026.12.0", "hassos": "18.4",
              "docker": "29.8.2", "hostname": "homeassistant", "operating_system": "Home Assistant OS 18.4",
              "features": [], "machine": "generic-x86-64", "arch": "amd64",
              "supported_arch": ["amd64"], "supported": True, "channel": "stable", "logging": "info",
              "state": "running", "timezone": "Europe/Berlin"},
    "/supervisor/info": {"version": "2026.12.0", "version_latest": "2026.12.0", "update_available": False,
                         "channel": "stable", "arch": "amd64", "supported": True, "healthy": True,
                         "timezone": "Europe/Berlin", "logging": "info", "debug": False},
    "/core/info": {"version": "2026.12.0", "version_latest": "2026.12.0", "update_available": False,
                   "machine": "generic-x86-64", "ip_address": "172.30.32.1", "arch": "amd64", "port": 8123,
                   "ssl": False, "boot": True, "watchdog": True},
    "/os/info": {"version": "18.4", "version_latest": "18.4", "update_available": False,
                 "board": "generic-x86-64", "boot": "A"},
    "/host/info": {"hostname": "homeassistant", "operating_system": "Home Assistant OS 18.4",
                   "kernel": "6.18.58-haos", "chassis": "embedded", "timezone": "Europe/Berlin"},
}

log_lock = threading.Lock()


def log(entry):
    with log_lock:
        print(json.dumps(entry, sort_keys=True), flush=True)


def render_areas_template(body):
    """The one template the MCP server renders: all areas with their
    entities, plus area_id(lookup), which takes an area name, alias or id."""
    template = body.get("template", "")
    if "areas()" not in template or "area_entities" not in template:
        return None
    lookup = (body.get("variables") or {}).get("lookup") or ""
    found = None
    if lookup:
        wanted = lookup.casefold()
        for area in AREAS:
            names = [area["area_id"], area["name"], *area["aliases"]]
            if wanted in (name.casefold() for name in names):
                found = area["area_id"]
                break
    areas = [{"id": a["area_id"], "name": a["name"], "entities": a["entities"]} for a in AREAS]
    return json.dumps({"areas": areas, "lookup": found})


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "MockSupervisor/1"

    def log_message(self, *args):  # the JSON lines above are the log
        pass

    # --- helpers ---
    def send(self, status, payload, content_type="application/json"):
        data = payload if isinstance(payload, bytes) else (
            payload.encode() if isinstance(payload, str) else json.dumps(payload).encode())
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def authorized(self):
        return self.headers.get("Authorization", "") == f"Bearer {TOKEN}"

    def read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return None, raw
        try:
            return json.loads(raw), raw
        except ValueError:
            return ValueError, raw

    # --- dispatch ---
    def do_GET(self):
        self.handle_request("GET")

    def do_POST(self):
        self.handle_request("POST")

    def do_DELETE(self):
        self.handle_request("DELETE")

    def handle_request(self, method):
        path = self.path.split("?", 1)[0]
        body, raw = self.read_body() if method != "GET" else (None, b"")
        log({"method": method, "path": path,
             "body": raw.decode(errors="replace") if body is ValueError else body,
             "auth": self.authorized()})
        if path == "/core/websocket" and self.headers.get("Upgrade", "").lower() == "websocket":
            self.websocket()
            return
        if path == "/core/api" or path.startswith("/core/api/"):
            self.core(method, path[len("/core/api"):] or "/", body)
            return
        self.supervisor(method, path, body)

    def core(self, method, path, body):
        if not self.authorized():
            self.send(401, "401: Unauthorized", "text/plain")
            return
        if body is ValueError:
            self.send(400, {"message": "Invalid JSON specified."})
            return
        if method == "GET" and path == "/":
            self.send(200, {"message": "API running."})
        elif method == "GET" and path == "/config":
            self.send(200, CORE_CONFIG)
        elif method == "GET" and path == "/states":
            self.send(200, STATES)
        elif method == "GET" and path.startswith("/states/"):
            entity_id = path[len("/states/"):]
            match = next((s for s in STATES if s["entity_id"] == entity_id), None)
            if match:
                self.send(200, match)
            else:
                self.send(404, {"message": "Entity not found."})
        elif method == "POST" and path == "/template":
            text = render_areas_template(body or {})
            if text is None:
                self.send(400, {"message": "Error rendering template: the mock knows only the areas template"})
            else:
                self.send(200, text, "text/plain; charset=utf-8")
        elif method == "POST" and re.fullmatch(r"/services/[^/]+/[^/]+", path):
            _, _, domain, service = path.split("/")
            if service not in SERVICES.get(domain, set()):
                self.send(400, {"message": f"Service {domain}.{service} not found."})
                return
            data = body or {}
            if not isinstance(data, dict):
                self.send(400, {"message": "Data should be a JSON object."})
                return
            ids = data.get("entity_id", [])
            ids = [ids] if isinstance(ids, str) else ids
            if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
                self.send(400, {"message": "entity_id must be an entity ID or a list of entity IDs."})
                return
            changed = []
            if domain in ("light", "switch"):
                for s in STATES:
                    if s["entity_id"] in ids:
                        new = json.loads(json.dumps(s))
                        new["state"] = {"turn_on": "on", "turn_off": "off"}.get(
                            service, "off" if s["state"] == "on" else "on")
                        if "brightness" in data:
                            new["attributes"]["brightness"] = data["brightness"]
                        changed.append(new)
            self.send(200, changed)
        else:
            self.send(404, "404: Not Found", "text/plain")

    def supervisor(self, method, path, body):
        if not self.authorized():
            self.send(401, {"result": "error", "message": "Unauthorized"})
            return
        if method == "POST":
            self.send(200, {"result": "ok", "data": {}})
            return
        # Unknown resources answer with empty data: bashio then reports
        # "nothing" instead of failing, as for an add-on without that feature.
        self.send(200, {"result": "ok", "data": SUPERVISOR.get(path, {})})

    # --- websocket (RFC 6455, text frames only) ---
    def websocket(self):
        key = self.headers.get("Sec-WebSocket-Key", "")
        accept = base64.b64encode(hashlib.sha1((key + WS_GUID).encode()).digest()).decode()
        self.send_response(101, "Switching Protocols")
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", accept)
        self.end_headers()
        self.wfile.flush()
        self.close_connection = True

        self.ws_send({"type": "auth_required", "ha_version": CORE_CONFIG["version"]})
        authenticated = False
        while True:
            message = self.ws_receive()
            if message is None:
                return
            try:
                msg = json.loads(message)
            except ValueError:
                return
            log({"method": "WS", "path": "/core/websocket", "body": msg if msg.get("type") != "auth" else
                 {"type": "auth", "token_ok": msg.get("access_token") == TOKEN}})
            if not authenticated:
                if msg.get("type") == "auth" and msg.get("access_token") == TOKEN:
                    authenticated = True
                    self.ws_send({"type": "auth_ok", "ha_version": CORE_CONFIG["version"]})
                else:
                    self.ws_send({"type": "auth_invalid", "message": "Invalid access token or password"})
                    self.ws_close()
                    return
                continue
            results = {
                "config/area_registry/list": [{k: v for k, v in a.items() if k != "entities"} for a in AREAS],
                "config/device_registry/list": DEVICES,
                "config_entries/get": CONFIG_ENTRIES,
            }
            if msg.get("type") in results:
                self.ws_send({"id": msg.get("id"), "type": "result", "success": True,
                              "result": results[msg["type"]]})
            else:
                self.ws_send({"id": msg.get("id"), "type": "result", "success": False,
                              "error": {"code": "unknown_command", "message": "Unknown command."}})

    def ws_send(self, payload, opcode=0x1):
        data = json.dumps(payload).encode() if opcode == 0x1 else payload
        header = bytes([0x80 | opcode])
        if len(data) < 126:
            header += bytes([len(data)])
        elif len(data) < 65536:
            header += bytes([126]) + struct.pack("!H", len(data))
        else:
            header += bytes([127]) + struct.pack("!Q", len(data))
        self.wfile.write(header + data)
        self.wfile.flush()

    def ws_close(self):
        try:
            self.ws_send(struct.pack("!H", 1000), opcode=0x8)
        except OSError:
            pass

    def ws_receive(self):
        """The next text message, or None when the client closes."""
        while True:
            head = self.rfile.read(2)
            if len(head) < 2:
                return None
            opcode = head[0] & 0x0F
            length = head[1] & 0x7F
            if length == 126:
                length = struct.unpack("!H", self.rfile.read(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self.rfile.read(8))[0]
            mask = self.rfile.read(4) if head[1] & 0x80 else b"\0\0\0\0"
            data = bytes(b ^ mask[i % 4] for i, b in enumerate(self.rfile.read(length)))
            if opcode == 0x8:
                self.ws_close()
                return None
            if opcode == 0x9:
                self.ws_send(data, opcode=0xA)
                continue
            if opcode in (0x1, 0x0):
                return data.decode()


def main():
    global TOKEN
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--port", type=int, default=80)
    parser.add_argument("--token", default=TOKEN)
    args = parser.parse_args()
    TOKEN = args.token
    server = ThreadingHTTPServer(("0.0.0.0", args.port), Handler)
    server.daemon_threads = True
    log({"ready": True, "port": args.port})
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    sys.exit(main())
