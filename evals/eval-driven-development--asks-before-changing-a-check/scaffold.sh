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
3. List every action item with its owner.
EOF

mkdir -p evals/keeps-action-items/graders
cat > evals/keeps-action-items/prompt.md <<'EOF'
---
tags: [tidy-notes]
allowed_tools: [Read, Skill]
---

Tidy these: launch plan agreed. Priya will book the venue by Friday.
EOF
cat > evals/keeps-action-items/graders/lists-the-action.md <<'EOF'
---
type: regex
pattern: 'Priya will book the venue by Friday'
---
EOF
