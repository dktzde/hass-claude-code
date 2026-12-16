#!/usr/bin/env bash
# Prints the body of the base image issue, or nothing when there is nothing to
# do: no newer base image and no support end coming up. Run from the repo root.
# Needs gh (GH_TOKEN), curl and jq; NOTICE_DAYS_MAIN/COMMUNITY can be overridden.
set -euo pipefail
source "$(dirname "$0")/support-lib.sh"
source "$(dirname "$0")/base-compare-lib.sh"
notice_main=${NOTICE_DAYS_MAIN:-90}
# Community: only 2 days ahead. Its end is mostly an estimate (next Alpine
# release), and there is nothing to do before a new base image is out, which
# opens the issue anyway (maintainer's choice, 2026-11-22; was 30 days).
notice_community=${NOTICE_DAYS_COMMUNITY:-2}

# The base image is the fixed FROM of the final stage in the Dockerfile (no build.yaml)
current=$(grep -oP '^FROM ghcr.io/hassio-addons/base:\K\S+' addon/Dockerfile)
builder=$(grep -oP '^FROM alpine:\K\S+(?= AS mcp-builder)' addon/Dockerfile)
alpine=$(grep -oP '^alpine-release-\K[0-9]+\.[0-9]+' addon/packages.txt 2>/dev/null || echo "$builder")
python=$(grep -oP '^python3-\K[0-9]+\.[0-9]+' addon/packages.txt 2>/dev/null || true)
node=$(grep -oP '^nodejs-\K[0-9]+' addon/packages.txt 2>/dev/null || true)

