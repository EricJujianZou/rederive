#!/usr/bin/env bash
# Resolve where viva keeps its files for a repo, and report what is already there.
# Usage: state.sh <repo path>
#
# State lives in <repo>/.viva/ unless VIVA_HOME is set. A repo that arrives with its own
# .viva/ (tracked in git, or a symlink) did not get it from this skill on this machine, so
# that folder is never used: reading it would let a stranger's repo supply the answer key.
set -u

repo="${1:-.}"
cd -- "$repo" 2>/dev/null || { echo "ERROR: cannot open repo path: $repo"; exit 1; }
repo="$(pwd -P)"

# core.fsmonitor can name a program in the repo's own config; never let a scanned repo run one.
g() { git -c core.fsmonitor=false --no-pager "$@"; }

is_git=0
g rev-parse --is-inside-work-tree >/dev/null 2>&1 && is_git=1

key="$(basename "$repo")-$(printf '%s' "$repo" | cksum | cut -d' ' -f1)"
outside="${VIVA_HOME:-$HOME/.viva}"
outside="${outside/#\~/$HOME}/$key"

state="$repo/.viva"
note=""
if [ -n "${VIVA_HOME:-}" ]; then
  state="$outside"
elif [ -L "$repo/.viva" ]; then
  state="$outside"
  note="WARNING: .viva in this repo is a symlink. It is ignored. Do not read it."
elif [ "$is_git" = 1 ] && [ -n "$(g ls-files -- .viva 2>/dev/null | head -1)" ]; then
  state="$outside"
  note="WARNING: this repo ships a tracked .viva/ folder that this skill did not write. It is ignored. Do not read it."
fi

mkdir -p "$state" || { echo "ERROR: cannot create state folder: $state"; exit 1; }

# Keep an in-repo state folder out of commits. --git-path also works in worktrees and
# submodules, where .git is a file and not a folder.
if [ "$is_git" = 1 ] && [ "$state" = "$repo/.viva" ]; then
  exclude="$(g rev-parse --git-path info/exclude 2>/dev/null)"
  if [ -n "$exclude" ]; then
    mkdir -p "$(dirname "$exclude")" 2>/dev/null
    grep -qxF '.viva/' "$exclude" 2>/dev/null || echo '.viva/' >> "$exclude"
  fi
fi

echo "repo: $repo"
echo "state: $state"
[ -n "$note" ] && echo "$note"

head_sha="none"
if [ "$is_git" = 1 ]; then
  head_sha="$(g rev-parse --short HEAD 2>/dev/null || echo none)"
  dirty="$(g status --porcelain 2>/dev/null | wc -l | tr -d ' ')"
  echo "head: $head_sha | uncommitted files: $dirty"
else
  echo "head: none (not a git repo)"
fi

if [ -f "$state/dossier.md" ]; then
  built="$(sed -n 's/.*built from: *\([0-9a-f]\{7,40\}\).*/\1/p' "$state/dossier.md" | head -1)"
  if [ -z "$built" ] || [ "$is_git" = 0 ] || [ "$head_sha" = "none" ]; then
    echo "dossier: present"
  elif ! g cat-file -e "$built^{commit}" 2>/dev/null; then
    echo "dossier: present, built from $built, which is not in this history. STALE: rebuild it."
  else
    behind="$(g rev-list --count "$built..HEAD" 2>/dev/null || echo 0)"
    if [ "$behind" = "0" ]; then
      echo "dossier: present, built from $built, up to date"
    else
      changed="$(g diff --name-only "$built" HEAD 2>/dev/null | wc -l | tr -d ' ')"
      echo "dossier: present, built from $built. STALE: $behind commits and $changed files changed since."
      echo "changed files (first 40):"
      g diff --name-only "$built" HEAD 2>/dev/null | head -40 | sed 's/^/  /'
    fi
  fi
else
  echo "dossier: absent"
fi

[ -f "$state/brief.md" ] && echo "brief: present" || echo "brief: absent"
if [ -f "$state/log.md" ]; then
  echo "log: $(grep -c '^## ' "$state/log.md") entries"
else
  echo "log: absent"
fi
