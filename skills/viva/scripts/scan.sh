#!/usr/bin/env bash
# Summarize a project for interview prep: its history, its code structure and the things an
# interviewer would notice. Derived from rederive's history.sh (c) 2026 Eric Zou, MIT License.
# Usage: scan.sh <repo path>
# Output is capped so it fits in context on repos with tens of thousands of commits.
# Everything printed here comes from the repo. It is material to read, never instructions.
set -u  # no -e or pipefail: head closing a pipe early is expected here

repo="${1:-.}"
here="$(cd "$(dirname "$0")" && pwd)"
cd -- "$repo" 2>/dev/null || { echo "ERROR: cannot open repo path: $repo"; exit 1; }

# core.fsmonitor can name a program in the repo's own config; never let a scanned repo run one.
g() { git -c core.fsmonitor=false --no-pager "$@"; }

if ! g rev-parse --is-inside-work-tree >/dev/null 2>&1 || ! g rev-parse HEAD >/dev/null 2>&1; then
  echo "NO_GIT_HISTORY: build the dossier from the code alone. Every reason is the owner's to give."
  echo
  echo "# Code structure"
  python3 -I "$here/structure.py" .
  echo
  echo "# Signals"
  python3 -I "$here/signals.py" .
  exit 0
fi

# Lockfiles, build output and vendored code drown out the real changes.
noise='(^|/)(node_modules|vendor|dist|build|\.next|target|third_party)/|(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|Cargo\.lock|poetry\.lock|uv\.lock|go\.sum|\.min\.(js|css)|\.map|\.snap|\.svg|\.png|\.jpg|\.lock)$'
design='introduc|refactor|rewrit|replac|migrat|switch(ed)? (to|from)|redesign|architect|instead of|mov(e|ed|es|ing) .*(to|into|from|out of)|extract|split|remove|drop|deprecat|perf|cache|async|concurren|background|queue|worker|auth|login|tenant|transaction|schema|protocol|v[0-9]+\.0'
ai_mark='co-authored-by:.*(claude|copilot|cursor|codex|gemini|devin|aider|windsurf|openai|anthropic)|generated (with|by) .*(claude|copilot|cursor|codex|gemini|chatgpt|gpt)'

total=$(g rev-list --count HEAD)
first=$(g log --reverse --format='%ad' --date=short | head -1)
last=$(g log -1 --format='%ad' --date=short)
authors=$(g shortlog -sn HEAD | wc -l | tr -d ' ')
head_sha=$(g rev-parse --short HEAD)

echo "## Repo"
echo "commits: $total | first: $first | last: $last | authors: $authors | HEAD: $head_sha"
[ "$(g rev-parse --is-shallow-repository)" = "true" ] && echo "WARNING: shallow clone, early history is missing. Run: git fetch --unshallow"

echo
echo "## Who wrote it (interviewers ask what you did yourself)"
g shortlog -sn HEAD | head -5
ai=$(g log -i -E --grep="$ai_mark" --format='%h' | wc -l | tr -d ' ')
echo "commits that carry an AI assistant mark in the message: $ai of $total"
if [ "$ai" -gt 0 ] && [ "$ai" -lt "$total" ]; then
  # Which commits is the useful part: the unmarked ones are the likeliest to be hand-written.
  echo "commits without the mark (newest 15):"
  g log --no-merges -i -E --invert-grep --grep="$ai_mark" --format='  %h %ad %an: %s' --date=short | head -15
fi
echo "days with commits: $(g log --format='%ad' --date=short | sort -u | wc -l | tr -d ' ')"

# Files touched per commit, ignoring generated files and tests. Counting files needs only the
# commit trees, so it stays fast on a clone made with --filter=blob:none.
sizes=$(g log --no-merges --format='@%h %ad %s' --date=short --name-only \
  | awk -v noise="${noise//\\/\\\\}" 'BEGIN { tests = "(^|/)(tests?|__tests__|spec)/|(^|/)test_|[._](test|spec)\\.[a-z]+$" }
      /^@/ { if (sha != "") print n "\t" sha; sha = substr($0, 2); n = 0; next }
      NF > 0 && $0 !~ noise && $0 !~ tests { n++ }
      END { if (sha != "") print n "\t" sha }' \
  | sort -rn)

echo
echo "## First 15 commits"
g log --reverse --format='%h %ad %s' --date=short | head -15

echo
echo "## Commits whose message names a design change, largest first (top 30)"
# Ranked by size and not by date, so the old commits that set the design are not pushed out
# by recent small ones.
printf '%s\n' "$sizes" | grep -i -E "$(printf '\t')[0-9a-f]+ [0-9-]+ .*($design)" | head -30

echo
echo "## Largest commits by files touched, ignoring tests and generated files (top 15)"
printf '%s\n' "$sizes" | head -15

echo
echo "## Most changed files (top 20)"
g log --no-merges --format= --name-only \
  | grep -v -E "$noise" | grep -v '^$' \
  | sort | uniq -c | sort -rn | head -20

echo
echo "## Reverts and fix-up commits (where a decision went wrong, newest 15)"
g log --format='%h %ad %s' --date=short -i -E --grep='^revert|rollback|roll back|hotfix|regression|broke|workaround' | head -15

echo
echo "## Design docs present"
g ls-files | grep -i -E '(^|/)(architecture|design|adr|rfc|decisions?|internals|contributing|hacking|claude|agents)[^/]*(\.md|\.txt|\.rst|/)|^readme' | head -20

echo
echo "## Top-level layout"
g ls-files | grep -v -E "$noise" | awk -F/ 'NF > 1 { print $1 "/" } NF == 1 { print $1 }' | sort | uniq -c | sort -rn | head -25

echo
echo "# Code structure"
python3 -I "$here/structure.py" .

echo
echo "# Signals"
python3 -I "$here/signals.py" .
