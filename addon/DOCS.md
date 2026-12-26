# Claude Code

This app runs [Claude Code](https://docs.anthropic.com/en/docs/claude-code) inside Home Assistant. Open **Claude Code** in the sidebar to get a web terminal. Claude can read and change your configuration, look up entities, devices and areas, call services and search the bundled Home Assistant docs.

The [README](https://github.com/dktzde/hass-claude-code#readme) has all the details. This page covers what you need in daily use.

## First start

1. Start the app and open **Claude Code** in the sidebar.
2. Log in when Claude Code asks for it, with your Claude subscription or an Anthropic Console account. The login is kept across restarts and updates. With **ANTHROPIC_AUTH_TOKEN** set, Claude Code uses that token instead and needs no login.
3. On a phone, the login URL is hard to copy. Turn on **Mobile login**, restart the app, and tap the link in the Home Assistant notification instead.

## Options

- **ANTHROPIC_BASE_URL** (empty by default): another address for the API requests, for example an API gateway or another provider with an Anthropic-compatible API. Empty: the Anthropic API.
- **ANTHROPIC_AUTH_TOKEN** (empty by default): API key of that provider, sent as a bearer token. Empty: log in with `/login`. Home Assistant stores it in the app configuration; the app never writes it to the log.
- **ANTHROPIC_MODEL** (`opus` by default): any model name, for example `sonnet`, `opus` or `haiku` (each the newest model of its kind), a full name such as `claude-opus-5-5` (stays on that version), or a model name of another provider. Empty: the default model of Claude Code. `/model` in Claude Code still switches the model for the running session.
- **Protect internal files** (on by default): Claude Code cannot change Home Assistant's internal files under `/homeassistant/`. These are `.storage/` (registries, UI automations, dashboards, helpers), `.cloud/`, `deps/`, `tts/` and the recorder database `home-assistant_v2.db`. A broken `.storage/` file can keep Home Assistant from starting. Reading them still works. Turn the option off only to repair such a file on purpose. Scripts that open files themselves, for example Python or `sqlite3`, are not blocked; Claude is told not to use them for it.
- **Mobile login**: send the login link as a notification while Claude Code waits for the login.
- **Mobile tabs**: a tappable bar at the bottom of the terminal, with one tab per Claude Code window, a `+` button for another session, ⇧⇥ (Shift+Tab, switches the Claude Code mode) and Esc. Each tab shows the model and the effort of its session, for example `1:om`: model `o` Opus, `s` Sonnet, `h` Haiku, `f` Fable, and for other models `p` ("pro" in the name), `f` ("flash") or `?`; effort `l` low, `m` medium, `h` high, `x` xhigh, `X` max. This uses Claude Code's status line, so the tabs show their numbers only if you set a `statusLine` of your own.
- **Tab titles line** (off by default, only with Mobile tabs): a second line under the tabs shows the title of each session, or `new` before the first message. Tap a title for a popup with the full title, model and effort.
- **Tab status** (off by default, only with Mobile tabs): the character between the tab number and the model shows what the session does: `*` works, `_` done and waits for your next message, `!` waits for your answer (permission prompt, question or plan), a space for a new session. It comes from Claude Code hooks that run next to your own; with `disableAllHooks` the tab keeps its `:`. After an interrupt with Esc (key or button) the tab shows `_` too.
- **Swipe to scroll**: on a touch screen, a vertical swipe on the terminal scrolls like a mouse wheel, also inside Claude Code. Taps keep working.
- **Disable mouse support**: Claude Code stops capturing the mouse, so you can select text with a finger. Mouse wheel scrolling inside Claude Code stops working.
- **Agent view** (off by default): Claude Code's agent view. The left arrow on an empty prompt moves the session to the background and lists all background sessions, also with `/background` and `claude agents`. Off keeps every session in its own terminal or tab and starts no background service.
- **Test browser** (off by default): installs Chromium in the background on every start (about 160 MB to download, 330 MB of disk space), so Claude can open web pages such as your dashboards without a window and take screenshots. If the download fails, the app runs without the browser.
- **Additional packages**: extra Alpine packages, installed on every start (for example `vim`).

Changes to the options take effect after a restart of the app.

## Tips

- **Copy:** hold <kbd>Shift</kbd> and select text with the mouse. Text that Claude Code copies itself, for example with `/copy`, lands in the browser clipboard too, also on a phone.
- **Paste:** <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>V</kbd> on Linux.
- **Sessions keep running:** tmux keeps Claude Code running when you close the browser tab. A second browser tab shows the same session.
- **Reconnects by itself:** after a lost connection (computer asleep, app restarted) the terminal reconnects as soon as you look at the page again. If the Home Assistant login of the page expired meanwhile, the page reloads Home Assistant once.
- **Your own notes for Claude** go into `/homeassistant/CLAUDE.md`. Claude Code loads it into every session, so keep it short. The app describes its own environment in `/etc/claude-code/CLAUDE.md` and refreshes that file on every start.
- **Permanent tools:** packages you install with `apk add` are gone after a restart. Add them to **Additional packages** instead.
- **MQTT:** with the Mosquitto broker app installed, Claude gets the broker credentials as `MQTT_HOST`, `MQTT_PORT`, `MQTT_USERNAME` and `MQTT_PASSWORD`.

## Files

- `/homeassistant/`: your Home Assistant configuration. Read and write, apart from the protected files above.
- `/config/`: this app's own configuration folder. Read and write.
- `/share/`: storage shared between apps. Read and write.
- `/ssl/` and `/media/`: read-only.
- Only `/data` (login, history, memory, GitHub CLI login, git config) and these folders survive a restart.

## Updates

Home Assistant builds the app on your device. A GitHub Action checks every week for new versions of Claude Code, the system packages and the docs, and releases them as a normal app update. The changelog lists what changed.

## Help

If something does not work, check the app log first, then [open an issue](https://github.com/dktzde/hass-claude-code/issues).
