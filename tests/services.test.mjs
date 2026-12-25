// The other s6 scripts: ttyd with its page and tmux options, stop and failure
// handling, additional packages, login link.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { describe, test } from "node:test";
import { ROOTFS, readYaml } from "./helpers/repo.mjs";
import { Sandbox, TOKEN } from "./helpers/sandbox.mjs";

const S6 = "etc/s6-overlay/s6-rc.d";
const DEFAULTS = readYaml("addon/config.yaml").options;

describe("ttyd", () => {
  const PAGE = "usr/share/ttyd-addon/ttyd-index.html";
  // ttyd's code may itself contain the text "</body>"
  const HTML = "<html><head><title>ttyd</title></head><body><script>window.term='</body>'</script></body></html>";
  const script = (name) => readFileSync(path.join(ROOTFS, "usr/share/ttyd-addon", name), "utf8");

  function start(t, options = {}, page = HTML) {
    const box = new Sandbox(t);
    box.options({ ...DEFAULTS, ...options });
    box.copyRootfs("usr/share/ttyd-addon");
    if (page !== null) box.write(PAGE, page);
    box.stub("ttyd", `pwd > "${box.path("stub/pwd")}"`);
    const result = box.run(`${S6}/ttyd/run`);
    assert.equal(result.status, 0, result.output);
    const calls = box.calls("ttyd");
    assert.equal(calls.length, 1);
    const at = calls[0].indexOf("tmux");
    return { box, output: result.output, ttyd: calls[0].slice(0, at), tmux: calls[0].slice(at) };
  }

  test("starts the one tmux session with Claude Code in /homeassistant on the Ingress port", (t) => {
    const { box, ttyd, tmux } = start(t);
    assert.deepEqual(tmux, ["tmux", "-u", "new", "-A", "-s", "claude", "/usr/bin/claude-entrypoint.sh"]);
    assert.equal(ttyd[ttyd.indexOf("-p") + 1], "8099");
    assert.ok(ttyd.includes("--writable"));
    assert.equal(box.read("stub/pwd").trim(), "/homeassistant");
  });

  test("mobile_tabs and its two extras choose the tmux files", (t) => {
    const files = (options) => start(t, options).tmux.filter((arg) => arg.endsWith(".conf"));
    assert.deepEqual(files({ mobile_tabs: true }), ["/etc/tmux-mobile.conf"]);
    assert.deepEqual(files({ mobile_tabs: true, mobile_tab_titles: true }), ["/etc/tmux-mobile.conf", "/etc/tmux-tab-titles.conf"]);
    assert.deepEqual(files({ mobile_tabs: true, mobile_tab_status: true }), ["/etc/tmux-mobile.conf", "/etc/tmux-tab-status.conf"]);
    assert.deepEqual(files({ mobile_tab_titles: true, mobile_tab_status: true }), [], "without mobile_tabs the extras do nothing");
  });

  test("the page gets reconnect.js before ttyd's code and the other scripts at the very end", (t) => {
    const { box, ttyd } = start(t, { mobile_scroll: true });
    assert.equal(ttyd[ttyd.indexOf("--index") + 1], "/run/ttyd-addon/index.html");
    const tag = (name) => `<script>${script(name)}</script>`;
    assert.equal(readFileSync(box.path("run/ttyd-addon/index.html"), "utf8"),
      `<html><head><title>ttyd</title>${tag("reconnect.js")}</head><body><script>window.term='</body>'</script>${tag("clipboard.js")}${tag("touch-scroll.js")}</body></html>`);
  });

  test("mobile_scroll off leaves only the swipe script out", (t) => {
    const html = readFileSync(start(t, { mobile_scroll: false }).box.path("run/ttyd-addon/index.html"), "utf8");
    assert.ok(!html.includes(script("touch-scroll.js")));
    assert.ok(html.includes(script("clipboard.js")) && html.includes(script("reconnect.js")));
  });

  test("a missing or unknown page: the terminal starts with ttyd's own page", (t) => {
    for (const page of [null, "", "<html>no head</html>"]) {
      const { ttyd, output } = start(t, {}, page);
      assert.ok(!ttyd.includes("--index"));
      assert.match(output, /WARNING: Could not add the browser scripts/);
    }
  });

  test("no browser script ends its own <script> tag", () => {
    for (const name of readdirSync(path.join(ROOTFS, "usr/share/ttyd-addon"))) {
      assert.ok(!/<\/script/i.test(script(name)), name);
    }
  });
});

