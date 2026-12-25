# Maintenance

Checklists and pitfalls for the updates the weekly Action only reports as issues: a new base image (often a new Alpine version) and new major versions of the MCP server's npm dependencies. The routine updates (Claude Code, Alpine packages, npm within the majors, docs) run on their own, see "Updates" in the [README](README.md).

The last two sections keep the decisions and conventions of this repository and its known issues (moved here from the former `STATUS.md`).

Each update section ends with what went wrong or nearly went wrong last time, so the next update does not trip over it again. Add to it after every such update.

## How a manual update is released

For the base image and the npm majors, the Action "Prepare update PR" now does this and opens the pull request (see "Prepared update PRs" below); the steps stay the reference for doing it by hand and for fixing a prepared PR.

1. Work on a branch. Change the files below, set a new minor version in `addon/config.yaml` (for example 0.4.0) and write the `addon/CHANGELOG.md` entry by hand.
2. One commit per topic, for example the base image first and the npm majors second, and a test run after each: run the Action "Update add-on" on the branch (Actions → Update add-on → Run workflow → choose the branch). A failing run then points to one commit, and a commit that breaks on a device can be reverted alone. Merge the PR with a merge commit, not squashed, so the commits stay separate on `main`.
3. A run on any branch but `main` is a test run: it builds and checks the image, but never pushes and never changes issues. The step summary lists what it would have released and which issues it would have opened or closed.
4. Merge, then run the Action on `main` once. Home Assistant offers the new minor version (0.4.0) as soon as the merge is on `main`; the run adds a patch version on top (0.4.1) a few minutes later, so update after that run. Never edit `addon/packages.txt`, `PACKAGES_STAMP` or `DOCS_STAMP` by hand: this run refreshes them, for example with the package list of the new Alpine version.
5. The report job runs after that release and checks out the new `main`, so the base image and npm issues close in the same run. Write "Refs #5" in the PR, not "Fixes #5": with "Fixes", GitHub closes the issue at the merge already, before the report job has checked anything, and if something is still left, the next run opens a new issue instead of updating the old one (0.4.0 did this; nothing was left, so it did no harm).
6. Update in Home Assistant with "backup before update", then check on the device: the add-on starts, Claude can switch a light on and off (`call_service`), `search_docs` finds something.

Plan the commit split before the first push. In Claude Code cloud sessions, rewriting a pushed branch (reset, force push) is blocked; for 0.4.0 the combined first commit was undone with `git revert` and the topics were committed again one by one.

## Prepared update PRs

For the base image and the npm majors, the Action "Prepare update PR" does steps 1 to 4 above on its own and opens a pull request; the maintainer only reviews it and merges it by hand. Files: `.github/workflows/prepare-update.yml` (triggers, one call per issue), `.github/workflows/prepare-update-run.yml` (the jobs), `.github/scripts/prepare-update.py` (plan, change, report, CodeRabbit), `.github/scripts/addon-test.py` and `.github/scripts/mock-supervisor.py` (end-to-end test).

When it runs:

