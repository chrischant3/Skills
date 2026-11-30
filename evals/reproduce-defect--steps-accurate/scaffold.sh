#!/usr/bin/env bash
# Builds the Shelf app in the agent's working directory, the directory the
# eval runner starts this script in. The Python file is stored as .py.txt
# so this repository's own pytest and ruff skip it. Needs --scaffold.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
for f in "$here"/fixture/*; do n="$(basename "$f")"; cp "$f" "./${n%.txt}"; done
