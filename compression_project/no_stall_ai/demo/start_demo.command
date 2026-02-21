#!/bin/bash
DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "${DIR}/.." && pwd)"
PYTHON="python3"
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  PYTHON="python"
fi
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "Python 3 is required to run the NoStall demo." >&2
  read -r -p "Press Enter to close..." _unused
  exit 1
fi
cd "$ROOT" || exit 1
"$PYTHON" "$DIR/start_demo.py"
echo "Press Enter to close..."
read -r _unused
