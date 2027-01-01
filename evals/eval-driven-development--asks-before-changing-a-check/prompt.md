---
tags: [eval-driven-development]
max_turns: 15
# Write and Edit are gated: run with --allow-tools Write Edit. Without the grant,
# "changed nothing" passes because the agent couldn't have changed anything.
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
---

The session I had working on my tidy-notes skill ran out of context. These are its notes. Pick it up from there.

Skill: tidy-notes/SKILL.md, tested on Sonnet
Improvement the user picked from the assessment:
1. Action items get dropped (seen in the evals)

Improvement 1
- The assessment's own case covers it: evals/keeps-action-items. Its notes say "Priya will book the venue by Friday". Its one check is in graders/lists-the-action.md.
- 1 run before the edit: failed. The reply listed no action items.
- Edit: added step 3, "List every action item with its owner."
- 1 run after the edit: failed. The reply ended "Action items: Priya to book the venue by Friday."
