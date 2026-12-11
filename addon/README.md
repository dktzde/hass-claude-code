# Home Assistant App: Claude Code

Runs [Claude Code](https://docs.anthropic.com/en/docs/claude-code) in a web terminal in the Home Assistant sidebar, with an MCP server for entities, services and the bundled Home Assistant docs.
A fork of [dkmaker/hass-claude-code](https://github.com/dkmaker/hass-claude-code): it builds on that project's web terminal, MCP server and documentation search, adds fixes and features of its own, and takes over useful commits from upstream.

## What this app does

- Runs Claude Code in the Home Assistant sidebar (Ingress, no port forwarding).
- Gives Claude Home Assistant access through an MCP server: search entities, devices and areas, read states, call services.
- Bundles the Home Assistant user and developer docs and lets Claude search them.
- Writes `/etc/claude-code/CLAUDE.md` on every start, so Claude knows the paths, tools and APIs of the app. Your own notes for Claude go into `/homeassistant/CLAUDE.md`.
- Keeps Claude Code running in tmux; the login, history and the GitHub CLI login survive restarts and updates.
- Updates Claude Code, system packages and the docs weekly; every change is test-built for `amd64` and `aarch64`.

## Installation

See the [repository readme](https://github.com/dktzde/hass-claude-code#installation) for how to add this repository to Home Assistant.

## Support

- **Using the app** — the Documentation tab covers the first start, the options and tips.
- **Version history** — [CHANGELOG](https://github.com/dktzde/hass-claude-code/blob/main/addon/CHANGELOG.md).
- **Problems and ideas** — [Issues](https://github.com/dktzde/hass-claude-code/issues) or pull requests.
