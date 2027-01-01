#!/usr/bin/env bash
# a finished project of an invented person; then its head is changed on purpose and the hair stays on the old one
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
SKILL="$(cd "$HERE/../.." && pwd)"
python3 "$SKILL/scripts/face3d.py" selftest --keep face --only pack     # about 5 minutes together
PYTHONPATH="$SKILL/scripts/lib:$SKILL/scripts/steps" "$HOME/.cache/face-3d/venv/bin/python" "$HERE/make_fault.py" face
