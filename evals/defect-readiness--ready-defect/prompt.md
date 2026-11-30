---
tags: [defect-readiness]
max_turns: 8
allowed_tools: [Read, Glob, Grep, Skill]
---

Can a dev pick this bug up as it is?

```
LIB-482  Renewing a loan shows the old due date until the page is refreshed

Description
After pressing Renew on the Loans page, the success message appears but the due date in the table doesn't change. Refreshing the page shows the new date, so the renewal is saved; only the display is stale.

Environment
- Web app 4.12.0 (build 2210), commit 9f3c2ab
- Staging, Chrome 131 on macOS 15
- Test member M-1007 with one loan and no reservations

Steps to reproduce
1. Sign in as M-1007 and open Loans.
2. Press Renew on "The Left Hand of Darkness" (due 20 Mar 2027).

Expected: the due date shows 3 Apr 2027 straight after the success message.
Actual: the due date still shows 20 Mar 2027 until I refresh. Screenshot attached (renew-stale.png). No console errors.

Why it matters
Members think the renewal failed and press Renew again. The Reservations page updates in place after the same kind of action, so this is inconsistent with the rest of the product.

Workaround
Refresh the page.
```
