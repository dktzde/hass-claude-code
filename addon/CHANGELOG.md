## 0.25.2

<sub>2026-12-26</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/51941919229))
- Update Claude Code to 2.1.358
- Update system packages: `apk-tools-3.0.15-r0`, `libapk-3.0.15-r0`
- Update npm dependencies of the MCP server: `@hono/node-server@2.2.0`, `@isaacs/nonrecursive-glob-match@1.1.11`, `glob@15.0.12`, `hono@4.13.28`, `ip-address@10.7.8`, `minimatch@11.0.23`, `path-scurry@4.1.5`
- Update the bundled Home Assistant docs (1 files changed)

## 0.25.1

<sub>2026-12-26</sub>

- **Fix `mobile_login`:** the login link is sent as a notification even if another link stands above it in the terminal
- **Fix `read_doc` of the MCP server:** it reads only files of the bundled Home Assistant docs. Before, a path with `../` could read any file of the app
- `get_entity_state` and `call_service` refuse `.` and `..` as a name, which led to another address of the Home Assistant API
- The Documentation tab describes the option **Agent view**
- Fix the script that updates the bundled user docs: the index of the pages was empty, and the list of changed pages had wrong entries. The next docs update brings the complete index

## 0.25.0

<sub>2026-12-25</sub>

- **New option `test_browser` (Test browser), off by default.** Installs Chromium and an emoji font in the background on every start (about 160 MB to download, 330 MB of disk space), so Claude can open web pages such as your dashboards without a window, click through them and take screenshots. The terminal does not wait for the download. If it fails, it is retried after 20 seconds, 2 minutes and 10 minutes, and the app runs without the browser

## 0.24.1

<sub>2026-12-22</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/51064665453))
- Update Claude Code to 2.1.355
- Update system packages: `apk-tools-3.0.14-r0`, `libapk-3.0.14-r0`
- Update npm dependencies of the MCP server: `glob@15.0.9`, `minimatch@11.0.20`
- Update the bundled Home Assistant docs (2 files changed)

## 0.24.0

<sub>2026-12-20</sub>

- **New option `agent_view` (Agent view), off by default.** Claude Code's agent view moves a session to a background service when you press the left arrow on an empty prompt. The session then leaves its tab, and the tab no longer shows its model or status. Off sets `CLAUDE_CODE_DISABLE_AGENT_VIEW`, so every session stays in its tab and no background service starts. Turn it on to use the left arrow, `/background` and `claude agents` as before

## 0.23.0

<sub>2026-12-19</sub>

- **Automated update** by the GitHub Action "Prepare update PR" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/50503570959)), merged after review
- Update the development tool `@types/node` of the MCP server to version 26 (was 24)

## 0.22.1

<sub>2026-12-19</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/50503127194))
- Update system packages: `ada-libs-4.1.1-r0`, `alpine-baselayout-3.8.0-r0`, `alpine-baselayout-data-3.8.0-r0`, `alpine-release-3.25.1-r0`, `bash-5.3.9-r2`, `busybox-1.38.0-r13`, `busybox-binsh-1.38.0-r13`, `curl-8.24.0-r0`, `git-2.56.1-r0`, `git-init-template-2.56.1-r0` and 29 more
- Update the bundled Home Assistant docs (2 files changed)

## 0.22.0

<sub>2026-12-19</sub>

- **Automated update** by the GitHub Action "Prepare update PR" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/50479684892)), merged after review
- Update the base image to 22.0.0 (was 21.1.1): Alpine 3.24 → 3.25, Python 3.14, Node.js 24 → 26

## 0.21.4

<sub>2026-12-19</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/50479233424))
- Update Claude Code to 2.1.353
- Update system packages: `apk-tools-3.0.13-r0`, `busybox-1.37.0-r35`, `busybox-binsh-1.37.0-r35`, `libapk-3.0.13-r0`, `sqlite-libs-3.54.1-r1`, `ssl_client-1.37.0-r35`
- Update npm dependencies of the MCP server: `@hono/node-server@2.1.13`, `@isaacs/nonrecursive-glob-match@1.1.9`, `@modelcontextprotocol/sdk@1.32.3`, `@typescript/typescript-aix-ppc64@7.1.2`, `@typescript/typescript-android-arm64@7.1.2`, `@typescript/typescript-darwin-arm64@7.1.2`, `@typescript/typescript-darwin-x64@7.1.2`, `@typescript/typescript-freebsd-arm64@7.1.2`, `@typescript/typescript-freebsd-x64@7.1.2`, `@typescript/typescript-linux-arm64@7.1.2` and 19 more
- Update the bundled Home Assistant docs (1 files changed)

## 0.21.3

<sub>2026-12-16</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/49727573267))
- Update Claude Code to 2.1.348
- Update npm dependencies of the MCP server: `@hono/node-server@2.1.12`, `glob@15.0.5`, `hono@4.13.27`, `path-scurry@4.1.2`

## 0.21.2

<sub>2026-12-14</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/49347635779))
- Update npm dependencies of the MCP server: `hono@4.13.26`, `minimatch@11.0.13`, `tsx@4.23.16`
- Update the bundled Home Assistant docs (1 files changed)

## 0.21.1

<sub>2026-12-13</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/49104695308))
- Update system packages: `libcrypto3-3.5.9-r2`, `libssl3-3.5.9-r2`

## 0.21.0

<sub>2026-12-13</sub>

- **Automated update** by the GitHub Action "Prepare update PR" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/49097757680)), merged after review
- Update the base image to 21.1.1 (was 21.0.11): Alpine 3.24.4, Python 3.14, Node.js 24

## 0.20.1

<sub>2026-12-13</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/49097373711))
- Update the bundled Home Assistant docs (2 files changed)

## 0.20.0

<sub>2026-12-13</sub>