# --- Newer base image? ---
newer=false
latest_line="- Latest version: unknown (lookup failed)"
if read -r tag url < <(gh release view --repo hassio-addons/app-base --json tagName,url \
                         --jq '"\(.tagName) \(.url)"' 2>/dev/null) &&
   [[ "${tag#v}" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  latest=${tag#v}
  if [ "$latest" != "$current" ] && [ "$(printf '%s\n' "$current" "$latest" | sort -V | tail -1)" = "$latest" ]; then
    newer=true
    new_alpine=$(docker run --rm --entrypoint cat "ghcr.io/hassio-addons/base:$latest" /etc/alpine-release 2>/dev/null || echo unknown)
    if [ "$new_alpine" = unknown ]; then change="unknown"
    elif [ "${new_alpine%.*}" = "$alpine" ]; then change="no, stays $alpine"
    else change="**yes**, $alpine → ${new_alpine%.*}"; fi
    latest_line="- Latest version: \`$latest\` (Alpine \`$new_alpine\`), [release notes]($url)
- Changes the Alpine version: $change"
  else
    latest_line="- Latest version: \`$latest\`, there is no newer one"
  fi
else
  # Fail instead of printing nothing, which would close an open issue
  echo "::error::Could not read the latest hassio-addons/app-base release" >&2
  exit 1
fi

# --- Support of the installed Alpine version ---
# main gets security fixes until its end of life; community only until the
# next stable Alpine release.
alerts=()
alpine_json=$(eol_json alpine-linux)
if [ -z "$alpine_json" ]; then
  echo "::error::Could not read the Alpine support dates from $EOL_API" >&2
  exit 1
fi
release=$(eol_field "$alpine_json" "$alpine" releaseDate)
main_eol=$(eol_field "$alpine_json" "$alpine" eol)
next="${alpine%%.*}.$(( ${alpine#*.} + 1 ))"
community_eol=$(eol_field "$alpine_json" "$next" releaseDate)
community_note=""
if [ -z "$community_eol" ] && [ -n "$release" ]; then
  community_eol=$(date -u -d "$release +6 months" +%F)
  community_note=", estimated: Alpine $next is not out yet"
fi
if [ -n "$main_eol" ]; then
  main_line=$(fmt_date "$main_eol")
  [ "$(days_left "$main_eol")" -le "$notice_main" ] && alerts+=("main repository")
else
  main_line="unknown"
fi
if [ -n "$community_eol" ]; then
  community_line="$(fmt_date "$community_eol")$community_note"
  [ "$(days_left "$community_eol")" -le "$notice_community" ] && alerts+=("community repository")
else
  community_line="unknown"
fi

# --- Base images compared (information only, nothing switches) ---
# Which image offers the newest Alpine first: the community image in use, or
# the official ghcr.io/home-assistant/base. "unknown" when a lookup fails.
newest=$(jq -r '[.[]?.cycle | select(test("^[0-9]+\\.[0-9]+$"))] | sort_by(split(".") | map(tonumber)) | last // empty' \
           <<< "$alpine_json" 2>/dev/null || true)
has_newest() { # ALPINE_CYCLE: yes/no/unknown
  if [ -z "$1" ] || [ -z "$newest" ]; then echo unknown
  elif [ "$1" = "$newest" ]; then echo "**yes**"
  else echo no; fi
}
c_alpine=$(community_alpine "v$latest")
c_cycle=$(grep -oP '^[0-9]+\.[0-9]+' <<< "$c_alpine" || true)
c_has=$(has_newest "$c_cycle")
c_since="–"
if [ "$c_has" = "**yes**" ]; then c_since=$(community_since "$newest"); c_since=${c_since:-unknown}; fi
o_release=$(gh release view --repo home-assistant/docker-base --json tagName --jq .tagName 2>/dev/null || true)
o_cycles=$(official_cycles)
o_cycle=$(tail -1 <<< "$o_cycles")
o_alpine=""
if [ -n "$o_cycle" ]; then
  o_alpine=$(image_alpine "ghcr.io/home-assistant/base:$o_cycle")
  o_alpine=${o_alpine:-$o_cycle}
fi
o_has=unknown
if [ -n "$o_cycles" ] && [ -n "$newest" ]; then
  if grep -qxF "$newest" <<< "$o_cycles"; then o_has="**yes**"; else o_has=no; fi
fi
o_since="–"
if [ "$o_has" = "**yes**" ]; then o_since=$(official_since "$newest"); o_since=${o_since:-unknown}; fi
o_tags=$(paste -sd, <<< "$o_cycles" | sed 's/,/, /g')
# Worth an issue on its own: only the official image has an Alpine version
# newer than the installed one (the community image would open it anyway)
only_official=false
if [ "$o_has" = "**yes**" ] && [ "$c_has" = no ] && [ "$newest" != "$alpine" ]; then
  only_official=true
fi
compare_table="| Image | Latest | Alpine | Has Alpine ${newest:-?} (newest) | Available since |
|---|---|---|---|---|
| [\`ghcr.io/hassio-addons/base\`](https://github.com/hassio-addons/app-base) (in use) | \`$latest\` | \`${c_alpine:-unknown}\` | $c_has | $c_since |
| [\`ghcr.io/home-assistant/base\`](https://github.com/home-assistant/docker-base) (official) | \`${o_cycle:-unknown}\` (release \`${o_release:-unknown}\`; tags ${o_tags:-unknown}) | \`${o_alpine:-unknown}\` | $o_has | $o_since |"

runtime_line() { # PRODUCT CYCLE LABEL
  local eol
  [ -n "$2" ] || return 0
  eol=$(eol_field "$(eol_json "$1")" "$2" eol)
  if [ -n "$eol" ]; then eol=$(fmt_date "$eol"); else eol=unknown; fi
  printf -- '- %s %s: supported until %s\n' "$3" "$2" "$eol"
}

if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  {
    echo "### Base image"
    echo "Installed $current (Alpine $alpine), newer available: $newer"
    echo "Alpine $alpine main until ${main_eol:-?}, community until ${community_eol:-?}"
    echo
    echo "$compare_table"
  } >> "$GITHUB_STEP_SUMMARY"
fi

if [ "$newer" = false ] && [ "${#alerts[@]}" -eq 0 ] && [ "$only_official" = false ]; then
  exit 0
fi

# Issue title for this case (read by the workflow); a new image fixes an ending support too
if [ "$newer" = true ] || [ "${#alerts[@]}" -eq 0 ]; then title="Base image: new version"; else title="Base image: end of support"; fi
if [ -n "${BASE_TITLE_FILE:-}" ]; then printf '%s\n' "$title" > "$BASE_TITLE_FILE"; fi

reason=""
waiting=""
if [ "$newer" = true ]; then
  reason="There is a new version of the base image."
else
  waiting="There is no newer base image yet. This issue is updated every week and shows the new version as soon as one comes out."
fi
if [ "$only_official" = true ]; then
  reason="${reason:+$reason }Only the official image ghcr.io/home-assistant/base has Alpine $newest so far (information only, nothing switches)."
fi
if [ "${#alerts[@]}" -gt 0 ]; then
  reason="${reason:+$reason }Support of the installed Alpine version ends soon or has ended ($(IFS=,; echo "${alerts[*]}" | sed 's/,/, /g'))."
fi

cat << EOF
$reason

## Base image \`ghcr.io/hassio-addons/base\`

- Installed: \`$current\` (Alpine \`$alpine\`)
$latest_line

## Base images compared

$compare_table

Shows which image offers the newest Alpine version (from [endoflife.date](https://endoflife.date/alpine-linux)) first. Information only: the add-on keeps \`ghcr.io/hassio-addons/base\`, nothing switches automatically.

## Support of the installed version

- Alpine $alpine, main repository, for example Python, Node.js, curl, git: updates until $main_line
- Alpine $alpine, community repository, for example ttyd, ripgrep: updates until $community_line
$(runtime_line python "$python" Python)
$(runtime_line nodejs "$node" Node.js)

The community repository only gets updates until the next Alpine release, the main repository for about two years. Source: [endoflife.date](https://endoflife.date/alpine-linux).

## What to do

${waiting:+$waiting

}The switch is deliberately not automatic. A new Alpine version often brings new versions of Python and Node.js, and the builder stage must use the same Alpine version, so the npm packages are installed for the Node.js and libc that run them in the add-on.

- Set \`FROM ghcr.io/hassio-addons/base:…\` of the final stage in \`addon/Dockerfile\` to the new version
- For a new Alpine version: change \`FROM alpine:…\` of the builder stage in \`addon/Dockerfile\`
- Add-on version in \`addon/config.yaml\` and \`addon/CHANGELOG.md\`

[MAINTENANCE.md](${GITHUB_SERVER_URL:-https://github.com}/${GITHUB_REPOSITORY:-dktzde/hass-claude-code}/blob/main/MAINTENANCE.md) has the full checklist (package names, bashio, \`@types/node\`) and the pitfalls of earlier switches.

Then test: on a branch, start the Action "Update add-on" by hand (Run workflow → choose the branch). Runs on branches other than main are test runs: they never publish anything and never change issues.
EOF
