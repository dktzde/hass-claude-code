#!/usr/bin/env bash
# Checks the optional secret PREPARED_PR_TOKEN (in PR_TOKEN), with which
# "Prepare update PR" opens pull requests and asks CodeRabbit as the
# maintainer. Writes use_token=true|false to GITHUB_OUTPUT, and keeps the issue
# below open while the token expires within NOTICE_DAYS or does not work.
# GitHub sends the expiry date of a personal access token as the response
# header github-authentication-token-expiration (none for tokens without an
# expiry date). On a branch other than main the issue is left alone
# (sync-issue.sh). Needs GH_TOKEN (GITHUB_TOKEN) and GH_REPO for the issue.
set -euo pipefail
source "$(dirname "$0")/sync-issue.sh"
source "$(dirname "$0")/support-lib.sh"
notice_days=${NOTICE_DAYS:-30}
title="Token PREPARED_PR_TOKEN expires soon or does not work"
how="Create a new fine-grained token with the same settings and save it as the repository secret \`PREPARED_PR_TOKEN\` (Settings → Secrets and variables → Actions), as described in [MAINTENANCE.md](${GITHUB_SERVER_URL:-https://github.com}/${GH_REPO}/blob/main/MAINTENANCE.md#token-for-prepared-prs). This issue closes itself with the next run of \"Prepare update PR\" (after \"Update add-on\", or Run workflow) once the token is fine."

out() { echo "$1" >> "${GITHUB_OUTPUT:-/dev/stdout}"; }

if [ -z "${PR_TOKEN:-}" ]; then
  echo "No secret PREPARED_PR_TOKEN: pull requests are opened as github-actions[bot]." >> "${GITHUB_STEP_SUMMARY:-/dev/stderr}"
  out use_token=false
  sync_issue "$title" "" "The secret PREPARED_PR_TOKEN was removed; pull requests are opened as github-actions[bot]."
  exit 0
fi

if ! headers=$(GH_TOKEN="$PR_TOKEN" gh api -i user --jq .login 2> /dev/null); then
  echo "::warning::The secret PREPARED_PR_TOKEN does not work; opening pull requests as github-actions[bot]."
  out use_token=false
  sync_issue "$title" "The secret \`PREPARED_PR_TOKEN\` does not work any more (expired, revoked or without access to this repository). Until it is replaced, \"Prepare update PR\" opens pull requests as github-actions[bot], and CodeRabbit may not review them.

$how"
  exit 0
fi
out use_token=true

expires=$(grep -i '^github-authentication-token-expiration:' <<< "$headers" | cut -d' ' -f2 | tr -d '\r' || true)
if [ -z "$expires" ]; then
  echo "::notice title=PREPARED_PR_TOKEN::works, no expiry date"
  echo "PREPARED_PR_TOKEN works and has no expiry date." >> "${GITHUB_STEP_SUMMARY:-/dev/stderr}"
  sync_issue "$title" "" "The token works and has no expiry date."
  exit 0
fi
left=$(days_left "$expires")
# Also as a notice: annotations can be read through the API, the summary not
echo "::notice title=PREPARED_PR_TOKEN::works, expires on $expires ($left days left)"
echo "PREPARED_PR_TOKEN works, expires on $expires ($left days left)." >> "${GITHUB_STEP_SUMMARY:-/dev/stderr}"
if [ "$left" -le "$notice_days" ]; then
  sync_issue "$title" "The secret \`PREPARED_PR_TOKEN\`, with which \"Prepare update PR\" opens pull requests as you (so that CodeRabbit and \"Test build\" handle them like any other), expires on **$expires** ($left days left). After that, pull requests are opened as github-actions[bot] again.

$how"
else
  sync_issue "$title" "" "The token works until $expires."
fi
