# shellcheck shell=bash
# Helpers for the "Base images compared" table of the base image issue: the
# community image ghcr.io/hassio-addons/base (repo hassio-addons/app-base) and
# the official ghcr.io/home-assistant/base (repo home-assistant/docker-base).
# Information only, nothing switches automatically. Every function prints
# empty values instead of failing, so a lookup error only shows "unknown".
# Needs gh (GH_TOKEN), jq; docker is optional.

# gh_file REPO PATH [REF]: a file of a GitHub repository, empty on failure
gh_file() {
  gh api "repos/$1/contents/$2${3:+?ref=$3}" --jq .content 2>/dev/null | base64 -d 2>/dev/null || true
}

# community_alpine TAG: the Alpine version (X.Y.Z) a community image release is built on
community_alpine() {
  gh_file hassio-addons/app-base base/Dockerfile "$1" | grep -oP '^ARG BUILD_FROM=alpine:\K[0-9.]+' | head -1 || true
}

# community_since ALPINE_CYCLE: date of the first app-base release on that
# Alpine cycle (X.Y), looking back at most 30 releases; empty when unknown
community_since() {
  local cycle=$1 tag date since="" a
  while read -r tag date; do
    a=$(community_alpine "$tag")
    [ -n "$a" ] || return 0
    [ "${a%.*}" = "$cycle" ] || break
    since="${date%%T*} ($tag)"
  done < <(gh api "repos/hassio-addons/app-base/releases?per_page=30" \
             --jq '.[] | select(.draft | not) | "\(.tag_name) \(.published_at)"' 2>/dev/null)
  echo "$since"
}

# official_cycles: the Alpine tags of ghcr.io/home-assistant/base, one per
# line, from the README table ("| base | Alpine | 3.22, 3.23, 3.24 | 3.24 |"),
# else from alpine_version in .github/workflows/builder.yml
official_cycles() {
  local list
  list=$(gh_file home-assistant/docker-base README.md |
         grep -oP '^\|\s*base\s*\|\s*Alpine\s*\|\s*\K[0-9., ]+(?=\|)' | head -1)
  if [ -z "$list" ]; then
    list=$(gh_file home-assistant/docker-base .github/workflows/builder.yml |
           grep -oP 'alpine_version:\s*\[\K[^]]+' | head -1)
  fi
  tr -c '0-9.\n' '\n' <<< "$list" | grep -E '^[0-9]+\.[0-9]+$' | sort -uV || true
}

# official_since ALPINE_CYCLE: date of the first docker-base release after the
# commit that added that Alpine cycle to builder.yml (looking back at most 30
# commits); the commit date when no release followed yet; empty when unknown
official_since() {
  local cycle=$1 sha date added="" file release
  while read -r sha date; do
    file=$(gh_file home-assistant/docker-base .github/workflows/builder.yml "$sha")
    [ -n "$file" ] || return 0
    grep -qE "alpine_version:.*\"$cycle\"" <<< "$file" || break
    added=$date
  done < <(gh api "repos/home-assistant/docker-base/commits?path=.github/workflows/builder.yml&per_page=30" \
             --jq '.[] | "\(.sha) \(.commit.committer.date)"' 2>/dev/null)
  [ -n "$added" ] || return 0
  # A failed request gives empty (unknown); only a successful one without a
  # matching release falls back to the commit date
  release=$(gh api "repos/home-assistant/docker-base/releases?per_page=100" \
    --jq "[.[] | select((.draft | not) and .published_at >= \"$added\")] | sort_by(.published_at) | first
          | if . then \"\(.published_at[0:10]) (\(.tag_name))\" else \"none\" end" 2>/dev/null) || return 0
  case $release in
    none) echo "${added%%T*} (added, no release yet)" ;;
    *) echo "$release" ;;
  esac
}

# image_alpine IMAGE: /etc/alpine-release of an image, empty without docker
image_alpine() {
  command -v docker > /dev/null || return 0
  docker run --rm --entrypoint cat "$1" /etc/alpine-release 2>/dev/null || true
}
