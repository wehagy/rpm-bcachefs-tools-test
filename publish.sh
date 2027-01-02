#!/bin/bash
# Called by action.yml: finds the pull request, builds the page and publishes it
set -euo pipefail
here=$(dirname "$0")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# The event does not name the pull request when it comes from a fork
if [[ -z $PR ]]; then
  PR=$(gh api --paginate "repos/$GITHUB_REPOSITORY/pulls?state=open&per_page=100" \
    | jq -rs --arg sha "$COMMIT" '[add[] | select(.head.sha == $sha) | .number] | first // empty')
fi
if [[ -z $PR ]]; then
  echo "No open pull request ends in ${COMMIT:-an unknown commit}: nothing to publish"
  exit 0
fi
[[ $PR =~ ^[0-9]+$ ]] || { echo "Not a pull request number: $PR"; exit 1; }

python3 "$here/collect.py" "$GITHUB_REPOSITORY" "$PR" "$work/data.json"
python3 "$here/render.py" "$work/data.json" "$work/page.html"
jq -n --rawfile body "$work/page.html" --slurpfile data "$work/data.json" \
  '{type: "embedded_html", body: $body, commit_oid: $data[0].commit}' > "$work/request.json"
gh api -X PUT "repos/$GITHUB_REPOSITORY/pulls/$PR/artifacts/$NAME" \
  -H 'X-GitHub-Api-Version: 2026-03-10' --input "$work/request.json" \
  -q '"Published \(.name) in pull request '"$PR"', commit \(.commit_oid[0:7])"'