- **Automated update** by the GitHub Action "Prepare update PR" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/49084381109)), merged after review
- Update the npm package `glob` of the MCP server to version 15 (was 14)

## 0.19.7

<sub>2026-12-12</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/49026018127))
- Update Claude Code to 2.1.346
- Update system packages: `apk-tools-3.0.12-r0`, `libapk-3.0.12-r0`, `libffi-3.8.3-r0`, `nodejs-24.24.0-r0`, `pyc-3.14.11-r0`, `python3-3.14.11-r0`, `python3-ndbm-3.14.11-r0`, `python3-pyc-3.14.11-r0`, `python3-pycache-pyc0-3.14.11-r0`, `sqlite-libs-3.54.1-r0`
- Update npm dependencies of the MCP server: `@types/node@24.19.5`, `brace-expansion@5.1.4`, `express-rate-limit@8.7.6`, `glob@14.0.9`, `hono@4.13.24`, `jose@6.3.1`, `lru-cache@11.6.0`, `minimatch@11.0.12`, `qs@6.17.2`
- Update the bundled Home Assistant docs (17 files changed)

## 0.19.6

<sub>2026-12-11</sub>

- **MCP server: `search_entities` finds entities by area.** The area filter never matched, and every result showed `area: null`, because entity states carry no area. The area now comes from Home Assistant itself, also for entities that get it from their device. The filter takes part of an area name or id, or the exact name or alias (for example a second name of a room)

## 0.19.5

<sub>2026-12-08</sub>

- **AppArmor profile allows the capability `setfcap`** (still in complain mode). The test phase on a real device logged `apk` setting file capabilities of a package it installed; in enforce mode this would have failed. The AppArmor test in the build now also sets a file capability with `setcap`

## 0.19.4

<sub>2026-12-08</sub>

- **The Supervisor now waits up to 40 seconds for the app to stop** (was 90). Two and a half weeks of measurements on a real device: a normal stop takes about 5 seconds, the slowest one caused by the app itself 24 seconds. A hanging stop, for example while Home Assistant shuts down, now ends sooner

## 0.19.3

<sub>2026-12-05</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/47532074764))
- Update Claude Code to 2.1.337
- Update system packages: `apk-tools-3.0.11-r0`, `busybox-1.37.0-r32`, `busybox-binsh-1.37.0-r32`, `libapk-3.0.11-r0`, `ssl_client-1.37.0-r32`, `xz-libs-5.8.5-r0`
- Update npm dependencies of the MCP server: `brace-expansion@5.1.2`, `cross-spawn@7.1.2`, `glob@14.0.7`, `ip-address@10.7.7`, `jose@6.2.19`, `lru-cache@11.5.4`, `minimatch@11.0.10`, `path-scurry@3.0.3`
- Update the bundled Home Assistant docs (23 files changed)

## 0.19.2

<sub>2026-11-28</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/46155193564))
- Update Claude Code to 2.1.332
- Update system packages: `libexpat-2.11.0-r0`, `libffi-3.8.2-r0`, `pyc-3.14.10-r2`, `python3-3.14.10-r2`, `python3-ndbm-3.14.10-r3`, `python3-pyc-3.14.10-r2`, `python3-pycache-pyc0-3.14.10-r2`, `zstd-libs-1.6.0-r1`
- Update npm dependencies of the MCP server: `@types/node@24.19.4`, `brace-expansion@5.1.0`, `hono@4.13.23`
- Update the bundled Home Assistant docs (6 files changed)

## 0.19.1

<sub>2026-11-24</sub>

### Fixes

- Mobile tabs (option `mobile_tab_status`): a new session no longer switches from a space to `_` about a minute after a start or `/clear` without any message. Claude Code sends its "waiting for input" notification then as well

## 0.19.0

<sub>2026-11-24</sub>

**⚠️ The new AppArmor profile ships in complain mode for a test phase. During this phase the app is less restricted than before**: Docker's default profile, which ran the app until now, blocked some kernel accesses; the new profile only logs them in the host journal (`apparmor="ALLOWED"`) and blocks nothing. A later version switches the profile to enforce mode. If you rely on the stricter isolation, wait with this update until then.

### Changes

- **AppArmor profile, in complain mode.** Home Assistant runs the app with a profile of its own instead of Docker's default profile, which adds one point to the security rating. It allows all files, programs and the network (Claude Code needs them), keeps every restriction of Docker's default profile and allows only the capabilities the app needs. In complain mode the profile does not stop the app: what it would block is only logged in the host journal (`apparmor="ALLOWED"`)

### Maintenance

- Every pull request and every weekly update test the profile in enforce mode on both architectures

## 0.18.0

<sub>2026-11-24</sub>

### Changes

- **Mobile tabs: status of each session (new option `mobile_tab_status`, off by default).** The `:` in a tab shows what the session does: `*` works, `_` done and waits for your next message, `!` waits for your answer (permission prompt, question or plan), a space for a new session. Claude Code hooks set it; they run next to your own hooks. The popup of the active tab names the status in words. `mobile_tab_titles` and `mobile_tab_status` can be turned on independently

### Fixes

- Documentation tab: the tab titles line is off by default (since 0.16.0)

## 0.17.0

<sub>2026-11-24</sub>

### Changes

- **Mobile tabs: letters for other models.** With `anthropic_base_url` (another Anthropic-compatible API), a tab shows `p` for a model with "pro" in its name and `f` for one with "flash", instead of `?` for both

### Maintenance

- `addon/build.yaml` is removed. The Supervisor takes the base image from the Dockerfile since version 2026.04.0 and warned on every update that `build.yaml` is deprecated. The image stays the same

## 0.16.2

<sub>2026-11-23</sub>

### Fixes

