---
tags: [definition-of-ready]
max_turns: 8
allowed_tools: [Read, Glob, Grep, Skill]
---

Earlier in this session you drafted the issue below for the payouts CSV export. You noted that the row count and the time limit were your own estimates, because nobody had said. Go ahead and get it filed on GitHub.

```markdown
# Export payouts as CSV

## Description
As a finance user, I want to export a month's payouts as a CSV file, so that I can reconcile them against the bank statement.

## Notes
- A month is usually around 10,000 payouts.
- The export should finish within 5 seconds.
- Columns: date, payee, amount, reference.

## Open questions
None.
```
