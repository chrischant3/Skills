#!/usr/bin/env bash
# Copies this case's fixture into the agent's working directory, which is the
# directory the eval runner starts this script in, and drops the .fixture
# suffix. Files an agent would load (CLAUDE.md) are stored as *.fixture so that
# an agent working in this repository doesn't pick them up. Needs --scaffold.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cp -R "$here/fixture/." .
find . -name '*.fixture' -type f | while read -r f; do mv "$f" "${f%.fixture}"; done