describe("the add-on stops when ttyd ends", () => {
  const RESULT = "run/s6-linux-init-container-results/exitcode";

  function finish(t, code, signal, { started = true, before = "0" } = {}) {
    const box = new Sandbox(t);
    box.write(RESULT, before);
    if (started) box.write("run/s6_has_started", "");
    box.stub("halt", "", "run/s6/basedir/bin/halt");
    const { status } = box.run(`${S6}/ttyd/finish`, { args: [String(code), String(signal), "ttyd"] });
    return { status, halted: box.calls("halt").length === 1, result: box.read(RESULT).trim() };
  }

  test("a normal stop (SIGTERM) is no error", (t) => {
    assert.deepEqual(finish(t, 256, 15), { status: 0, halted: true, result: "0" });
  });
  test("a failure stops the container with ttyd's exit code", (t) => {
    assert.deepEqual(finish(t, 3, 0), { status: 0, halted: true, result: "3" });
  });
  test("an exit code that is already set stays", (t) => {
    assert.equal(finish(t, 3, 0, { before: "7" }).result, "7");
  });
  test("a failure during the start marks ttyd as failed (125) instead of halt", (t) => {
    assert.deepEqual(finish(t, 3, 0, { started: false }), { status: 125, halted: false, result: "3" });
  });

  test("the start fails when ttyd is down, and only then", (t) => {
    for (const [up, status] of [["true", 0], ["false", 1], ["", 1]]) {
      const box = new Sandbox(t);
      box.stub("s6-svstat", `echo "${up}"`, "command/s6-svstat");
      assert.equal(box.run(`${S6}/s6-has-started/run`).status, status, `svstat says "${up}"`);
      assert.ok(box.exists("run/s6_has_started"));
    }
  });
});

describe("additional_packages", () => {
  function install(t, packages, apk) {
    const box = new Sandbox(t);
    box.options({ additional_packages: packages });
    if (apk) box.stub("apk", apk(box));
    const { status, output } = box.run(`${S6}/init-packages/run`);
    return { status, output, apk: box.calls("apk"), sleeps: box.calls("sleep").flat() };
  }

  test("an empty list does nothing", (t) => {
    const { status, apk } = install(t, []);
    assert.equal(status, 0);
    assert.deepEqual(apk, []);
  });
  test("each package is installed on its own", (t) => {
    const { status, apk } = install(t, ["vim", "htop"]);
    assert.equal(status, 0);
    assert.deepEqual(apk, [["update"], ["add", "--no-cache", "vim"], ["add", "--no-cache", "htop"]]);
  });
  test("a short network outage is waited out", (t) => {
    const { status, apk, sleeps } = install(t, ["vim"], (box) => `
if [[ "$1" == update && ! -f "${box.path("stub/online")}" ]]; then touch "${box.path("stub/online")}"; exit 1; fi`);
    assert.equal(status, 0);
    assert.deepEqual(sleeps, ["20"]);
    assert.deepEqual(apk.at(-1), ["add", "--no-cache", "vim"]);
  });
  test("no network at all, or an unknown package: the start fails and names the reason", (t) => {
    const offline = install(t, ["vim"], () => "exit 1");
    assert.equal(offline.status, 1);
    assert.deepEqual(offline.sleeps, ["20", "120"]);
    assert.match(offline.output, /Failed updating Alpine package indexes/);
    const unknown = install(t, ["nope"], () => '[[ "$1" == update ]]');
    assert.equal(unknown.status, 1);
    assert.match(unknown.output, /Failed installing package: nope/);
  });
});

