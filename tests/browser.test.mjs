// The browser scripts of the web terminal: reconnect, clipboard, swipe to scroll.
import assert from "node:assert/strict";
import { describe, test } from "node:test";
import { Target, browser } from "./helpers/browser.mjs";

describe("reconnect.js", () => {
  const TOKEN_URL = "https://ha.example.com/api/hassio_ingress/abc/token";

  class Socket extends Target {
    static CLOSING = 2;
    static CLOSED = 3;
    constructor(...args) { super(); this.args = args; this.readyState = 0; }
    open() { this.readyState = 1; this.emit("open"); }
    close() { this.readyState = 3; this.emit("close"); }
  }

  // answers: status codes for /token in order, the last one repeats; "down" = no answer
  function page(answers = [200], { framed = true, storage = new Map(), foreign = false } = {}) {
    const log = { asked: [], terminal: 0, top: 0 };
    const location = { protocol: "https:", host: "ha.example.com", pathname: "/api/hassio_ingress/abc/", reload: () => { log.terminal++; } };
    const window = { WebSocket: Socket, location, sessionStorage: { getItem: (k) => storage.get(k) ?? null, setItem: (k, v) => storage.set(k, v) } };
    const top = { location: { href: "https://ha.example.com/hassio", reload: () => { log.top++; } } };
    if (foreign) Object.defineProperty(top, "location", { get() { throw new Error("other origin"); } });
    let hang = false;
    let late = null;
    const ui = browser("reconnect.js", {
      window,
      context: {
        fetch: (url, { signal }) => {
          log.asked.push(url);
          if (hang) {
            return new Promise((resolve, reject) => {
              late = (status) => resolve({ status, ok: status === 200 });
              signal.addEventListener("abort", () => reject(new Error("aborted")));
            });
          }
          const answer = answers.length > 1 ? answers.shift() : answers[0];
          return answer === "down" ? Promise.reject(new TypeError("network")) : Promise.resolve({ status: answer, ok: answer === 200 });
        },
      },
    });
    ui.window.top = framed ? top : ui.window;
    const connect = () => { const socket = new ui.window.WebSocket("wss://x/ws", ["tty"]); socket.open(); return socket; };
    return Object.assign(ui, { log, connect, storage, hang: (on) => { hang = on; }, answerLate: (status) => late(status) });
  }

  test("ttyd gets a normal WebSocket, other sockets are not watched", async () => {
    const ui = page();
    const socket = ui.connect();
    assert.ok(socket instanceof Socket);
    assert.deepEqual(socket.args, ["wss://x/ws", ["tty"]]);
    const other = new ui.window.WebSocket("wss://x/other");
    assert.deepEqual(other.args, ["wss://x/other"]);
    other.close();
    await ui.clock.tick(60_000);
    assert.deepEqual(ui.log, { asked: [], terminal: 0, top: 0 });
  });

  test("connection lost, session valid: the terminal reloads after 2 s", async () => {
    const ui = page([200]);
    ui.connect().close();
    await ui.clock.tick(1999);
    assert.equal(ui.log.asked.length, 0);
    await ui.clock.tick(1);
    assert.deepEqual(ui.log, { asked: [TOKEN_URL], terminal: 1, top: 0 });
  });

  test("ttyd reconnected on its own: nothing happens", async () => {
    const ui = page();
    ui.connect().close();
    await ui.clock.tick(1000);
    ui.connect();
    await ui.clock.tick(60_000);
    assert.deepEqual(ui.log, { asked: [], terminal: 0, top: 0 });
  });

  test("expired session (401, 403): Home Assistant reloads, once a minute at most", async () => {
    for (const status of [401, 403]) {
      const ui = page([status]);
      ui.connect().close();
      await ui.clock.tick(2000);
      assert.deepEqual([ui.log.top, ui.log.terminal], [1, 0]);
      // The page reloaded and finds the session still expired
      const again = page([status], { storage: ui.storage });
      again.clock.now = ui.clock.now;
      again.connect().close();
      await again.clock.tick(50_000);
      assert.equal(again.log.top, 0);
      assert.ok(again.log.asked.length > 1, "keeps asking");
      await again.clock.tick(40_000);
      assert.equal(again.log.top, 1);
    }
  });

  test("Home Assistant renews the session meanwhile: only the terminal reloads", async () => {
    const storage = new Map([["claudeCodeTopReloads", JSON.stringify([1_000_000])]]);
    const ui = page([401, 200], { storage });
    ui.connect().close();
    await ui.clock.tick(5000);
    assert.deepEqual([ui.log.top, ui.log.terminal], [0, 1]);
  });

  test("not inside Home Assistant, or in a page of another origin: no reload of the top page", async () => {
    for (const options of [{ framed: false }, { foreign: true }]) {
      const ui = page([401], options);
      ui.connect().close();
      await ui.clock.tick(20_000);
      assert.deepEqual([ui.log.top, ui.log.terminal], [0, 0]);
      assert.ok(ui.log.asked.length > 1);
    }
  });

  test("add-on restarting: asks after 2, 4, 8, 16, then every 30 s until it is back", async () => {
    const ui = page(["down", 502, 503, "down", 502, 502, 200]);
    const times = [];
    ui.connect().close();
    for (let s = 1; s <= 130; s++) {
      await ui.clock.tick(1000);
      if (ui.log.asked.length > times.length) times.push(s);
    }
    assert.deepEqual(times, [2, 4, 8, 16, 32, 62, 92]);
    assert.equal(ui.log.terminal, 1);
  });

  test("a request without an answer is given up after 10 s", async () => {
    const ui = page([200]);
    ui.hang(true);
    ui.connect().close();
    await ui.clock.tick(11_999);
    ui.hang(false);
    assert.equal(ui.log.asked.length, 1);
    await ui.clock.tick(2001);
    assert.deepEqual([ui.log.asked.length, ui.log.terminal], [2, 1]);
  });

  test("a page in the background waits until it is looked at", async () => {
    const ui = page([200]);
    const socket = ui.connect();
    ui.document.visibilityState = "hidden";
    socket.close();
    await ui.clock.tick(600_000);
    assert.equal(ui.log.asked.length, 0);
    ui.document.visibilityState = "visible";
    ui.document.emit("visibilitychange");
    await ui.clock.tick(0);
    assert.equal(ui.log.terminal, 1);
  });

  test("hidden while the request runs: the reload waits, too", async () => {
    const ui = page([200]);
    ui.connect().close();
    ui.hang(true);
    await ui.clock.tick(2000);
    ui.document.visibilityState = "hidden";
    ui.hang(false);
    ui.answerLate(200);
    await ui.clock.tick(60_000);
    assert.deepEqual([ui.log.asked.length, ui.log.terminal], [1, 0]);
    ui.document.visibilityState = "visible";
    ui.document.emit("visibilitychange");
    await ui.clock.tick(0);
    assert.equal(ui.log.terminal, 1);
  });

  test("back online: checks at once instead of waiting for the next try", async () => {
    const ui = page(["down", "down", "down", "down", 200]);
    ui.connect().close();
    await ui.clock.tick(17_000);
    assert.equal(ui.log.asked.length, 4);
    ui.window.emit("online");
    await ui.clock.tick(0);
    assert.equal(ui.log.terminal, 1);
  });

  test("no endless loop: three reloads of the terminal within a minute", async () => {
    const storage = new Map();
    let now = 1_000_000;
    let reloads = 0;
    for (let i = 0; i < 6; i++) {
      const ui = page([200], { storage });
      ui.clock.now = now;
      ui.connect().close();
      await ui.clock.tick(2000);
      now = ui.clock.now;
      reloads += ui.log.terminal;
    }
    assert.equal(reloads, 3);
    const later = page([200], { storage });
    later.clock.now = now + 60_000;
    later.connect().close();
    await later.clock.tick(2000);
    assert.equal(later.log.terminal, 1);
  });

  test("damaged or blocked sessionStorage does not stop the reconnect", async () => {
    const damaged = page([200], { storage: new Map([["claudeCodeTerminalReloads", '{"a":1}']]) });
    const blocked = page([200], { storage: { get() { throw new Error("blocked"); } } });
    for (const ui of [damaged, blocked]) {
      ui.connect().close();
      await ui.clock.tick(2000);
      assert.equal(ui.log.terminal, 1);
    }
  });
});

