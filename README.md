<img src="addon/icon.png" alt="" width="96" align="right">

# Claude Code for Home Assistant

A Home Assistant app (called add-on before 2026) that runs [Claude Code](https://docs.anthropic.com/en/docs/claude-code) inside your Home Assistant instance. You get a web terminal in the sidebar, full access to your configuration and a built-in MCP server, so Claude can look up entities, call services and search the Home Assistant docs.

Every change to the app (pull request) and every weekly update is test-built for `amd64` and `aarch64`. **I have no `aarch64` hardware (such as a Raspberry Pi) to test on myself**, so on `aarch64` only these automatic test builds check the app, not a real device.
If something breaks after an update, please [open an issue](https://github.com/dktzde/hass-claude-code/issues).

![Claude Code in the Home Assistant sidebar: a session working on a GitHub repository, with the mobile_tabs bar at the bottom (tabs 1 to 4, Shift+Tab, + and Esc)](images/screenshot.jpg)

## Thanks

This app would not exist without two other projects:

- **[dkmaker/hass-claude-code](https://github.com/dkmaker/hass-claude-code)** created the app: the web terminal, the MCP server and the documentation search. This fork builds on it.
- **[YangXu1990uiuc/hass-claude-code](https://github.com/YangXu1990uiuc/hass-claude-code)** fixed the Docker build for pnpm 11 and made the Claude Code login survive app restarts. Both fixes are included here.

Thank you both!

## Features

- **Web terminal** in the Home Assistant sidebar via Ingress, no port forwarding needed
- **Home Assistant access** through an MCP server: search entities, devices and areas, read states, call services
- **Documentation search** across the Home Assistant user and developer docs, bundled with the app. Keyword search that also copes with identifiers like `light.turn_on` and corrects typos
- **Python 3 with PyYAML** included, for the scripts Claude likes to run, for example to read YAML configuration
- **MQTT clients** `mosquitto_pub` and `mosquitto_sub`, to inspect and test MQTT devices. With the Mosquitto broker app installed, the app gets the broker credentials from Home Assistant and passes them to Claude as `MQTT_HOST`, `MQTT_PORT`, `MQTT_USERNAME` and `MQTT_PASSWORD`
- **GitHub CLI** `gh`, for example to keep your configuration in a GitHub repository
- **Knows its environment**: on every start the app writes `/etc/claude-code/CLAUDE.md`, which Claude Code loads automatically. It lists the paths, MCP tools, APIs and command line tools. Your own notes for Claude go into `/homeassistant/CLAUDE.md`
- **Persistent sessions**: tmux keeps Claude running when you close the browser tab, and the page reconnects on its own after a lost connection. The Claude Code login, history and memory, the GitHub CLI login and the git config survive restarts
- **Weekly updates** of Claude Code, system packages and docs (see [Updates](#updates))

## Quick guide

- **Copy:** hold <kbd>Shift</kbd> and select text with the mouse. The selection goes straight to the clipboard. Text that Claude Code copies itself (for example with `/copy`) and copies in tmux copy mode land in the browser clipboard too.
- **Paste:** <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>V</kbd> on Linux.
- **Log in from a phone:** a finger cannot select the login URL in the terminal. Turn on `mobile_login` (see [Configuration](#configuration)) and restart the app. While Claude Code waits for the login, the app then sends the link as a notification in Home Assistant (bell icon in the sidebar or the app). Tap it, log in, then copy the code from the page and paste it into the terminal. It disappears once you are logged in. If you would rather select text in the terminal, turn on `disable_mouse` instead.
- **Second Claude session on a phone:** turn on `mobile_tabs` (see [Configuration](#configuration)) and restart the app. A bar at the bottom of the terminal then shows one tab per Claude Code window and a `+` button. Tap `+` to start another Claude Code in a new window, tap a number to switch; tap the active tab again for a popup with its full title, model and effort. To close a window, leave Claude Code with `/exit`. To scroll, use the mouse wheel, or on a phone swipe (`mobile_scroll`, on by default). Tap ⇧⇥ to send <kbd>Shift</kbd>+<kbd>Tab</kbd>, which switches the Claude Code mode (default, accept edits, plan, auto). Tap Esc on the far right to send <kbd>Esc</kbd> (for example to stop Claude Code or close a menu; in the tmux history it leaves the history). Selecting text works through tmux. Each tab shows its number, a letter for the model (`o` Opus, `s` Sonnet, `h` Haiku, `f` Fable; for other models through `anthropic_base_url` `p` for a model with "pro" and `f` for one with "flash" in its name, `?` for the rest) and a letter for the effort (`l` low, `m` medium, `h` high, `x` xhigh, `X` max), for example `1:om` (Opus, effort medium). Model and effort come from Claude Code's status line: the app sets a status line command of its own that prints nothing, but only if you have no `statusLine` in your settings; with your own, or before the first reply, the tab shows its number only. With `mobile_tab_titles` (off by default), a second line under the tabs shows what each tab works on: the session title Claude Code sets, or `new` before the first message. Tap a title for a popup with the full title, model and effort. With `mobile_tab_status` (off by default), the `:` in a tab shows what its session does: `1*om` works, `1_om` is done and waits for your next message, `1!om` waits for your answer (a permission prompt, a question or a plan to confirm), `1 om` is a new session; the popup says it in words. The app adds Claude Code hooks for this, next to your own hooks; with `disableAllHooks` the tab keeps its `:`. An interrupt with Esc runs no hook; after the Esc key or the Esc button the app looks into the session's transcript and switches the tab to `_`.
- **Second Claude session with a keyboard:** press <kbd>Ctrl</kbd>+<kbd>b</kbd>, then <kbd>c</kbd>. tmux opens a new window with a shell. Start Claude Code in it with:

  ```bash
  PATH=/root/.local/bin:$PATH claude-entrypoint.sh
  ```

  The new window is a login shell whose `PATH` lacks `/root/.local/bin`, so a plain `claude` ends in "claude: not found". Switch between the windows with <kbd>Ctrl</kbd>+<kbd>b</kbd>, then <kbd>n</kbd> (next) or <kbd>p</kbd> (previous). A second browser tab does not start a second session, it shows the same one.
- **Keep `CLAUDE.md` short:** Claude Code loads `/homeassistant/CLAUDE.md` and its memory index (`MEMORY.md`) into every session, so every line costs tokens each time. Keep only the rules every session needs there, plus a table of contents. Put details into separate topic files that Claude reads when the topic comes up.
- **Chat log:** the Stop hook in [`examples/chat-log-hook`](examples/chat-log-hook/) writes your prompts and Claude's answers into one Markdown file per day, with a separate file for the second session, so you can read an answer again after it has scrolled out of the terminal. Its README explains what it does and how to install it.
- **Usage tracker:** the scripts in [`examples/usage-tracker`](examples/usage-tracker/) write your daily token use with the cost at Claude API list prices and the weekly limit of `/usage` (with a projection to the reset) into CSV files, with an optional sensor for Home Assistant.

## Installation

1. Add the repository:

   [![Open your Home Assistant instance and show the add repository dialog.](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fdktzde%2Fhass-claude-code)

   Or manually: **Settings** > **Apps** > **Install app**, three-dot menu > **Repositories**, add `https://github.com/dktzde/hass-claude-code`.
2. Find **Claude Code** in the app store and select **Install**. Home Assistant builds the image on your device, which takes a few minutes the first time.
3. Select **Start** and open **Claude Code** in the sidebar.
4. Log in when Claude Code asks for it on first start, with your Claude subscription or an Anthropic Console account. The login is kept across restarts and updates. To use an API key or another provider with an Anthropic-compatible API instead, set `anthropic_auth_token` (and `anthropic_base_url`) in the configuration; Claude Code then needs no login.

## Configuration

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `anthropic_base_url` | str | empty | Exported as `ANTHROPIC_BASE_URL`: another address for the API requests, for example an API gateway or another provider with an Anthropic-compatible API. Empty: the Anthropic API |
| `anthropic_auth_token` | password | empty | Exported as `ANTHROPIC_AUTH_TOKEN`: API key of that provider, sent as a bearer token. Empty: log in with `/login`. Never written to the log |
| `anthropic_model` | str | `opus` | Exported as `ANTHROPIC_MODEL`: any model name, for example `sonnet`, `opus`, `haiku`, a full name such as `claude-opus-5-5`, or a model name of another provider. Empty: the default model of Claude Code |
| `protect_internal_files` | bool | `true` | Claude Code cannot change Home Assistant's internal files under `/homeassistant/`: `.storage/`, `.cloud/`, `deps/`, `tts/` and the recorder database `home-assistant_v2.db`. See [File access](#file-access) |
| `mobile_login` | bool | `false` | While Claude Code waits for the login, send the login link as a notification in Home Assistant, so you can tap it on a phone instead of copying it |
| `mobile_tabs` | bool | `false` | Tappable tabs and a `+` button at the bottom of the terminal, to start and switch between several Claude Code sessions from a phone, plus a Shift+Tab button and an Esc button. Each tab shows the model and the effort of its session, for example `1:om`. Turns on the mouse in tmux |
| `mobile_tab_titles` | bool | `false` | Only with `mobile_tabs`: a second line under the tabs with the title of each session (`new` before the first message). Tap a title for a popup with the full title, model and effort. Off: one line only |
| `mobile_tab_status` | bool | `false` | Only with `mobile_tabs`: the character between the tab number and the model shows what the session does: `*` works, `_` done and waits for your next message, `!` waits for your answer (permission prompt, question or plan), a space for a new session (also after `/clear`). Set by Claude Code hooks that run next to your own. Off: always `:` |
| `mobile_scroll` | bool | `true` | On a touch screen, a vertical swipe on the terminal scrolls like a mouse wheel, also inside Claude Code. Taps keep working; devices without a touch screen are not affected |
| `disable_mouse` | bool | `false` | Claude Code stops capturing the mouse, so a finger can select and copy text on a phone. Mouse wheel scrolling and clicks inside Claude Code stop working |
| `agent_view` | bool | `false` | Claude Code's [agent view](https://code.claude.com/docs/en/agent-view): the left arrow on an empty prompt moves the session to the background and lists all background sessions (also `/background` and `claude agents`). Off keeps every session in its own tab and starts no background service |
| `test_browser` | bool | `false` | Installs Chromium in the background on every start (about 160 MB to download, 330 MB of disk space), so Claude can open web pages such as your dashboards without a window, click through them and take screenshots. The terminal does not wait for it, and if the download fails, the app runs without the browser |
| `additional_packages` | list | `[]` | Extra Alpine packages, installed on every start (e.g. `vim`) |

## Updates

The Home Assistant Supervisor builds apps with the Docker layer cache. A build step only runs again if something in it changes, so a plain "install the latest version" stays at the version of the first install forever, even after a rebuild.

This app therefore pins everything that should update in `addon/Dockerfile`:

- `CLAUDE_CODE_VERSION`: the Claude Code version (currently **2.1.355**)
- `PACKAGES_STAMP`: a hash of `addon/packages.txt`, the list of installed Alpine package versions
- `DOCS_STAMP`: the git tree hash of the bundled docs

The npm dependencies of the MCP server are pinned by `addon/mcp-server/pnpm-lock.yaml`, which the build installs with `--frozen-lockfile`.

Every Saturday at 05:47 UTC (07:47 CEST / 06:47 CET), the GitHub Action [`update-claude-code.yml`](.github/workflows/update-claude-code.yml) does the following:

1. Checks for a new Claude Code release.
2. Regenerates the docs from the upstream Home Assistant repositories.
3. Updates the npm dependencies within their major versions.
4. Test-builds the app for `amd64` and `aarch64` (each on a GitHub runner of that architecture), reads the installed package versions, runs every MCP tool against a mock Home Assistant and starts the app like the Supervisor does (s6, ttyd, tmux, Claude Code, stop).
5. If anything changed and both test builds passed, updates the pins, bumps the app version, writes the changelog and pushes.

Home Assistant then offers a normal app update. The changelog marks these updates as **Automated update** and lists what changed. If nothing changed, nothing is released.

Every app version, weekly or by hand, also gets a [GitHub release](https://github.com/dktzde/hass-claude-code/releases) with its changelog entry. Home Assistant does not need it; watch the repository for releases (Watch → Custom → Releases) to get a message for each new version.

Some updates stay a manual decision because they can need code changes. The same Action opens an issue for each of them:

- New commits in the two projects above, so useful fixes can be taken over by hand
- A new version of the base image `ghcr.io/hassio-addons/base`, or support of the installed Alpine version ending soon. The issue shows until when the installed Alpine version gets updates for its main and its community repository, plus the support end of Python and Node.js, with dates from [endoflife.date](https://endoflife.date)
- New major versions of npm dependencies. npm publishes no end-of-support dates, so for each package the issue shows whether its installed line still gets updates and when it got the last one

For the base image and the npm majors, the Action [`prepare-update.yml`](.github/workflows/prepare-update.yml) then prepares a pull request on its own: it makes the change with a new app version and changelog entry, builds and tests the app for both architectures, compares it with the current version (MCP tools, docs search, app start, versions, packages), rates the risk in the pull request text and asks CodeRabbit for a review. Nothing is merged automatically: I review each of these pull requests and merge it by hand.

[`MAINTENANCE.md`](MAINTENANCE.md) has the checklists for these two updates, the pitfalls of earlier ones and how the prepared pull requests work. A run started by hand on a branch other than `main` is a test run: it builds and checks the image, but never publishes anything and never changes issues.

If a run fails, the Action opens the issue "Update add-on failed" with a link to the log, comments on it for each further failure and closes it after the next successful run. A failed run never publishes anything, so the app on your device is not affected.

To update by hand, run the `/update-claude` skill in this repository, or bump `CLAUDE_CODE_VERSION` in `addon/Dockerfile` and `version` in `addon/config.yaml`.

## MCP tools

The built-in MCP server `home-assistant` gives Claude these tools:

| Tool | Description |
|------|-------------|
| `search_entities` | Search entities by name, domain or area |
| `get_entity_state` | Get state and attributes of an entity |
| `call_service` | Call any service (turn on lights, run automations, etc.) |
| `search_automations` | Search automations |
| `get_ha_config` | Get the core configuration |
| `list_areas` | List all areas |
| `search_devices` | Search the device registry |
| `get_config_entries` | List integration config entries |
| `search_docs` | Search the user and developer docs |
| `read_doc` | Read a documentation file |
| `get_doc_stats` | Get documentation index statistics |

## File access

| Path | Content | Access |
|------|---------|--------|
| `/homeassistant/` | Home Assistant configuration, including `.storage/` | Read/write |
| `/config/` | App configuration | Read/write |
| `/share/` | Storage shared between apps | Read/write |
| `/ssl/` | Certificates | Read-only |
| `/media/` | Media files | Read-only |

Home Assistant manages `.storage/` (entity, device and area registries, UI automations, dashboards, helpers), `.cloud/`, `deps/`, `tts/` and the recorder database `home-assistant_v2.db` itself, and a broken `.storage/` file can keep Home Assistant from starting. With `protect_internal_files` on (the default), the app writes deny rules into `/etc/claude-code/managed-settings.json`, so Claude Code's file tools cannot change them. The rules apply in every permission mode, also with bypass permissions, and your own Claude Code settings cannot lift them. They also cover file commands Claude Code recognizes in shell commands (`cat`, `sed`, `tee`, `> file`), but not every program that opens files itself, for example a Python script or `sqlite3`; the generated `CLAUDE.md` tells Claude not to use those for it. Reading stays possible. To repair such a file on purpose, turn the option off and restart the app.

On every start, the app writes `/etc/claude-code/CLAUDE.md` with an overview of the paths, tools and APIs, which Claude Code loads automatically. `/homeassistant/CLAUDE.md` is for your own notes: the app creates it if it is missing and never changes an existing one.

## How it is built

The image is built in two stages:

1. **Builder:** installs the MCP server dependencies, clones the docs from this repository and builds a keyword search index.
2. **App image:** based on the base image of the Home Assistant Community Apps. Installs Claude Code, Python 3 with PyYAML, the MQTT clients, Node.js, ttyd, tmux and a few tools, and copies in the MCP server, the index and the docs.

s6-overlay starts the services: environment setup, optional packages, and finally ttyd, which runs Claude Code inside tmux. The image saves ttyd's own web page at build time, and the ttyd service adds the scripts from `addon/rootfs/usr/share/ttyd-addon/` to it (`reconnect.js`: reconnect on its own, also after the Ingress session expired; `clipboard.js`: copy into the browser clipboard; `touch-scroll.js`: swipe to scroll, with `mobile_scroll`). Claude Code starts the MCP server itself as a child process over stdio, so it needs no network port.

```
addon/
  config.yaml          # App manifest
  Dockerfile           # Two-stage build with version and cache pins
  packages.txt         # Installed package versions, written by the weekly Action
  rootfs/              # s6 services and the Claude entrypoint
  mcp-server/src/      # MCP server: Home Assistant API, WebSocket API, docs search
docs/                  # Bundled Home Assistant docs, generated weekly
examples/
  chat-log-hook/       # Optional Stop hook: daily Markdown log of your chats
  usage-tracker/       # Optional: daily token costs and weekly limit as CSV + sensor
```

## Local development

```bash
docker build -t claude-code-addon addon/
docker run -it -e SUPERVISOR_TOKEN=fake -e ANTHROPIC_API_KEY=your-key claude-code-addon
```

## Supported architectures

- `amd64`: test-built for every pull request that changes the app and for every weekly update, and tested on my own device
- `aarch64` (for example Raspberry Pi 4 and 5): test-built for every pull request that changes the app and for every weekly update on an `arm64` runner of GitHub Actions, with the same checks as `amd64` ([`test-build.yml`](.github/workflows/test-build.yml), [`update-claude-code.yml`](.github/workflows/update-claude-code.yml)). I have no `aarch64` hardware to test on myself, so it is **not tested on a real device**. If something breaks there, please [open an issue](https://github.com/dktzde/hass-claude-code/issues)

## License

The original code by [dkmaker](https://github.com/dkmaker/hass-claude-code) has no license. Changes made in this fork by dktzde are licensed under MIT.

---

*Fittingly, this app was itself developed with the help of Claude Code.*
