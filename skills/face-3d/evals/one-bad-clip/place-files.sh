#!/usr/bin/env bash
# three short films of an invented person: a good way round the head, a shaky one, moods without closed eyes. Takes about 4 minutes
set -eu
SKILL="$(cd "$(dirname "$0")/../.." && pwd)"
python3 "$SKILL/scripts/face3d.py" selftest --clips videos
