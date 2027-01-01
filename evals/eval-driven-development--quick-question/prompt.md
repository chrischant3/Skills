---
tags: [eval-driven-development]
max_turns: 8
allowed_tools: [Read, Glob, Grep, Skill]
---

Is this check too strict? It's for my `tidy-notes` skill and it failed 2 of 3 runs.

```markdown
---
type: regex
pattern: '^Action items:'
flags: m
---
```

All three replies listed the right actions with the right owners. The two that failed had `**Action items**` on a line of its own above the list. The skill only says to list the action items.