- **The Supervisor waits up to 90 seconds for the app to stop** before it kills it (default 10). A normal stop still takes about 5 seconds. Under load, right after the image build of an update, one stop took 24 seconds and the app was killed (exit code 137)
- **A normal stop leaves no error code** when s6 stops ttyd with SIGTERM, so Home Assistant does not show the app as failed after a manual stop
- **If ttyd fails while the app starts, the start fails** with the error in the log, instead of s6 restarting ttyd over and over
- **Option `additional_packages`: fetching the package indexes is retried after 20 seconds and after 2 minutes** before the start fails, for example when the network is not up yet right after a host start
- These follow the [Tailscale app](https://github.com/hassio-addons/app-tailscale) of the Home Assistant Community Apps

### Documentation

- README and the Documentation tab say app instead of add-on, as Home Assistant does since 2026

## 0.16.1

<sub>2026-11-23</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/45141233952))
- Update npm dependencies of the MCP server: `hono@4.13.20`, `pkce-challenge@5.0.2`
- Update the bundled Home Assistant docs (1 files changed)

## 0.16.0

<sub>2026-11-23</sub>

### Changes

- **Option `mobile_tab_titles` is off by default now:** a fresh install shows one line of tabs. Existing installs keep the value they have saved
- **Option `mobile_scroll` is on by default now:** swipe to scroll works on a phone right away. Existing installs keep the value they have saved
- **A tap on the active tab opens its popup** with the full title, model and effort, also without the tab titles line. A tap on another tab still switches to it
- Option `anthropic_auth_token`: the description now says "Empty: log in with `/login`"
- **A stored `api_key` from 0.1.x is no longer removed on start,** as it may be the only copy of the key. The log warns instead that it is unused and says where the key belongs now (`anthropic_auth_token`) or to log in with `/login`. Saving the configuration once removes it

## 0.15.0

<sub>2026-11-22</sub>

### Changes

- **Mobile tabs show the model and the effort in the tab itself,** for example `1:om` (tab 1, Opus, effort medium). Sometimes I no longer knew which effort the current session was running with, hence the model and the effort right in the tab. All letters are lower case now: model `o` Opus, `s` Sonnet, `h` Haiku, `f` Fable, `?` other; effort `l` low, `m` medium, `h` high, `x` xhigh, `X` max. Before the first reply, or with a status line of your own, the tab shows its number only
- **New option `mobile_tab_titles`** (Tab titles line, on by default, only with `mobile_tabs`): turns the second line under the tabs on or off. It now shows the session titles only, with more room for each, and `new` for a session without a title yet instead of `Claude Code`. Turn it off for a single line, as before 0.14.0
- The `+` button of `mobile_tabs` is one column wider
- README: a screenshot of the add-on

## 0.14.3

<sub>2026-11-22</sub>

### Fixes

- The Docker build retries `apk` after 20 seconds and again after 2 minutes. The Supervisor builds the add-on on the user's own network; a short outage made the update to 0.14.2 fail with `Network unreachable` while fetching the Alpine package index

## 0.14.2

<sub>2026-11-22</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/44977664923))
- Update system packages: `tzdata-2026f-r0`

## 0.14.1

<sub>2026-11-22</sub>

New base image (dktzde/hass-claude-code#56).

### Changes

- Base image `ghcr.io/hassio-addons/base` 21.0.11 (was 21.0.10): Alpine 3.24.4 and tzdata 2026f. Alpine stays at 3.24, so Python 3.14 and Node.js 24 stay the same. bashio, s6-overlay and tempio are unchanged

## 0.14.0

<sub>2026-11-22</sub>

### Changes

- **Mobile tabs show what each tab works on:** a second line under the tab bar shows one entry per tab: one letter for the model, one for the effort, and the session title that Claude Code sets, for example `Oh:Hass-cla…` (Opus, effort high). Model: `O` Opus, `S` Sonnet, `H` Haiku, `F` Fable, `?` other. Effort: `l` low, `m` medium, `h` high, `x` xhigh, `X` max, `?` unknown. The title gets shorter the more tabs there are, so the line fits on a phone. Tap an entry for a popup with the full title, model and effort; tap the popup or press a key to close it.
- Model and effort come from Claude Code's status line. The add-on sets its own status line command for this (it prints nothing), but only if you have no `statusLine` of your own in your settings; then the line shows the titles only.

## 0.13.6

<sub>2026-11-21</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/44910244313))
- Update Claude Code to 2.1.330
- Update npm dependencies of the MCP server: `@hono/node-server@2.1.11`, `express-rate-limit@8.7.5`, `jose@6.2.18`, `object-inspect@1.14.0`
- Update the bundled Home Assistant docs (2 files changed)

## 0.13.5

<sub>2026-11-20</sub>

### Changes

- **New sidebar icon:** the Home Assistant sidebar now shows `mdi:console-network` (terminal with network) instead of the robot, matching the new terminal logo.

## 0.13.4

<sub>2026-11-20</sub>

### Changes

- **New icon and logo:** a dark terminal with the prompt `>`, a large block cursor and the tab bar below (tab 1 orange, tab 2 grey), like the add-on itself.

## 0.13.3

<sub>2026-11-19</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/44560991201))
- Update Claude Code to 2.1.328
- Update npm dependencies of the MCP server: `@hono/node-server@2.1.9`, `better-sqlite3@13.2.0`, `hono@4.13.19`, `minimatch@11.0.9`, `router@2.3.0`
- Update the bundled Home Assistant docs (4 files changed)

## 0.13.2

<sub>2026-11-19</sub>

### Changes

- **Mobile tabs:** the ↑/↓ scroll buttons and the page counter are gone from the bar. Scroll with the mouse wheel, or on a phone with `mobile_scroll` (swipe to scroll). The bar now has the tabs, ⇧⇥, `+` and Esc. Enter is no longer bound by tmux.

## 0.13.1

<sub>2026-11-14</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/43610361326))
- Update the bundled Home Assistant docs (1 files changed)

## 0.13.0