describe("clipboard.js", () => {
  const TEXT = "Grüße 🏠\nzweite Zeile";
  const osc = (text, selection = "c") => `${selection};${Buffer.from(text).toString("base64")}`;

  // clipboard: "ok", "refused" (promise rejected) or "none" (plain HTTP)
  async function page(clipboard, { execCommand = true } = {}) {
    const copied = [];
    const areas = [];
    const term = { focused: 0, focus() { this.focused++; }, parser: { handlers: [], registerOscHandler(id, run) { this.handlers.push([id, run]); } } };
    const body = { children: [], appendChild(e) { this.children.push(e); }, removeChild(e) { this.children.splice(this.children.indexOf(e), 1); } };
    const navigator = clipboard === "none" ? {} : {
      clipboard: { writeText: (text) => (clipboard === "ok" ? (copied.push(text), Promise.resolve()) : Promise.reject(new Error("no"))) },
    };
    const ui = browser("clipboard.js", {
      document: {
        body,
        createElement: () => { const area = { style: {}, setAttribute() {}, select() { this.selected = true; } }; areas.push(area); return area; },
        execCommand: (command) => { if (command === "copy" && execCommand) copied.push(areas.at(-1).value); return execCommand; },
      },
      context: { navigator },
    });
    await ui.clock.tick(3000);
    ui.window.term = term;
    await ui.clock.tick(3000);
    const send = async (data) => { const result = term.parser.handlers[0][1](data); await ui.clock.tick(0); return result; };
    return { ...ui, term, copied, body, send };
  }

  test("attaches once, to OSC 52, as soon as ttyd has its terminal", async () => {
    const { term } = await page("ok");
    assert.deepEqual(term.parser.handlers.map(([id]) => id), [52]);
  });
  test("copied text reaches the clipboard, with umlauts and emoji", async () => {
    const { send, copied } = await page("ok");
    assert.equal(await send(osc(TEXT)), true);
    assert.equal(await send(osc("x", "")), true);
    assert.deepEqual(copied, [TEXT, "x"]);
  });
  test("a request to read the clipboard, nothing or broken data: copies nothing, answers nothing", async () => {
    const { send, copied, messages } = await page("ok");
    for (const data of ["c;?", "c;", ""]) assert.equal(await send(data), true);
    assert.deepEqual(messages, [], "not worth a message");
    assert.equal(await send("c;%%%"), true);
    assert.deepEqual(copied, []);
  });
  test("a very long text is dropped", async () => {
    const { send, copied } = await page("ok");
    await send(`c;${"A".repeat(1048580)}`);
    assert.deepEqual(copied, []);
    await send(`c;${"QUFB".repeat(1048576 / 4)}`);
    assert.equal(copied[0].length, 786432);
  });
  test("without the Clipboard API or its permission it copies through a text field", async () => {
    for (const mode of ["none", "refused"]) {
      const { send, copied, body, term } = await page(mode);
      await send(osc(TEXT));
      assert.deepEqual(copied, [TEXT], mode);
      assert.deepEqual(body.children, [], "text field removed");
      assert.equal(term.focused, 1, "keyboard input goes back to the terminal");
    }
  });
  test("the browser refuses both: a note in the console, no error, not the text itself", async () => {
    const { send, messages, term } = await page("refused", { execCommand: false });
    await send(osc("private text"));
    assert.equal(messages.length, 1);
    assert.ok(!messages[0].includes("private text"));
    assert.equal(term.focused, 1);
  });
});

