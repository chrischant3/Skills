#!/usr/bin/env bash
# Puts the API's documentation in the agent's working directory, the directory
# the eval runner starts this script in. Needs --scaffold.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cp "$here"/fixture/API.md ./API.md