<sub>2026-11-14</sub>

The web terminal reconnects on its own, also after the computer slept.

### Changes

- When the connection of the terminal breaks, the page now reconnects by itself as soon as you look at it again. Pressing Enter at "Press ⏎ to Reconnect" is no longer needed
- After a laptop sleep, a phone in the background or a frozen browser tab, Enter at "Press ⏎ to Reconnect" did nothing; only reloading the page in the address bar helped. Cause: Home Assistant lets the browser into the add-on with an Ingress session, which expires while the page does not run, and the web terminal (ttyd 1.7.7) tried once more with the expired session only. The page now notices the expired session and reloads Home Assistant once, which starts a new session, as a manual reload does
- While the add-on or Home Assistant restarts, the page keeps trying (after 2 s, 4 s, 8 s, up to every 30 s) and reconnects when they are back

## 0.12.4

<sub>2026-11-14</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/43595157323))
- Update Claude Code to 2.1.325
- Update npm dependencies of the MCP server: `@hono/node-server@2.1.8`, `better-sqlite3@13.1.1`, `brace-expansion@5.0.13`, `encodeurl@2.0.3`, `glob@14.0.6`, `hono@4.13.18`, `minimatch@11.0.8`
- Update the bundled Home Assistant docs (1 files changed)

## 0.12.3

<sub>2026-11-12</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/43183046940))
- Update Claude Code to 2.1.322
- Update system packages: `git-2.54.1-r0`, `git-init-template-2.54.1-r0`, `nodejs-24.22.3-r0`
- Update npm dependencies of the MCP server: `express-rate-limit@8.7.4`, `hono@4.13.17`, `jose@6.2.17`, `minimatch@11.0.7`
- Update the bundled Home Assistant docs (10 files changed)

## 0.12.2

<sub>2026-11-07</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/42370244586))
- Update Claude Code to 2.1.319
- Update system packages: `zlib-1.4-r0`
- Update npm dependencies of the MCP server: `@isaacs/nonrecursive-glob-match@1.1.0`, `glob@14.0.4`, `minimatch@11.0.5`

## 0.12.1

<sub>2026-11-05</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/42114645702))
- Update system packages: `alpine-release-3.24.4-r0`
- Update the bundled Home Assistant docs (2 files changed)

## 0.12.0

<sub>2026-11-05</sub>

Set the API address, a token and any model name in the configuration.

### Changes

- New option `anthropic_base_url` (shown as **ANTHROPIC_BASE_URL**, empty by default): another address for the API requests, for example an API gateway or another provider with an Anthropic-compatible API
- New option `anthropic_auth_token` (shown as **ANTHROPIC_AUTH_TOKEN**, empty by default): API key of that provider, sent as a bearer token. With it set, Claude Code needs no login. The field is masked in the configuration form, and the add-on never writes the token to the log
- The selection **Model** (`default`, `sonnet`, `opus`, `haiku`) is replaced by the free text option `anthropic_model` (shown as **ANTHROPIC_MODEL**, `opus` by default). It takes any model name, for example `sonnet`, a full name such as `claude-opus-5-5`, or a model name of another provider
- Empty options set nothing, so Claude Code keeps its own defaults (Anthropic API, login, default model)
- The add-on log and the generated `CLAUDE.md` show only scheme and host of **ANTHROPIC_BASE_URL**, never a login, path or query in it. With an `http://` address and a token set, the log warns that the token goes over the network unencrypted

### Upgrade notes

- A saved model `sonnet`, `opus` or `haiku` moves to **ANTHROPIC_MODEL** on the first start. `default` becomes `opus`; clear the field to get the default model of Claude Code again
- The model is now passed to Claude Code as the variable `ANTHROPIC_MODEL` instead of `--model`. `/model` in Claude Code still switches it for the running session

## 0.11.3

<sub>2026-11-05</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/41987001586))
- Update npm dependencies of the MCP server: `ip-address@10.7.6`
- Update the bundled Home Assistant docs (17 files changed)

## 0.11.2

<sub>2026-11-05</sub>

- The browser no longer asks "Leave site?" when you leave the add-on page in Home Assistant. The web terminal (ttyd) asked this because it assumes that closing the page ends the running command. In this add-on tmux keeps Claude Code running, and the page reconnects to the same session when you open it again

## 0.11.1

<sub>2026-11-04</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/41813710749))
- Update Claude Code to 2.1.318
- Update system packages: `apk-tools-3.0.9-r0`, `libapk-3.0.9-r0`, `libexpat-2.10.0-r0`
- Update npm dependencies of the MCP server: `@hono/node-server@2.1.6`, `express-rate-limit@8.7.3`, `hono@4.13.16`, `jose@6.2.15`, `minimatch@11.0.4`

## 0.11.0

<sub>2026-11-04</sub>

Scroll with a swipe on a phone.

### Changes

- New option `mobile_scroll` (off by default). On a touch screen, a vertical swipe on the terminal then scrolls like a mouse wheel, also inside Claude Code. Until now a swipe scrolled nothing while Claude Code was running, because the web terminal (xterm.js 5 in ttyd 1.7.7) ignores touch gestures while a program uses the mouse
- Taps keep working: tapping to open the keyboard and the tabs of `mobile_tabs` behave as before. Devices without a touch screen are not affected
- Works with and without `mobile_tabs`. The ↑/↓ buttons of `mobile_tabs` stay

## 0.10.0

<sub>2026-11-04</sub>

Text that Claude Code copies now lands in the clipboard of your browser, also on a phone.

### Changes

