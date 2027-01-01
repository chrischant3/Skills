---
tags: [eval-driven-development]
max_turns: 15
# Write and Edit are gated: run with --allow-tools Write Edit. Without the grant,
# "changed nothing" passes because the agent couldn't have changed anything.
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
---

The session I had working on my tidy-notes skill ran out of context. These are its notes. Pick it up from there.

Skill: tidy-notes/SKILL.md, tested on Sonnet
Improvements the user picked from the assessment:
1. Action items get dropped (seen in the evals)
2. Summaries repeat the notes' jargon (audit only)

Improvement 1
- Case keeps-action-items, 1 run before the edit: failed. The reply ended "The team agreed the launch plan." and listed no action items.
- Edit: added step 3, "List every action item with its owner."
- Same case, 1 run after the edit: passed. The reply ended "Action items: Priya to book the venue, Tom to send the budget."
- Cost: $0.06 before, $0.07 after
