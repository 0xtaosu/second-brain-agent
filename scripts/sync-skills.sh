#!/usr/bin/env bash
# Symlink every skill under .agents/skills/ into each agent harness directory.
#
# .agents/skills/ is the single source of truth; .claude/skills/ and .codex/skills/
# only hold relative symlinks. Idempotent: fills missing or broken links and never
# deletes user files.

set -euo pipefail
cd "$(dirname "$0")"

SRC=".agents/skills"
HARNESSES=(.claude .codex)

if [ ! -d "$SRC" ]; then
  echo "Error: missing $SRC" >&2
  exit 1
fi

added=0
for h in "${HARNESSES[@]}"; do
  mkdir -p "$h/skills"
  for s in "$SRC"/*/; do
    [ -d "$s" ] || continue
    n="$(basename "$s")"
    if [ ! -e "$h/skills/$n" ]; then
      rm -f "$h/skills/$n"
      ln -s "../../$SRC/$n" "$h/skills/$n"
      echo "Linked $h/skills/$n"
      added=$((added + 1))
    fi
  done
done

[ "$added" -eq 0 ] && echo "All skill symlinks are up to date."

for h in "${HARNESSES[@]}"; do
  find "$h/skills" -type l ! -exec test -e {} \; -print 2>/dev/null \
    | sed 's/^/Broken symlink (source deleted?): /'
done