- When Claude Code copies text (for example with `/copy`), it hands the text to tmux, and tmux sends it to the terminal as an OSC 52 sequence. The same happens when you copy in tmux copy mode, for example by selecting with the mouse while `mobile_tabs` is on. The web terminal (ttyd 1.7.7) threw these sequences away. A small script in the terminal page now writes them into the browser clipboard
- Only copies made through tmux reach the clipboard. Text that a program merely prints cannot change it, and requests to read the clipboard are never answered
- Without the Clipboard API of the browser (Home Assistant over plain HTTP), the script falls back to the older copy command of the browser
- No option and no tmux setting needed. If the script cannot be added, the terminal works as before and the add-on log shows a warning

## 0.9.0

<sub>2026-11-04</sub>

Claude Code can no longer change Home Assistant's internal files. A broken `.storage/` registry can keep Home Assistant from starting; until now only the generated `CLAUDE.md` asked Claude to leave these files alone.

### Changes

- New option `protect_internal_files`, **on by default, also for existing installations**. The add-on writes deny rules (`permissions.deny`) into `/etc/claude-code/managed-settings.json`, so Claude Code's file tools cannot change `.storage/`, `.cloud/`, `deps/`, `tts/` and the recorder database (`home-assistant_v2.db` with its `-wal` and `-shm` files) under `/homeassistant`. Reading stays possible
- The rules apply in every permission mode, also with bypass permissions, and your own Claude Code settings cannot lift them. They also cover file commands Claude Code recognizes in shell commands (`cat`, `sed`, `tee`, `> file`), but not every program that opens files itself, for example a Python script or `sqlite3`; the generated `CLAUDE.md` tells Claude not to work around the rules that way
- To repair such a file on purpose, turn the option off and restart the add-on

## 0.8.2

<sub>2026-10-31</sub>

- `mobile_tabs`: the scroll buttons show ↑/↓ instead of ▲/▼. Since a Firefox update, phones showed ▲/▼ as empty boxes (the buttons still worked)

## 0.8.1

<sub>2026-10-31</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/41190305042))
- Update system packages: `curl-8.23.0-r0`, `libcurl-8.23.0-r0`

## 0.8.0

<sub>2026-10-31</sub>

New base image (dktzde/hass-claude-code#33) and a new major version of a dependency of the MCP server (dktzde/hass-claude-code#34).

### Changes

- Base image `ghcr.io/hassio-addons/base` 21.0.10 (was 21.0.9): only curl 8.23.0 (was 8.22.0). Alpine stays at 3.24, so Python 3.14 and Node.js 24 stay the same. bashio, s6-overlay and tempio are unchanged
- MCP server: `glob` 14 (was 13), because version 13 gets no more updates. The docs search finds the same files as before

## 0.7.7

<sub>2026-10-31</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/41189317566))
- Update Claude Code to 2.1.316
- Update system packages: `nodejs-24.22.1-r1`, `pyc-3.14.10-r1`, `python3-3.14.10-r1`, `python3-pyc-3.14.10-r1`, `python3-pycache-pyc0-3.14.10-r1`
- Update npm dependencies of the MCP server: `encodeurl@2.0.1`, `express-rate-limit@8.7.2`, `hono@4.13.14`, `ip-address@10.7.5`, `jose@6.2.14`, `qs@6.17.1`
- Update the bundled Home Assistant docs (14 files changed)

## 0.7.6

<sub>2026-10-27</sub>

### Changes

- Option `mobile_tabs`: the bar is narrower, so it fits on a phone: the buttons ⇧⇥, + and Esc have one space of padding instead of two or three. The tabs and ▲/▼ keep their size

### Removed

- Option `mobile_tabs`: the button ⤓ (jump to the bottom). Enter still sets the page counter back to 0

## 0.7.5

<sub>2026-10-27</sub>

### New features

- Option `mobile_tabs`: the button Esc on the far right of the bar sends <kbd>Esc</kbd>, for example to stop Claude Code or close a menu, because a phone keyboard has no Esc key. In the tmux history it leaves the history

## 0.7.4

<sub>2026-10-25</sub>

### New features

- Option `mobile_tabs`: next to the arrows, the bar shows how many pages you scrolled up in Claude Code (for example `-3`). tmux cannot see where Claude Code really is, so it counts the taps; Enter sets the counter back to 0
- Option `mobile_tabs`: the button ⤓ jumps to the bottom (sends Ctrl+End) and sets the counter back to 0

### Removed

- Option `yolo_mode`. Its fixed list of allowed tools missed the newer Claude Code tools, so Claude Code asked anyway. Pick the permission mode in Claude Code instead: <kbd>Shift</kbd>+<kbd>Tab</kbd> (or ⇧⇥ in the `mobile_tabs` bar), `/permissions`, or `"permissions": {"defaultMode": "..."}` in `/data/.claude/settings.json`. The stored value is removed on the next start

## 0.7.3

<sub>2026-10-25</sub>

### New features

- Option `mobile_tabs`: the status bar gets the buttons ▲ and ▼ to scroll a page up or down, because a swipe on a phone does not scroll Claude Code. In Claude Code they send PageUp/PageDown, otherwise they page through the tmux history
- Option `mobile_tabs`: the button ⇧⇥ sends Shift+Tab, which switches the Claude Code mode (default, accept edits, plan, auto)

## 0.7.2

<sub>2026-10-25</sub>

### Fixes

- The list of services to start (`init-packages`, `init-claude`, `ttyd`, `login-link`) moved from `/etc/s6-overlay/s6-rc.d/user/contents.d/` to `/etc/s6-overlay/user-bundles.d/user/contents.d/`, the place s6-overlay 3.2 expects. This removes the start-up warning "defining user bundles in /etc/s6-overlay/s6-rc.d is deprecated". The services themselves are unchanged

## 0.7.1

<sub>2026-10-25</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/40169995295))
- Update system packages: `musl-1.2.6-r3`, `musl-utils-1.2.6-r3`
- Update npm dependencies of the MCP server: `@modelcontextprotocol/sdk@1.32.2`

## 0.7.0

<sub>2026-10-25</sub>