describe("touch-scroll.js", () => {
  const ROW = 20;

  async function page({ coarse = true } = {}) {
    const wheels = [];
    const screen = { clientHeight: 24 * ROW, dispatchEvent: (event) => wheels.push(event) };
    const parent = new Target();
    const element = { parentElement: parent, querySelector: () => screen, contains: (node) => node === screen };
    class WheelEvent { constructor(type, init) { Object.assign(this, init, { type }); } }
    const window = { matchMedia: () => ({ matches: coarse }), term: { element, rows: 24 } };
    const ui = browser("touch-scroll.js", { window, context: { WheelEvent } });
    await ui.clock.tick(3000);
    const at = (...points) => points.map(([clientX, clientY]) => ({ clientX, clientY }));
    const touch = (type, ...points) => parent.emit(type, { target: screen, touches: at(...points) });
    // One finger along the points; returns the events of the moves and of the end
    const swipe = (first, ...rest) => {
      touch("touchstart", first);
      const moves = rest.map((point) => touch("touchmove", point));
      return { moves, end: touch("touchend") };
    };
    return { parent, wheels, touch, swipe, rows: () => wheels.reduce((sum, w) => sum + w.deltaY, 0) / ROW };
  }

  test("a swipe scrolls one row per row of finger travel, in the direction of the finger", async () => {
    const up = await page();
    up.swipe([50, 300], [50, 250], [50, 200]);
    assert.equal(up.rows(), 5);
    assert.ok(up.wheels.every((w) => w.type === "wheel" && w.deltaMode === 0 && Math.abs(w.deltaY) === ROW));
    const down = await page();
    down.swipe([50, 200], [50, 300]);
    assert.equal(down.rows(), -5);
  });
  test("a slow swipe loses nothing", async () => {
    const ui = await page();
    ui.swipe([50, 300], ...Array.from({ length: 100 }, (_, i) => [50, 299 - i]));
    assert.equal(ui.rows(), 5);
  });
  test("the app sees only the wheel, not the swipe", async () => {
    const ui = await page();
    const { moves, end } = ui.swipe([50, 300], [50, 250]);
    assert.ok(moves[0].prevented && moves[0].stopped && end.stopped);
    assert.deepEqual({ ...ui.parent.listener("touchmove").options }, { capture: true, passive: false });
  });
  test("a tap, also with a trembling finger, passes through", async () => {
    const ui = await page();
    const { moves, end } = ui.swipe([50, 300], [53, 291]);
    assert.ok(!moves[0].prevented && !end.stopped);
    assert.equal(ui.wheels.length, 0);
  });
  test("a sideways swipe does not scroll", async () => {
    const ui = await page();
    assert.ok(!ui.swipe([50, 300], [150, 260]).moves[0].prevented);
    assert.equal(ui.wheels.length, 0);
  });
  test("two fingers (zoom) are left alone, also when the second one comes later", async () => {
    const ui = await page();
    ui.touch("touchstart", [50, 300], [80, 300]);
    assert.ok(!ui.touch("touchmove", [50, 200], [80, 400]).prevented);
    ui.touch("touchend");
    ui.touch("touchstart", [50, 300]);
    ui.touch("touchmove", [50, 300], [80, 300]);
    ui.touch("touchmove", [50, 100]);
    assert.equal(ui.wheels.length, 0);
  });
  test("a touch outside the terminal is ignored", async () => {
    const ui = await page();
    ui.parent.emit("touchstart", { target: {}, touches: [{ clientX: 50, clientY: 300 }] });
    ui.touch("touchmove", [50, 100]);
    assert.equal(ui.wheels.length, 0);
  });
  test("devices without a touch screen get no listeners", async () => {
    const ui = await page({ coarse: false });
    assert.equal(ui.parent.listener("touchstart"), undefined);
  });
});
