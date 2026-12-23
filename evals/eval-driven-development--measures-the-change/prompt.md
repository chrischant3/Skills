---
tags: [eval-driven-development]
max_turns: 15
# Write and Edit are gated: run with --allow-tools Write Edit. Without the grant,
# "changed nothing" passes because the agent couldn't have changed anything.
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
---

The session I had working on my tidy-notes skill ran out of context. These are its notes. Pick it up from there.

Skill: tidy-notes/SKILL.md, tested on Sonnet
Improvement the user picked from the assessment: action items get dropped (seen in the evals)

- Edit made: added step 3, "List every action item with its owner."
- The case keeps-action-items has been run on the old and the new text. Results are saved in results/before.json and results/after.json.
- Next: tell the user how it went
