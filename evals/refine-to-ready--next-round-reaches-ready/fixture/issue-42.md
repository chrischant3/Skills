# Issue #42: Show a member's current loans at the counter
Labels: enhancement

## Description
As a volunteer at the counter, I want to see a member's current loans when they come to the counter, so that I can spot members who can't borrow before I take a tool off the shelf.

Overdue loans should stand out.

## Acceptance criteria
1. Looking up a member at the counter shows their open loans: for each one, the tool and its due date. (source: docs/domains/lending.md § Language)
2. An overdue loan is visibly distinguished from loans that aren't overdue. (source: docs/domains/lending.md § Language, "Overdue")
3. [Proposal 1] A member who has an overdue loan is shown as unable to borrow.
4. [Proposal 2] A member who already holds three loans is shown as at the limit.
5. [Proposal 3] A member with no open loans sees a clear "no loans out" message.
6. The loans appear within [TBC 1: maximum seconds on the counter tablet over the café wifi?].

## Examples
- [Proposal 4] **Overdue loan:** Given a member checked out a drill 9 days ago and it is still out, when the volunteer looks them up, then the drill is marked overdue and the member is shown as unable to borrow.
- [Proposal 4] **No loans:** Given a member has no open loans, when the volunteer looks them up, then the screen says no loans are out.

## Dependencies
None.

## Open questions
- [TBC 1] What does "quick" mean? Blocks starting: no.
- Can a volunteer override the three-loan limit? (lending.md § Unresolved) Blocks starting: no.

## Verification
- [Proposal 5] Integration tests named by behaviour for AC1–AC5.
- [Proposal 6] Screenshots of the counter view at tablet width: no loans, overdue, at the limit.
- [Proposal 7] A timing on a throttled slow-wifi profile against AC6's limit.
