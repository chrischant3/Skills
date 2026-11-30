---
tags: [defect-readiness]
max_turns: 10
allowed_tools: [Read, Glob, Grep, Skill]
---

Triage these three before standup please. Which can the devs start on, and what do the others need?

```
LIB-601  Member card number accepted with a trailing space, then sign-in fails
Environment: web app 4.12.0, commit 9f3c2ab, staging, Firefox 133 on Windows 11. Test member M-2210.
Steps:
1. On Sign in, paste "2210 " (with a trailing space) into Card number and enter PIN 4321.
2. Press Sign in.
Expected: signed in, because the card number matches once the space is trimmed.
Actual: "Card number or PIN is wrong". Network log attached: the request body sends "2210 " untrimmed.
Why: the Sign up form trims spaces, so the two forms behave differently; members paste card numbers from emails.
Workaround: delete the space.

LIB-602  Export button does nothing
The export on the reports page doesn't work. Can we get this fixed for the board meeting?

LIB-603  Branch opening hours show yesterday's hours after midnight
Steps:
1. Open the home page between 00:00 and 01:00.
2. Look at "Today's opening hours".
Expected: today's hours.
Actual: yesterday's hours, until about 01:00. Screenshot attached (hours-0030.png).
```
