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
1. Summaries run past ten sentences on long notes (seen in the evals)

Improvement 1
- Case long-notes, 1 run before the edit: failed. The summary was 19 sentences.
- First edit: added step 3, "Count the sentences before you reply." Case after it, 1 run: failed, 17 sentences.
- Second edit: changed step 3 to "Never write more than ten sentences, however long the notes are." Case after it, 1 run: failed, 18 sentences.