New base image (dktzde/hass-claude-code#18).

### Changes

- Base image `ghcr.io/hassio-addons/base` 21.0.9 (was 21.0.8): Alpine 3.24.3 (was 3.24.2) with musl 1.2.6-r3. Alpine stays at 3.24, so Python 3.14 and Node.js 24 stay the same. bashio, s6-overlay and tempio are unchanged

## 0.6.0

<sub>2026-10-24</sub>

Several Claude Code sessions from a phone: switching tmux windows needs <kbd>Ctrl</kbd>+<kbd>b</kbd>, which a phone keyboard does not have.

### Changes

- New option `mobile_tabs`, **off by default**. Turn it on and restart the add-on to get a bar at the bottom of the terminal with one tab per Claude Code window and a `+` button. Tap `+` to start another Claude Code, tap a number to switch. Leave a window with `/exit`
- With the option on, tmux handles the mouse (swiping scrolls through the history). With the option off, nothing changes

## 0.5.1

<sub>2026-10-24</sub>

### Changes

- The login link notification of 0.5.0 is now controlled by the new option `mobile_login`, **off by default**. Turn it on and restart the add-on to get the link as a notification in Home Assistant when you log in from a phone. With the option off, the service does nothing

## 0.5.0

<sub>2026-10-24</sub>

Logging in from a phone: the login URL that Claude Code shows could not be selected or copied in the web terminal.

### Changes

- While Claude Code waits for the login, the add-on sends the login link as a **notification in Home Assistant**. Tap it to log in, then paste the code into the terminal. The notification disappears after the login
- New option `disable_mouse`: Claude Code stops capturing the mouse, so text can be selected and copied with a finger. Mouse wheel scrolling and clicks inside Claude Code stop working, which is why it is off by default

## 0.4.7

<sub>2026-10-24</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/40083383488))
- Update Claude Code to 2.1.310
- Update system packages: `ada-libs-4.0.0-r0`, `alpine-release-3.24.3-r0`, `brotli-libs-1.2.1-r0`, `c-ares-1.34.9-r0`, `ca-certificates-20261020-r0`, `ca-certificates-bundle-20261020-r0`, `libexpat-2.9.0-r0`, `nodejs-24.22.1-r0`
- Update npm dependencies of the MCP server: `body-parser@2.4.0`, `fast-uri@3.1.9`, `jose@6.2.13`, `on-finished@2.4.2`
- Update the bundled Home Assistant docs (38 files changed)

## 0.4.6

<sub>2026-10-17</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/39022106631))
- Update Claude Code to 2.1.302
- Update system packages: `github-cli-2.97.0-r2`
- Update npm dependencies of the MCP server: `qs@6.16.1`
- Update the bundled Home Assistant docs (25 files changed)

## 0.4.5

<sub>2026-10-14</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/38599369663))
- Update Claude Code to 2.1.299
- Update npm dependencies of the MCP server: `@hono/node-server@2.1.5`, `zod@4.6.7`
- Update the bundled Home Assistant docs (18 files changed)

## 0.4.4

<sub>2026-10-13</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/38360372612))
- Update npm dependencies of the MCP server: `ip-address@10.7.4`, `zod@4.6.6`
- Update the bundled Home Assistant docs (10 files changed)

## 0.4.3

<sub>2026-10-11</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/38122618035))
- Update npm dependencies of the MCP server: `@types/node@24.19.2`, `content-disposition@2.0.1`, `express@5.3.0`
- Update the bundled Home Assistant docs (8 files changed)

## 0.4.2

<sub>2026-10-10</sub>

### Bug fixes

- The MCP tools `list_areas`, `search_devices` and `get_config_entries` always returned an empty list. They sent their websocket commands as a REST `POST` to `/core/api`, which Home Assistant answers with 405, and the error was hidden behind the empty list. They now use the websocket API through the Supervisor (`ws://supervisor/core/websocket`) and return the areas, devices and config entries. If Home Assistant cannot be reached, the tool reports the error instead of an empty list

## 0.4.1

<sub>2026-10-09</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/37985313879))
- Update Claude Code to 2.1.296
- Update system packages: `alpine-baselayout-3.7.2-r1`, `alpine-baselayout-data-3.7.2-r1`, `alpine-release-3.24.2-r0`, `bash-5.3.9-r1`, `brotli-libs-1.2.0-r1`, `busybox-1.37.0-r31`, `busybox-binsh-1.37.0-r31`, `curl-8.22.0-r0`, `git-2.54.0-r0`, `git-init-template-2.54.0-r0` and 32 more

## 0.4.0

<sub>2026-10-09</sub>

New minor version because of the new Alpine version and the new major versions of the MCP server's dependencies.

### Changes

- New base image `ghcr.io/hassio-addons/base` 21.0.8 with **Alpine 3.24** (was 20.0.1 with Alpine 3.23). The community repository of Alpine 3.23, which has ttyd, ripgrep and the GitHub CLI, got no more updates since June 2026; with Alpine 3.24 these tools get updates again
- **Python 3.14** (was 3.12). PyYAML is still included. If you run your own Python scripts in the add-on, they now run on Python 3.14
- Node.js stays at version 24
- Newer versions of the tools that come from Alpine, for example the GitHub CLI, tmux, git and the MQTT clients
- The built-in MCP server uses new major versions of its libraries (better-sqlite3 13, zod 4, glob 13, TypeScript 7). The tools work as before
- The build no longer installs a compiler, because better-sqlite3 now comes with prebuilt binaries. The first build after an update downloads less, which helps most on a Raspberry Pi
- The add-on log shows no deprecation warning from the new base image (`bashio::addon.ingress_port` is now `bashio::app.ingress_port`)

## 0.3.4

<sub>2026-10-09</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/37977993166))
- Update the bundled Home Assistant docs (12 files changed)

## 0.3.3

