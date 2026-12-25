// A small stand-in for the browser: runs a script of ttyd-addon with a clock
// that only moves with tick(), events, a WebSocket and a sessionStorage.
import vm from "node:vm";
import { read } from "./repo.mjs";

class Clock {
  now = 1_000_000;
  #timers = new Map();
  #id = 0;
  setTimeout = (run, ms = 0) => { this.#timers.set(++this.#id, { run, at: this.now + ms }); return this.#id; };
  setInterval = (run, ms) => { this.#timers.set(++this.#id, { run, at: this.now + ms, every: ms }); return this.#id; };
  clear = (id) => { this.#timers.delete(id); };
  // Moves the clock and lets promises settle after each timer
  async tick(ms) {
    const end = this.now + ms;
    for (;;) {
      await new Promise(setImmediate);
      const next = [...this.#timers].filter(([, t]) => t.at <= end).sort((a, b) => a[1].at - b[1].at)[0];
      if (!next) break;
      const [id, timer] = next;
      this.now = Math.max(this.now, timer.at);
      if (timer.every) timer.at += timer.every; else this.#timers.delete(id);
      timer.run();
    }
    this.now = end;
  }
}

// addEventListener/dispatch with the capture phase first, as touch-scroll.js needs it
export class Target {
  #listeners = [];
  constructor(fields = {}) { Object.assign(this, fields); }
  addEventListener(type, run, options) { this.#listeners.push({ type, run, options }); }
  emit(type, fields = {}) {
    const event = { type, target: this, stopped: false, prevented: false, ...fields };
    event.stopPropagation = () => { event.stopped = true; };
    event.preventDefault = () => { event.prevented = true; };
    for (const { type: t, run } of this.#listeners) if (t === type) run(event);
    return event;
  }
  listener(type) { return this.#listeners.find((l) => l.type === type); }
}

export function browser(script, globals = {}) {
  const clock = new Clock();
  const document = Object.assign(new Target(), { visibilityState: "visible" }, globals.document);
  const messages = [];
  const console = { log: (...m) => messages.push(m.join(" ")), warn: (...m) => messages.push(m.join(" ")) };
  class FakeDate extends Date { static now() { return clock.now; } }
  const window = Object.assign(new Target(), globals.window);
  // window is the global object of the page, so its names are globals as well
  const context = vm.createContext({
    window, document, console, Date: FakeDate, atob, TextDecoder, AbortController,
    setTimeout: clock.setTimeout, setInterval: clock.setInterval, clearTimeout: clock.clear,
    ...globals.context,
  });
  vm.runInContext(read("addon/rootfs/usr/share/ttyd-addon", script), context, { filename: script });
  return { clock, document, window, messages };
}
