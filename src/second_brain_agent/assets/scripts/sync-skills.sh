#!/usr/bin/env bash
# Sync .agents/skills/ into configured harness directories.
# Delegates to `sb-agent sync-skills` when installed; otherwise falls back to
# safe relative symlink creation without deleting non-symlink user files.

set -euo pipefail
VAULT_DIR="$(cd "$(dirname "$0")" && pwd)"

if command -v sb-agent >/dev/null 2>&1; then
  exec sb-agent sync-skills --vault "$VAULT_DIR" "$@"
fi

cd "$VAULT_DIR"
SRC=".agents/skills"
HARNESSES=(.claude .codex)

if [ ! -d "$SRC" ]; then
  echo "Error: missing $SRC" >&2
  exit 1
fi

added=0
conflicts=0
for h in "${HARNESSES[@]}"; do
  mkdir -p "$h/skills"
  for s in "$SRC"/*/; do
    [ -d "$s" ] || continue
    n="$(basename "$s")"
    dst="$h/skills/$n"
    if [ -L "$dst" ] && [ -e "$dst" ]; then
      continue
    elif [ -e "$dst" ]; then
      echo "Conflict (non-symlink exists): $dst" >&2
      conflicts=$((conflicts + 1))
      continue
    elif [ -L "$dst" ]; then
      # Replace dangling symlink atomically via ln -sfn
      ln -sfn "../../$SRC/$n" "$dst"
      echo "Relinked $dst"
      added=$((added + 1))
    else
      ln -s "../../$SRC/$n" "$dst"
      echo "Linked $dst"
      added=$((added + 1))
    fi
  done
done

[ "$added" -eq 0 ] && [ "$conflicts" -eq 0 ] && echo "All skill symlinks are up to date."
[ "$conflicts" -gt 0 ] && exit 1
exit 0
