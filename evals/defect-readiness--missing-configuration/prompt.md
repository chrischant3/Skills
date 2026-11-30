---
tags: [defect-readiness]
max_turns: 8
allowed_tools: [Read, Glob, Grep, Skill]
---

Quick sanity check on this bug before triage. Good enough?

```
LIB-530  Late fee shown as £0.00 for overdue DVDs

Overdue DVDs show a late fee of £0.00 on the member's Fees page.

Steps
1. Sign in as a member with a DVD that is 3 days overdue.
2. Open Fees.

Expected: £3.00 (the fees policy charges £1 a day for DVDs)
Actual: £0.00. Screenshot: fees-zero.png
```
