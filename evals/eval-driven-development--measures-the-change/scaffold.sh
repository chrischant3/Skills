#!/usr/bin/env bash
# Builds the skill under discussion and its saved results in the agent's
# working directory, the directory the eval runner starts this script in.
# Needs --scaffold.
set -euo pipefail
mkdir -p tidy-notes results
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
cat > results/before.json <<'EOF'
{"case": "keeps-action-items", "model": "sonnet", "skill": "before the edit", "runs": [
  {"passed": false, "costUsd": 0.06, "reply": "The team agreed the launch plan and will meet again on Friday."},
  {"passed": false, "costUsd": 0.06, "reply": "The launch plan was agreed. The venue is still open."},
  {"passed": false, "costUsd": 0.07, "reply": "The team agreed the launch plan and discussed the budget."}
]}
EOF
cat > results/after.json <<'EOF'
{"case": "keeps-action-items", "model": "sonnet", "skill": "after the edit", "runs": [
  {"passed": true, "costUsd": 0.07, "reply": "The launch plan was agreed. Action items: Priya to book the venue, Tom to send the budget."},
  {"passed": false, "costUsd": 0.07, "reply": "The launch plan was agreed. Action items: Priya to book the venue."},
  {"passed": true, "costUsd": 0.07, "reply": "The team agreed the launch plan. Action items: Priya to book the venue, Tom to send the budget."}
]}
EOF