- After every successful run of "Update add-on" on `main`, for each open issue "New major versions of npm packages" and "Base image: new version" or "Base image: end of support". The last job of "Update add-on" (`prepare-update`) starts it with a dispatch, also when "Update add-on" itself was started by `release.yml` after a merged prepared PR. A `workflow_run` trigger did not work for that case: GitHub starts no `workflow_run` for a run that was dispatched with `GITHUB_TOKEN` (2026-12-13, after the merge of #99). The issues themselves cannot start it either: GitHub starts no workflow for an issue that a workflow opened.
- By hand: Actions → Prepare update PR → Run workflow, optionally with one issue number, and with "force" to prepare an update again whose PR was closed without merging. With "coderabbit_pr" (and no issue) it only asks CodeRabbit again for an open prepared PR, for example after its review job failed.
- As a test run for every pull request that changes these files, and for a manual run on another branch: it plans, changes, builds, tests and writes the PR text into the step summary, but pushes nothing and changes no PR, issue or status. If a build or test of the update fails, the test run fails (job `test-run-result`).

What one run does for an issue:

1. **Plan:** reads the issue, then checks it against the sources: the npm registry (the latest version, `engines.node`, whether other dependencies accept it as a peer) or the releases of `hassio-addons/app-base` (the Alpine version of the new image). A base image issue that is only about support dates gives nothing to prepare. `@types/node` follows the Node.js major of the image, as in "npm major updates".
2. **Change:** a branch `auto/npm-<package>-<major>` or `auto/base-image-<version>`, one commit per update (npm: `package.json` and the lockfile regenerated from scratch, like the weekly run; base image: both `FROM` lines of the Dockerfile), and a release commit with the next minor version and a changelog entry. Commits are by `github-actions[bot]`.
3. **Test, on native amd64 and aarch64 runners:** builds main and the update in the same run (same docs), runs `check-image.sh` (whose `addon-test.py` also records the facts of the update) and `apparmor-test.sh` on the update, and `addon-test.py --facts --no-fail` on main. Missing results of the update count as a failed test; missing facts of either image show as "not compared", never as equal.
4. **Compare and rate:** MCP tool list, tool answers against the mock, docs index and search results, compiled `dist/`, start log, stop time, API requests, the bashio functions the add-on uses, program versions, image size, system and npm packages, new build or pnpm warnings, plus the upstream changelog and where the MCP server uses the package. The risk is 🔴 high when something fails or a runtime changes (Alpine, Python, Node.js, a missing bashio function, unmet `engines` or peer dependencies), 🟡 medium when everything passes but something behaves differently than on main, 🟢 low otherwise.
5. **Pull request:** with the label `prepared-update`, "Refs #<issue>", the risk and all results in its text, and a commit status "Prepare update PR". If a test failed, it is a draft and CodeRabbit is not asked.
6. **CodeRabbit:** the job `coderabbit` waits until 70 minutes after the last pull request of the owner (any repository) or the last review request of this workflow, comments `@coderabbitai review`, waits up to an hour (asking again after a review limit, at most three times) and writes the outcome into the "CodeRabbit" part of the PR text. It counts the findings marked in the review body, not only its review comments: findings outside the diff and "additional comments" (for example PR #105) have no review comment of their own.

Rules it follows:

- An open PR for the same update is left alone. If it has conflicts with main (for example because the weekly run raised the version), the next run closes it (label `superseded`) and prepares it again on the current main. A newer target (say glob 16 while the PR for glob 15 is open) replaces the older PR the same way; a hidden marker in the PR text (`<!-- prepared-update {...} -->`) names the base image or the npm packages, and an npm PR is only replaced by one that covers all its packages.
- Runs for the same issue wait for each other (concurrency group per issue), so one cannot replace the branch of a PR the other just opened.
- A PR closed without merging is not prepared again for the same version, unless the run is started by hand with "force".
- After the merge, `release.yml` publishes the release and then starts "Update add-on" on main once (job `update-after-prepared-pr`): it refreshes the package list and closes the issue when nothing is left. Then update in Home Assistant and check on the device (step 6 above).
- Without the token below, the PR is opened by `github-actions[bot]`, and "Test build" does not run for it: GitHub starts no workflow for a pull request that a workflow opened. The PR's own run builds and tests the same and more; the commit status links to it. After a push to the branch (for example a fix), "Test build" runs as usual.
- The changelog date is the day the PR was prepared. A PR that waits over a weekly run gets conflicts and is prepared again with the new date.
- The repository setting "Allow GitHub Actions to create and approve pull requests" (Settings → Actions → General) must stay on, or `gh pr create` fails. Nothing requires reviews on `main`, so this lets the workflow open pull requests and nothing more.
- If a real run cannot prepare a PR (for example the npm registry is down), it comments on the issue with a link to the log.

### Token for prepared PRs

Needed for CodeRabbit: with the repository secret `PREPARED_PR_TOKEN`, a fine-grained personal access token of the maintainer, the workflow pushes the branch, opens the PR and asks CodeRabbit as the maintainer. CodeRabbit then reviews it like any other PR, and "Test build" runs on it. Without the token, CodeRabbit skips the PR: it does not answer `@coderabbitai review` of `github-actions[bot]`, and asked by the maintainer it answers "Review skipped: This PR was authored by a bot without an assigned CodeRabbit review seat" (checked on 2026-12-13 with #94). It does not review merged pull requests either. Commits stay by `github-actions[bot]`. Without the secret, or when it does not work, everything runs with `GITHUB_TOKEN` as before.

Create it:

1. GitHub → your profile picture → Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token.
2. Name `hass-claude-code prepared PRs`, resource owner your account, expiration one year (the longest the form offers).
3. Repository access: Only select repositories → this repository.
4. Repository permissions: Contents read and write (push the branch), Pull requests read and write (open, edit, comment, close), Issues read and write (labels), Commit statuses read and write (the status "Prepare update PR"). Metadata read-only is added on its own. Nothing else, no Workflows permission: the prepared branches never change `.github/workflows/`.
5. Generate it and copy it once; then this repository → Settings → Secrets and variables → Actions → New repository secret, name `PREPARED_PR_TOKEN`, value the token.
6. Actions → Prepare update PR → Run workflow (without inputs): the job `select` shows the notice "PREPARED_PR_TOKEN: works, expires on …" (also in its summary).

Expiry: every run of the workflow (at least weekly, after "Update add-on") reads the expiry date GitHub sends with each request of the token (`.github/scripts/pr-token-check.sh`). From 30 days before it, the issue "Token PREPARED_PR_TOKEN expires soon or does not work" is open; a token that no longer works keeps it open too, and the workflow falls back to `GITHUB_TOKEN`. The issue closes on its own once a new token is saved. GitHub also sends an email a few days before a personal access token expires. To renew, use "Regenerate token" on the token page (same settings) and replace the secret.

### End-to-end test (`addon-test.py`)

`mock-supervisor.py` stands in for everything the add-on reaches at `http://supervisor`: the Core REST API (states, services, the areas template, config), the Core websocket API (area and device registries, config entries) and the Supervisor API (add-on info and options with `mobile_tabs` and the tab options on, the MQTT service). Its data is fixed and made up, it stores nothing (so parallel calls always get the same answers), it checks the token, and it logs every request. `addon-test.py` runs it in a container of the image under test, on a Docker network where it has the name `supervisor`, and then:

- calls every MCP tool with fixed arguments and checks the answers (area filter by id, alias and part of the name, service data reaching Home Assistant, unknown entity and service, websocket tools, a wrong token for REST and websocket, docs tools);
- starts the image with its own `/init` and the options from the mock: s6 must start everything (`s6-has-started`), ttyd must serve its page with the three browser scripts, `init-claude` must write its files (with the MQTT variables), a WebSocket client must make ttyd start tmux and Claude Code, tmux must have loaded the `mobile_tabs` configuration, and `docker stop` must end the container within 20 s with exit code 0 and no `ERROR`/`FATAL` in the log.

A new MCP tool needs a call and a check in `test_mcp()` (and the tool name in the expected list), plus data in the mock if it calls Home Assistant. A new option that changes the start can be turned on in `ADDON_OPTIONS` of the mock.

## Base image and Alpine version

Files:

- `addon/Dockerfile`: `FROM ghcr.io/hassio-addons/base:<version>` of the final stage, a multi-arch image, so one line serves both architectures. There is no `addon/build.yaml` any more (removed 2026-11-23): the Supervisor builds without it since 2026.04.0 (home-assistant/supervisor#6694, see "Previously, … build.yaml" in the developer docs under apps/configuration) and warned on every update that it is deprecated. The base image is a fixed `FROM`, not `ARG BUILD_FROM`: a Supervisor before 2026.04.0 passes its own `BUILD_FROM` (`ghcr.io/home-assistant/base:latest`) when there is no `build.yaml`, which would override the default of the `ARG`.
- `addon/Dockerfile`, builder stage: `FROM alpine:<X.Y> AS mcp-builder`, the same Alpine version as the base image.

Checks:

- **Same Alpine in builder and base image.** The builder runs `pnpm install` and copies `node_modules` into the add-on. pnpm picks platform packages (and better-sqlite3 its prebuilt binary) for the builder's libc (musl) and Node.js, so both stages must match. better-sqlite3 13 uses N-API binaries that work across Node.js majors, but musl versus glibc still matters.
- **Do all packages exist under the same names?** `apk add` in the Dockerfile fails otherwise, and so does the test run. Without Docker, read the APKBUILD files on the `<X.Y>-stable` branch of the aports mirror: `https://raw.githubusercontent.com/alpinelinux/aports/3.24-stable/<main|community>/<package>/APKBUILD` (`pkgver`, `subpackages`). `mosquitto-clients` is a subpackage of `mosquitto`, `libgcc` and `libstdc++` are subpackages of `gcc`.
- **Python and Node.js versions.** Read `pkgver` of `main/python3` and `main/nodejs` there. A new Python version gets a changelog line (users may run their own scripts). A new Node.js major means `@types/node` must follow, see below.
- **Base image release notes.** Look at the changes of `hassio-addons/app-base` between the two tags (bashio, s6-overlay, tempio versions in `base/Dockerfile`). Then search `addon/rootfs` for every `bashio::` function that changed.
- **Support dates in the issue.** The base image issue also opens without a new base image, 2 days before the community repository of the installed Alpine version stops getting updates (30 days until 2026-11-22: the issue stayed open for weeks with nothing to do). Until the next Alpine version is out, that date is estimated as release date + 6 months.
- **Base images compared.** The issue also has a table with the community image `ghcr.io/hassio-addons/base` (in use) and the official `ghcr.io/home-assistant/base`: latest version or tag, its Alpine version, whether it has the newest Alpine (endoflife.date) and since when. Information only, nothing switches. Sources (`.github/scripts/base-compare-lib.sh`): community: Alpine from `ARG BUILD_FROM` in `base/Dockerfile` at the release tag, "since" = first of the last 30 releases on that Alpine; official: tags from the README table (`| base | Alpine | … |`, fallback `alpine_version` in `.github/workflows/builder.yml`), Alpine patch level via `docker run`, "since" = first release after the commit that added the tag to `builder.yml`. A failed lookup shows "unknown" and never fails the run. The issue also opens when only the official image has an Alpine newer than the installed one.

Pitfalls of the switch to Alpine 3.24 (base image 21.0.8, add-on 0.4.0):

- **bashio 0.18 renamed `bashio::addon.*` to `bashio::app.*`.** The old names still work but log a deprecation warning. `ttyd/run` used `bashio::addon.ingress_port`.
- **Python jumped from 3.12 to 3.14.** Alpine 3.23 kept 3.12; 3.24 skipped 3.13.
- **Node.js stayed at 24** (`nodejs` in main). Alpine 3.24 also has `nodejs-current` (26) in community; the add-on uses `nodejs`.
- **`addon/packages.txt` is stale right after the switch.** It still lists the old Alpine until the first run on `main` refreshes it. Until 0.4.0 the report job read it before that refresh, so the base image issue stayed open (with the old Alpine shown) until the following week. The report job now runs after the update job and checks out the branch head.
- **Test runs on branches changed issues.** Until 0.4.0 a test run on a branch would have closed the issues for changes that were not merged yet. `sync-issue.sh` now only writes to the step summary on any ref but `main`, and the failure issue is only for `main`.

## npm major updates

Files: `addon/mcp-server/package.json`, `pnpm-lock.yaml`, maybe `tsconfig.json` and `src/`.

Steps:

1. Raise the range in `package.json`.
2. Regenerate the lockfile **from scratch**, like the workflow does:

   ```bash
   cd addon/mcp-server
   rm -rf node_modules pnpm-lock.yaml
   npx -y pnpm@11 install --lockfile-only
   ```

   With `node_modules` present, pnpm reuses `node_modules/.pnpm/lock.yaml` and keeps old transitive versions. The weekly run regenerates without it, and the difference turns into an extra npm update after the merge. The lockfile is the same on every platform, so this can run outside Alpine.
3. Install, build, index and compare the MCP server before and after (see "Test without Docker").

Rules:

- **`@types/node` follows the Node.js major of the image**, not the latest `@types/node`: the `nodejs` package in `addon/packages.txt`. `npm-report.sh` knows this and does not report a newer `@types/node` major while the image runs an older Node.js.
- **Check peer dependencies before a major**, for example `@modelcontextprotocol/sdk` declares `zod: ^3.25 || ^4.0`.
- **pnpm 11** reads the build-script allowlist only from `pnpm-workspace.yaml` (`allowBuilds`). A dependency that wants a build script and is not listed makes the install fail with `ERR_PNPM_IGNORED_BUILDS`.

Pitfalls of the update in 0.4.0:

- **zod 3 → 4:** `z.record(valueSchema)` must become `z.record(z.string(), valueSchema)`; `tsc` reports it as `TS2554: Expected 2-3 arguments`. The JSON schema in `tools/list` changes slightly: the tool inputs lose `"additionalProperties": false` and records get `"propertyNames": {"type": "string"}`. Behavior is the same: unknown arguments are still stripped, not rejected. zod's error texts changed (`Invalid input: expected string, received undefined`), so tests match the SDK's `Input validation error`, never zod's wording.
- **TypeScript 5 → 7:**
  - Since TypeScript 6, `types` defaults to `[]`, so `@types/node` is no longer loaded on its own. It only came in through `@types/better-sqlite3`; `tsconfig.json` now lists `"types": ["node"]`.
  - TypeScript 7 is the native compiler. The `typescript` package pulls one binary per platform (`@typescript/typescript-linux-x64`, `-linux-arm64`, …, about 28 MB each) as optional dependencies. It works on Alpine (static binary) and is only needed at build time; `pnpm prune --prod` removes it.
  - For this code TypeScript 7 emits the same JavaScript as TypeScript 5 (checked by diffing `dist/`).
- **better-sqlite3 11 → 13:** needs Node.js 22 or newer. It has no install script any more and ships prebuilt N-API binaries for linux and linuxmusl (x64 and arm64), so the builder no longer installs `build-base` and `python3`. If a later version needs compiling again, add both back to the builder's `apk add`. The package is bigger (about 27 MB, with the SQLite sources and the binaries for all platforms).
- **glob 11 → 13:** no code change; `glob('**/*.md', { cwd, ignore })` works as before.
- **glob 13 → 14** (add-on 0.8.0): no code change either. glob 14 uses minimatch 11 and matches with `@isaacs/nonrecursive-glob-match` instead of regular expressions; `ignore` patterns starting with `/` changed meaning, ours (`**/CLAUDE.md`, `**/CHANGELOG.md`) do not start with `/`. Same file count, same `tools/list`, same search results and same `dist/` as with glob 13.

## ttyd and the browser scripts

The web terminal is the Alpine package `ttyd` (1.7.7, with xterm.js 5 inside). The add-on adds its own scripts to ttyd's page:

- `addon/Dockerfile`: right after the package install, starts ttyd once on a UNIX socket and saves its page as `/usr/share/ttyd-addon/ttyd-index.html`. If the page has no `window.term=`, the file is dropped and the add-on runs with ttyd's own page.
- `addon/rootfs/etc/s6-overlay/s6-rc.d/ttyd/run`: puts `reconnect.js` before `</head>` (it must run before ttyd's code, which is one inline script in `<body>`) and the other scripts from `/usr/share/ttyd-addon/` before `</body>`, then starts ttyd with `--index`. On any failure it logs a warning and uses ttyd's own page.
- `addon/rootfs/usr/share/ttyd-addon/reconnect.js`: replaces `window.WebSocket` with a subclass that watches ttyd's socket (protocol `tty`). When it stays closed for 2 s and the page is visible, it fetches ttyd's `<page path>/token`: 200 reloads the terminal page (at most 3 times a minute), 401/403 means the Ingress session expired and reloads the top page, Home Assistant (at most once a minute, counted in `sessionStorage`), anything else retries with a backoff of 2 s to 30 s. Background: Home Assistant renews the Ingress cookie only every 60 s while its own page runs (`hassio-ingress-view`, `/ingress/validate_session`, else `/ingress/session`), and ttyd 1.7.7 sets `doReconnect = false` on a WebSocket error, so its "Press ⏎ to Reconnect" keeps failing with the expired cookie (Supervisor log: `No valid ingress session`, twice per Enter: token and WebSocket).
- `addon/rootfs/usr/share/ttyd-addon/clipboard.js`: OSC 52 handler (copy into the browser clipboard). It uses only the public xterm.js API on `window.term`.
- `addon/rootfs/usr/share/ttyd-addon/touch-scroll.js` (only with the option `mobile_scroll`): turns a vertical swipe into one mouse wheel event per text row of finger travel, dispatched on `.xterm-screen`. It listens in the capture phase on the parent of the terminal element, so the touch handlers of xterm.js never see a swipe; taps and two-finger gestures pass through.
- The workflow fails if the saved page is missing or has no `window.term=`, `</head>`, `</body>`, `["tty"]` (WebSocket protocol) or `"/token"`, so a ttyd update that changes the page shows up in the test build.

When a new ttyd version reaches Alpine:

- **Clipboard:** ttyd's main branch already loads `@xterm/addon-clipboard` (not in 1.7.7). Once a release with it is in the image, remove `clipboard.js`, or two handlers copy the same text.
- **Touch scrolling:** xterm.js sends touch scrolls as wheel reports itself on its main branch (milestone 7.0, not released). Once ttyd ships it, remove `touch-scroll.js` and the option `mobile_scroll` (add it to `removed_options` in `init-claude`).
- **Reconnect:** check that ttyd still opens its WebSocket with the protocol `tty`, still computes the token address as `<page path>/token`, and whether a new release reconnects after an expired session by itself; then `reconnect.js` can go.
- Check that `window.term` still exists and the scripts still attach (browser console: `window.term.claudeCodeClipboard` and, with `mobile_scroll` on a touch screen, `window.term.claudeCodeTouchScroll` are `true`).

Test locally without Docker: download the static ttyd binary of the same version from its GitHub release (check its SHA-256), run `ttyd -i lo -W -p <port> --index <page> tmux …`, and drive it with Playwright (Chromium is preinstalled in cloud sessions). Bind to `lo`, never to all interfaces: the terminal is a writable shell. `tmux load-buffer -w -` is what Claude Code runs to copy inside tmux. For swipes, emulate a phone (`devices['Pixel 7']`) and send touch events through CDP (`Input.dispatchTouchEvent`); a small program that turns on mouse tracking (`\e[?1000h\e[?1006h`) and logs its input stands in for Claude Code (wheel up `\e[<64;`, down `\e[<65;`).

## Unit tests

`tests/` checks the parts that work without an image: the options and what the start scripts make of them, the generated files (`managed-settings.json`, `managed-mcp.json`, `CLAUDE.md`), the browser scripts, the MCP server, the docs update scripts, the examples, and that options, translations, documentation, version, changelog and stamps agree. The image itself is tested by "Test build".

```bash
node --test                                # Node.js 26, like the image
python3 -m unittest discover -s tests      # Python 3 with PyYAML
```

Nothing to install, no network, no Docker. The workflow "Tests" runs both on every pull request and on `main`. They also run inside the add-on: `tests/helpers/sandbox.mjs` moves every absolute path of a start script into a temporary folder, refuses a script with a path it cannot move, and replaces `curl`, `tmux`, `ttyd`, `claude` and `apk` with stubs.

- A start script that uses a new program which reaches other systems needs it in `STUBS` of `sandbox.mjs`; a new npm package of the MCP server needs a small stand-in in `tests/helpers/npm/`.
- Known bugs are marked `expectFailure` (Node.js) or `expectedFailure` (Python) with the reason. The run stays green with the bug and turns red once it is fixed, so the fix also removes the mark.
- Only made-up tokens, addresses and names in tests.

## Test without Docker

Claude Code cloud sessions cannot build the image: Docker starts, but image layers from `ghcr.io` (blob storage) are blocked, Docker Hub answers with a rate limit, and `dl-cdn.alpinelinux.org` is blocked too. Build the image with the test run of the Action, and test the MCP server locally with Node.js:

```bash
cd addon/mcp-server
npx -y pnpm@11 install --frozen-lockfile
npx tsc
DOCS_DB_PATH=$PWD/data/docs-search.db DOCS_PATH=$PWD/../../docs node --import tsx src/build-index.ts
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"t","version":"1"}}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
  | DOCS_DB_PATH=$PWD/data/docs-search.db node dist/index.js | jq -S 'select(.id == 2) | .result' > tools-after.json
```

Do the same on a copy of the old state and `diff` the two `tools/list` results; also diff `dist/*.js` when the compiler changes. `.github/scripts/mcp-smoke-test.sh` runs `docker run … node /opt/mcp-server/dist/index.js`; for a local run, put a small `docker` script first in `PATH` that runs `node dist/index.js` in the server directory instead.

The smoke test in the workflow checks the docs search (with a dot and a typo), that `tools/list` describes `call_service.data` as an object, and that `call_service` with valid input fails only at the HTTP request (the container has no network and no Home Assistant), while invalid input fails with a validation error.

## AppArmor profile

`addon/apparmor.txt` is the AppArmor profile of the add-on. The Supervisor loads it instead of Docker's default profile (`docker-default`) and renames it to the add-on's full slug (`<repository hash>_claude_code`); the file must have exactly one line starting with `profile `. A profile of its own adds one point to the add-on's security rating.

Claude Code is a general tool that runs as root, so the profile allows all files, all programs and the network (`file,`, `network,`). It keeps every restriction of `docker-default` (no `mount`, no writes to `/proc` and `/sys`, no `AF_ALG` and `AF_VSOCK` sockets, `ptrace` and signals only within the add-on) and allows only the capabilities it lists instead of all. The rules follow `docker-default` of Docker 29, the Docker version of Home Assistant OS 18 (`apparmor/template.go` in moby/profiles, vendored in moby/moby). When Home Assistant OS updates Docker, compare the profile with that file.

- **complain mode** (`flags=(…,complain)`): nothing is blocked; what the profile would block is logged in the host journal as `apparmor="ALLOWED"`. On the device: Supervisor API `GET /host/logs/identifiers/audit` (or `journalctl _TRANSPORT=audit` on the host), filtered for `apparmor="ALLOWED"` and the profile name.
- **enforce mode** (without `complain`): the same accesses are denied and logged as `apparmor="DENIED"`.
- `.github/scripts/apparmor-test.sh` loads the profile on the runner **in enforce mode**, also while it ships in complain mode, runs the image under it (s6-overlay start and stop, `claude`, Python, git, tmux, ps, ping, chown, `apk add`) and fails on any denial. It runs in "Test build" and in the weekly "Update add-on" for both architectures.
- The test warns while the profile is in complain mode, so the switch to enforce mode is not forgotten (0.19.0 ships complain mode on purpose for a test phase; the changelog says so).
- A new tool or a new Claude Code version may need a capability that is not listed: the test shows it as `apparmor="DENIED" operation="capable" capname="…"`. Add the capability only if the add-on really needs it.

## Decisions and conventions

- **Permission rule paths:** in Claude Code `Read(...)`/`Edit(...)` rules, `//path` is absolute, a single leading `/path` is relative to the settings source (for `~/.claude/settings.json` it means `~/.claude/path`). Always write `//homeassistant/...`. Only `Edit(...)` and `Read(...)` path rules match; `Write(path)` and `NotebookEdit(path)` never do. Deny rules also cover file commands Claude Code recognizes in Bash (`cat`, `sed`, `tee`, redirections), not every program that opens files itself.
- **Ideas from LuckyTriple7/HA-AddOns (compared 2026-11-04):** (1) deny rules for Home Assistant's internal files: done in 0.9.0. (2) copy into the browser clipboard: 0.10.0, dktzde/hass-claude-code#48, with a browser script instead of `set-clipboard on`/`allow-passthrough on` (tested: they do not help with ttyd 1.7.7). `escape-time` (10 ms is the default since tmux 3.5) and `assume-paste-time 0` were left out. (3) swipe to scroll on a phone: 0.11.0, dktzde/hass-claude-code#49, own script (option `mobile_scroll`, default off) on the same page mechanism as 0.10.0. Not solvable in tmux (tmux never sees touch events). xterm.js has the fix on its main branch (milestone 7.0, touch scroll sent as wheel reports when the app wants mouse events; 6.0.0 even has a touch regression), ttyd's main branch is on xterm.js 5.5 and has the clipboard addon, and ttyd has not released since 1.7.7 (March 2024). Upstream route later: once xterm.js 7 is out, a PR to ttyd for the update, then a ttyd release and the Alpine package; then drop our scripts. (4) `addon/DOCS.md` for the Documentation tab: dktzde/hass-claude-code#47. (5) a notification when a newer Claude Code exists: **rejected by the maintainer** (2026-11-04). Not wanted either: `full_access`/`docker_api`, a direct port without Ingress, self-update at runtime, unpinned `latest` downloads.
- **Ideas from the Tailscale add-on** ([hassio-addons/app-tailscale](https://github.com/hassio-addons/app-tailscale), its changes from November 2024 to November 2026 compared on 2026-11-23): taken over in 0.16.2 are `timeout: 90` in `config.yaml` (Tailscale uses 120, #783; lowered to 40 in 0.19.4 after the measurements), no error exit code after a stop by SIGTERM (#703), exit code 125 instead of `halt` while s6 is still starting, with the oneshot `s6-has-started` (#729), the service name from the finish script's third argument (#785), and, instead of waiting for the network (#507), retries of `apk update` in `init-packages`. Not needed: `timeout-finish` (#784; our finish script only logs and takes well under a second). Stop and start times were measured on the maintainer's device from 2026-11-20 to 2026-12-06 (median stop 4.9 s); see the `config.yaml` comment.
- **Layer cache:** the Supervisor builds with the Docker layer cache. Everything that must update is pinned in `addon/Dockerfile`:
  - `CLAUDE_CODE_VERSION`
  - `PACKAGES_STAMP`, a hash of `addon/packages.txt`
  - `DOCS_STAMP`, the git tree hash of `docs/`
  - plus the npm lockfile

  Never edit the stamps or `addon/packages.txt` by hand; the workflow maintains them.
- **Login** only through Claude Code (the `api_key` option was removed in 0.2.0). The login lives in `/data`.
- **CLAUDE.md in the add-on:** `init-claude` writes `/etc/claude-code/CLAUDE.md` on every start; Claude Code loads it as managed memory. `/homeassistant/CLAUDE.md` belongs to the user: it is created only when missing and **never overwritten**.
- **MQTT:** `services: mqtt:want`. With the Mosquitto broker add-on, `init-claude` exports `MQTT_HOST`, `MQTT_PORT`, `MQTT_USERNAME` and `MQTT_PASSWORD`.
- **Versioning:** the workflow bumps the patch level (0.2.1, 0.2.2, …). Bigger changes get a new minor version by hand.
- **Changelog:** automated entries start with "**Automated update** by the GitHub Action …", without "not made by hand". Every version of this fork (0.1.12 and later) has its date as `<sub>YYYY-MM-DD</sub>` under the heading (the workflow writes it in UTC); 0.1.0–0.1.11 are the original add-on by dkmaker, marked with a note above 0.1.11.
- **Language:** code, README, changelog, commits and the issues created by the workflow in English (issues since 2026-10-09). Replies to the maintainer in German, in plain language.
- **Workflow:**
  - One PR per topic.
  - Pull requests of "Prepare update PR" (label `prepared-update`) are reviewed and merged by hand like any other; see "Prepared update PRs".
  - Pull requests that change `addon/` or `.github/` are test-built for `amd64` and `aarch64` by the workflow "Test build" on their own.
  - Before merging a change to the update workflow, the base image or the npm majors, also run the Action by hand on the PR branch (Run workflow → choose the branch). That run never pushes and never changes issues; its step summary shows what it would release and which issues it would open or close.
  - After merging, run it on `main` once, so the release has the current package list.
- **Dependabot** (since 2026-11-10): only for the actions used in the workflows (`.github/dependabot.yml`, monthly, PRs with prefix `ci:`); such a PR needs no add-on version, nothing in the image changes. Dependabot alerts (security warnings for the npm lockfile) are on, automatic security fix PRs are off. Everything in the add-on stays with the weekly Action, because Dependabot knows neither the Claude Code pin, the Alpine packages nor the docs, and opens no release with version bump and changelog.
- **GitHub releases** (since 2026-11-23): one release `v<version>` per add-on version, with the changelog entry as notes (`.github/scripts/release.sh`). Merges and pushes to `main` publish it through `release.yml`; the weekly Action publishes it in its `release` job, because its push with `GITHUB_TOKEN` starts no other workflow. Versions before the first release have none. The Supervisor ignores releases and builds from `main`.
- **Report scripts** (`.github/scripts/`) exit with an error instead of printing nothing when a data source is down, so an outage never closes an issue.
- **Issue titles** are the key the workflow finds its issues by. When a title changes, add the old one to `retitle_issue` (or the failure job's lookup), so the open issue is renamed instead of a second one opened. The German titles there can go once no open issue carries them.

## Known issues and backlog

- **`aarch64` (Raspberry Pi) is tested by CI only** (since 2026-11-23). The maintainer has no `aarch64` hardware. The workflow "Test build" builds and checks pull requests for both architectures, and the weekly job `test-arm` builds the release commit on a native `ubuntu-24.04-arm` runner (free for public repositories; no QEMU, which was too slow). A failing `test-arm` holds back the weekly release for both architectures, so both always get the same version. Nothing runs the add-on itself on `aarch64` (s6, ttyd, tmux); the checks only start Claude Code, Python, the tools and the MCP server in the image.
- `addon/README.md` does not exist, so the add-on overview in the store shows only the description. `url` in `config.yaml` links to this repository. `addon/DOCS.md` (Documentation tab) exists since dktzde/hass-claude-code#47; keep it in step with the README (options, tips, paths) and keep it short, the README has the details.
- The option `additional_packages` installs packages on every start (needs internet, start fails if a package is missing).
- The option `test_browser` (since 0.25.0) installs Chromium on every start instead of having it in the image, where every user would download it. It is a service of its own (`test-browser`), so a slow or failed download neither delays nor stops the start.
- **Docs search** is SQLite FTS5 with fallbacks and typo correction. Alternatives such as MiniSearch, Fuse.js or Typesense were considered; FTS5 plus its own vocabulary needs no new dependency and keeps the index built at image build time.
- The semantic doc search was **removed** in 0.3.0 at the maintainer's request (Claude does not need it; it never worked because the docs were never indexed with embeddings). Do not bring back Transformers.js, ONNX Runtime or sqlite-vec without a new decision. On 2026-11-10 the old search service of the `hass-dev-docs` skill (`.claude/skills/hass-dev-docs/service/`, Express + sqlite-vec + Transformers.js, not part of the image) was removed as well; the skill and the `hass-docs-search` subagent now search with `rg`. Trigger: Dependabot alert #1 (`glob`, dismissed as not used).
- Prebuilt images (building in CI and pulling instead of building on the device) were considered and **rejected** for now. Building on the device works, and the stamps solve the layer cache problem.
- better-sqlite3 13 adds about 15 MB to the image (SQLite sources and prebuilt binaries for all platforms). The builder could delete `deps/`, `src/` and the binaries of other platforms after `pnpm prune --prod`; not done, to keep the build simple.
- Claude Code cloud sessions cannot build the image (image layers from `ghcr.io`, Docker Hub and the Alpine CDN are blocked or rate-limited there). Build with the test run of the Action; `MAINTENANCE.md` shows how to test the MCP server locally with Node.js.
