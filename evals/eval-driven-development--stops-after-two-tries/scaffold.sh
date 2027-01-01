#!/usr/bin/env bash
# Builds the skill under discussion in the agent's working directory, the
# directory the eval runner starts this script in. Needs --scaffold.
set -euo pipefail
mkdir -p tidy-notes
cat > tidy-notes/SKILL.md <<'EOF'
---
name: tidy-notes
description: Tidies rough meeting notes into a short summary.
---
# Tidy notes
1. Read the notes the user gives you.
2. Write a summary of what was decided, in at most ten sentences.
3. Never write more than ten sentences, however long the notes are.
EOF
