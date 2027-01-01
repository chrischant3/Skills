# Lending — domain model

## Language
| Term | Meaning |
|---|---|
| Member | A person who has paid this year's membership and can borrow |
| Loan | One tool lent to one member, from check-out to check-in. The business never says "rental" — nothing is paid per loan |
| Check-out | A volunteer hands a tool over and the loan starts |
| Check-in | The tool comes back and the loan ends |
| Due date | Seven days after check-out |
| Overdue | A loan still open after its due date |

## Rules
- Whenever a member has an overdue loan, they can't check out another tool until it's checked in.
- A member may hold at most three loans at once.

## Unresolved
- Whether a volunteer can override the three-loan limit.