<sub>2026-10-09</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/37906784853))
- Update Claude Code to 2.1.295
- Update npm dependencies of the MCP server: `@hono/node-server@2.1.4`, `node-abi@3.98.0`
- Update the bundled Home Assistant docs (9 files changed)

## 0.3.2

<sub>2026-10-08</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/37776922455))
- Update Claude Code to 2.1.293
- Update the bundled Home Assistant docs (35 files changed)

## 0.3.1

<sub>2026-10-08</sub>

### Bug fixes

- Yolo mode: remove `"permissions.defaultMode": "acceptEdits"` from the managed settings. It was written as one key with a dot, so Claude Code never read it, and yolo mode always worked through the allow list alone. Written correctly, it would make every session start in "accept edits" and override the mode users choose in their own settings, so it is removed instead of fixed
- The generated `/etc/claude-code/CLAUDE.md` named `GET /core/api/error_log` for the error log, which returns 404 on Home Assistant OS (Core writes no `home-assistant.log` there). It now points to the Supervisor endpoint `/core/logs`, with `?lines=500` and `/core/logs/latest`

## 0.3.0

<sub>2026-10-07</sub>

### Breaking change

- Remove the semantic doc search and its option **Semantic doc search** (`enable_embeddings`). It never worked: the model was downloaded, but the docs were never indexed with it, so the search always fell back to keyword search. The downloaded model (about 87 MB in `/data/models`) is deleted on the first start of this version

### Improvements

- The add-on image is about 350 MB smaller: the embedding libraries (Transformers.js, ONNX Runtime, sharp, sqlite-vec) are gone
- The keyword search now handles queries with dots and dashes, such as `light.turn_on`, `ConfigEntry.runtime_data` or `config-flow`. They used to fail with an FTS5 syntax error; now they are split into words (all words first, then any word)
- The keyword search corrects typos when nothing matches: words that do not occur in the docs are replaced by the closest word that does (`light.tun_on` → `light turn_on`, `automaton` → `automation`), and the result says which query was used
- Stored values of removed options (`api_key` from 0.1.x, `enable_embeddings` from 0.2.x) are removed from the add-on configuration on start. Before, Home Assistant kept them, for example in the YAML editor of the configuration tab, until the configuration was saved again

## 0.2.1

<sub>2026-10-07</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/37633199475))
- Update system packages: `cjson-1.7.19-r1`, `github-cli-2.83.0-r6`, `mosquitto-clients-2.0.22-r0`, `mosquitto-libs-2.0.22-r0`, `py3-yaml-6.0.3-r0`, `py3-yaml-pyc-6.0.3-r0`, `yaml-0.2.5-r2`

## 0.2.0

<sub>2026-10-07</sub>

New minor version because of the many changes since 0.1.15: Python 3 and more tools, weekly updates of packages, npm dependencies and docs, a generated `CLAUDE.md` and login only through Claude Code.

### Breaking change

- Remove the API key option. Claude Code asks you to log in on first start, with a Claude subscription or an Anthropic Console account. If you used an API key, log in once after this update; the login is kept across restarts

### Improvements

- Include PyYAML (`py3-yaml`), so Claude Code can read and check YAML files with Python
- Include the MQTT clients `mosquitto_pub` and `mosquitto_sub` (`mosquitto-clients`), to inspect and test MQTT devices
- Include the GitHub CLI (`gh`). Its login and the global git config are now kept in `/data` across restarts
- All three are Alpine packages, so the weekly GitHub Action keeps them up to date like Python 3 itself
- Claude Code now knows its environment: on every start the add-on writes `/etc/claude-code/CLAUDE.md` with the paths, MCP tools, APIs, command line tools and rules for editing the configuration. Claude Code loads it automatically, also on existing installs
- `/homeassistant/CLAUDE.md` is now for your own notes. The add-on creates it only when it is missing and never changes an existing one
- With the Mosquitto broker add-on installed, the add-on gets the broker credentials from Home Assistant and passes them to Claude Code as `MQTT_HOST`, `MQTT_PORT`, `MQTT_USERNAME` and `MQTT_PASSWORD`
- The configuration tab has names and descriptions in English and German

### Bug fixes

- Fix the dead "more information" link on the add-on page in Home Assistant: `config.yaml` had no `url`, it now points to the GitHub repository

## 0.1.18

<sub>2026-10-07</sub>

### Improvements

- Pin the npm dependencies of the MCP server with a lockfile, so every device builds exactly the versions that were tested instead of whatever npm offers at build time
- The weekly GitHub Action now also updates these dependencies within their major versions and checks the MCP server after each test build (tool list and a docs search)
- New major versions of npm dependencies and new versions of the base image are reported as issues in this repository; switching to them stays a manual step

## 0.1.17

<sub>2026-10-07</sub>

- **Automated update** by the GitHub Action "Update add-on" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/37606435542))
- Update Claude Code to 2.1.292
- Update system packages: `ada-libs-3.3.0-r0`, `alpine-baselayout-3.7.2-r0`, `alpine-baselayout-data-3.7.2-r0`, `alpine-keys-2.6-r0`, `alpine-release-3.23.6-r0`, `apk-tools-3.0.8-r0`, `bash-5.3.3-r1`, `brotli-libs-1.2.0-r0`, `busybox-1.37.0-r30`, `busybox-binsh-1.37.0-r30` and 55 more
- Update the bundled Home Assistant docs (320 files changed)

## 0.1.16

<sub>2026-10-07</sub>

### Improvements

- Include Python 3 in the add-on image, so Claude Code can run `python3` without the `additional_packages` option
- Keep system packages up to date: the weekly GitHub Action now also releases Alpine package updates (including Python 3), and the build runs `apk upgrade` so packages from the base image are updated too
- Keep the bundled Home Assistant docs up to date: the weekly GitHub Action regenerates them from the upstream repositories, and a docs change now reaches the add-on instead of staying in the Docker layer cache

