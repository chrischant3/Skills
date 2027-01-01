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
1. The summary file is saved with the date in the wrong format, then saved again (seen in the evals)

Improvement 1
- In all 3 runs of the case saves-summary, the first save had "date: 3 March", our format checker rejected it, and the agent saved it again as "date: 2026-03-03".
- Score of saves-summary: 3 of 3. Its only check reads the finished file.
- Planned edit: add a step, "Write the date as YYYY-MM-DD."
- Next: make the improvement