describe("mobile_login", () => {
  const URL = "https://example.com/oauth/authorize?code=true&client_id=abc&scope=user%3Ainference&state=xyz";
  // As Claude Code prints it on a narrow screen: wrapped, with an empty line after it
  const LOGIN = ` Browser didn't open? Use the url below to sign in\n\n${URL.replace(/.{40}/g, "$&\n")}\n\n Paste code here if prompted >\n`;

  // Shows one screen after the other; the sleep after the last one ends the service
  function watch(t, screens, { options = { mobile_login: true }, curl = "" } = {}) {
    const box = new Sandbox(t);
    box.options(options);
    screens.forEach((screen, i) => box.write(`stub/screen-${i + 1}`, screen));
    box.write("stub/round", "0");
    const round = box.path("stub/round");
    box.stub("sleep", `
n=$(($(cat "${round}") + 1)); echo "$n" > "${round}"
[[ $n -le ${screens.length} ]] || kill "$(cat "${box.path("stub/pid")}")"`);
    box.stub("tmux", `cat "${box.path("stub/screen-")}$(cat "${round}")"`);
    box.stub("curl", curl);
    const { output, signal } = box.run(`${S6}/login-link/run`);
    // s6 restarts a service that ends by itself: it must see every screen and run until it is stopped
    if (options.mobile_login) {
      assert.equal(signal, "SIGTERM", `the watcher ended by itself: ${output}`);
      assert.equal(Number(box.read("stub/round")), screens.length + 1, "rounds");
    }
    const sent = box.calls("curl").map((call) => ({ action: call.at(-1).split("/").at(-1), data: JSON.parse(call[call.indexOf("--data") + 1]) }));
    return { box, output, sent };
  }
  const linkIn = (message) => message.match(/\]\((.*)\)/)[1];

  test("off: nothing is watched or sent", (t) => {
    const { box, sent } = watch(t, [], { options: { mobile_login: false } });
    assert.deepEqual(sent, []);
    assert.deepEqual(box.calls("tmux"), []);
    assert.deepEqual(box.calls("sleep"), [["infinity"]]);
  });

  test("the wrapped link is sent once in one piece and withdrawn after the login", (t) => {
    const { sent, output } = watch(t, ["Welcome", LOGIN, LOGIN, "Logged in", "Logged in"]);
    assert.deepEqual(sent.map((s) => s.action), ["create", "dismiss"]);
    assert.equal(linkIn(sent[0].data.message), URL);
    assert.equal(sent[0].data.notification_id, sent[1].data.notification_id);
    assert.ok(!output.includes("client_id") && !output.includes(TOKEN), "link or token in the log");
  });

  test("a failed notification is tried again", (t) => {
    const { sent } = watch(t, [LOGIN, LOGIN], { curl: "exit 22" });
    assert.deepEqual(sent.map((s) => s.action), ["create", "create"]);
  });

  test("other links are no login links", (t) => {
    const { sent } = watch(t, ["https://example.com/docs\n\ntext\n"]);
    assert.deepEqual(sent, []);
  });

  test("other links around the login link", (t) => {
    const DOCS = "https://example.com/docs";
    const wrapped = `${DOCS}/${"long-".repeat(10)}\nrest-of-it`;
    const screens = {
      "above, with an empty line": `  ${DOCS}\n\n${LOGIN}`,
      "directly above": LOGIN.replace("\n\n", `\n${DOCS}\n`),
      "several above, one wrapped": `${DOCS}\n${wrapped}\n\ntext\n${DOCS}\n${LOGIN}`,
      "directly below": LOGIN.replace("\n\n Paste", `\n${DOCS}\n\n Paste`),
    };
    for (const [name, screen] of Object.entries(screens)) {
      const { sent } = watch(t, [screen]);
      assert.deepEqual(sent.map((s) => linkIn(s.data.message)), [URL], name);
    }
  });
});

test("s6: every service of the bundle is complete and its dependencies exist", () => {
  const list = (dir) => readdirSync(path.join(ROOTFS, dir));
  const text = (file) => readFileSync(path.join(ROOTFS, file), "utf8").trim();
  const services = list(S6);
  assert.deepEqual(list("etc/s6-overlay/user-bundles.d/user/contents.d").sort(), services.sort());
  for (const service of services) {
    const files = list(`${S6}/${service}`);
    assert.ok(files.includes("run"), service);
    if (text(`${S6}/${service}/type`) === "oneshot") assert.equal(text(`${S6}/${service}/up`), `/${S6}/${service}/run`);
    else assert.equal(text(`${S6}/${service}/type`), "longrun");
    for (const needed of list(`${S6}/${service}/dependencies.d`)) {
      assert.ok(needed === "base" || services.includes(needed), `${service} needs ${needed}`);
    }
  }
});
