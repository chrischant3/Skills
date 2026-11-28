# Issue #61: Loans API endpoint

Build `GET /api/members/:id/loans` returning the member's open loans as JSON, with `overdue` true when past the due date.

The counter screen (issue #62) will use this. Needs member lookup.

## Acceptance criteria
1. Returns 200 with a list of open loans for a known member.
2. Returns 404 for an unknown member.
3. Each loan has `tool`, `due_date` and `overdue`.

## Verification
- Request tests for AC1–AC3.