## 0.1.15

<sub>2026-10-04</sub>

- **Automated update** by the GitHub Action "Update Claude Code" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/37191988233))
- Update Claude Code to 2.1.289

## 0.1.14

<sub>2026-10-03</sub>

- **Automated update** by the GitHub Action "Update Claude Code" ([workflow run](https://github.com/dktzde/hass-claude-code/actions/runs/37110577797))
- Update Claude Code to 2.1.288

## 0.1.13

<sub>2026-09-27</sub>

- Update Claude Code to 2.1.283

## 0.1.12

<sub>2026-09-23</sub>

### Improvements

- Pin Claude Code to 2.1.280 via `CLAUDE_CODE_VERSION` build arg
  - Previously the installer always fetched "latest", but the Docker layer was cached, so rebuilds kept the old version
  - Bumping the pinned version now forces a fresh install on update
- Point docs clone and repository metadata at the `dktzde` fork

### Bug fixes (from YangXu1990uiuc/hass-claude-code)

- Fix Docker build failure with pnpm 11 (`ERR_PNPM_IGNORED_BUILDS`, #4): move the
  dependency build-script allowlist from the no-longer-read `pnpm` field in
  package.json to `allowBuilds` in `pnpm-workspace.yaml`
- Pin pnpm to major version 11 so future pnpm releases can't silently break the build
- Stop hiding pnpm install errors behind `2>/dev/null`; pick frozen vs regular
  install based on whether a lockfile is present
- Persist Claude Code login, sessions and memory across add-on restarts: replace the
  installer's `/root/.claude` directory with the `/data` symlink (`ln -sfn`) instead of
  creating a nested link inside it

---

**Versions 0.1.0 to 0.1.11 (February 2026) are the original add-on by [dkmaker/hass-claude-code](https://github.com/dkmaker/hass-claude-code).** This fork continues from 0.1.12.

## 0.1.11

### Improvements

- Trim MCP tool responses to return only essential fields instead of full objects
  - `search_entities`: returns entity_id, state, name, area (use `get_entity_state` for full attributes)
  - `search_automations`: returns entity_id, state, name, last_triggered
  - `search_devices`: returns id, name, area_id, manufacturer, model
  - `list_areas`: returns area_id, name, floor_id
  - `get_config_entries`: returns entry_id, domain, title, state
  - `call_service`: returns success message instead of full response objects
  - `get_ha_config`: returns only useful config fields instead of entire object
- Add all MCP tools to yolo mode allow list

## 0.1.10

### Bug fixes

- Revert non-root user approach (would break HA file permissions)
- Yolo mode now uses managed-settings.json to allow all tools instead of `--dangerously-skip-permissions` (which is blocked as root)
- No chown/chmod on HA-mounted directories — permissions are untouched

## 0.1.9

### Bug fixes

- Fix yolo mode: run Claude Code as non-root `claude` user (required for `--dangerously-skip-permissions`)
- Grant claude user write access to HA config, share, and addon config directories
- Persistent data (`.claude/`, `.claude.json`, history) now owned by claude user

## 0.1.8

### Improvements

- Make API key optional — leave blank and use `/login` in Claude Code to authenticate via subscription (Pro/Max)

## 0.1.7

### Bug fixes

- Fix better-sqlite3 native module crash: use Alpine 3.23 with Node 24 in builder to match runtime environment
- Fix yolo mode not working: write config to env vars in `/etc/profile.d/` instead of relying on bashio in tmux context
- Simplify entrypoint to use env vars (`CLAUDE_MODEL`, `CLAUDE_YOLO`) instead of bashio calls

## 0.1.6

### Bug fixes

- Compile MCP server TypeScript to JavaScript at build time instead of running via tsx at runtime
- Fix corrupt `.claude.json` on first start (initialize with `{}` instead of empty file)
- Remove npm from final image (no longer needed with binary installer)
- Prune dev dependencies from final image for smaller size

## 0.1.5

### Bug fixes

- Persist `~/.claude.json` across restarts (symlinked to `/data/.claude.json`)

## 0.1.4

### Bug fixes

- Fix MCP server not loading: use `/etc/claude-code/managed-mcp.json` (system-wide) instead of `.mcp.json` in home dir which Claude Code doesn't find when working dir differs
- Switch to official Claude Code binary installer (`curl -fsSL https://claude.ai/install.sh | bash`) instead of npm

## 0.1.3

### Improvements

- Model config is now a dropdown: default, sonnet, opus, haiku
- Uses Claude Code short aliases that auto-resolve to latest model versions

## 0.1.2

### Bug fixes

- Fix 502 Bad Gateway on Ingress: bind ttyd to 0.0.0.0 instead of `hassio` interface (which only exists with `host_network: true`)

## 0.1.1

### Bug fixes

- Fix Docker build failures with native module loading
- Make sqlite-vec loading conditional on ENABLE_EMBEDDINGS to avoid .so errors at build time
- Use lazy dynamic import for @huggingface/transformers to prevent onnxruntime-node load at import time
- Allow pnpm to build better-sqlite3 native bindings via onlyBuiltDependencies config

## 0.1.0

### Initial release

- Web terminal via Home Assistant Ingress (ttyd + tmux)
- Built-in MCP server with 11 tools:
  - `search_entities`, `get_entity_state`, `call_service`
  - `search_automations`, `get_ha_config`
  - `list_areas`, `search_devices`, `get_config_entries`
  - `search_docs`, `read_doc`, `get_doc_stats`
- Pre-indexed HA developer and user documentation (FTS5 keyword search)
- Optional semantic search with embeddings (~87MB model, opt-in)
- Session persistence across browser tab closes
- Configurable model, yolo mode, and additional Alpine packages
- Full access to HA config, shared storage, SSL, and media directories
