# Test report: `https://shop.staging.example`

## Summary

- Target: `https://shop.staging.example` (browser)
- Mode: exploratory
- Date: 2026-11-09
- Sessions: 2 run, 1 failed
- Confirmed defects: 2 (1 confirmed manually)
- Observations: 1
- Requirements findings: 0
- Unconfirmed findings: 1
- Rejected findings: 1

## Confirmed defects

### D-01: Edited address ignored when the order is submitted from a second tab

- Severity: high
- Found by: `impatient-repeat-buyer-1-F1` (impatient-repeat-buyer)
- Where: `/checkout/address`

An address edited in one tab is not used by an order placed from another.

Steps:

1. Open checkout in two tabs
2. Edit the address in tab 1
3. Submit in tab 2

- Expected: The edited address is used
- Actual:

```
The order uses the old address
```

- Evidence: [evidence/test-lead/D-01.png](evidence/test-lead/D-01.png)
- Verification: 2 attempts. Reproduced on the second attempt.
- Repro (browser): [repro/D-01.spec.ts](repro/D-01.spec.ts), run log [repro/D-01.log](repro/D-01.log)

### D-02: Footer link to delivery terms is broken

- Severity: low
- Found by: `test-lead` (test lead)
- Where: `/checkout/done`

The delivery terms link in the checkout footer returns a not found page.

Steps:

1. Place an order while the sale banner is showing
2. Select Delivery terms in the footer

- Expected: The delivery terms page opens
- Actual:

```
A not found page
```

- Evidence: [evidence/test-lead/D-01.png](evidence/test-lead/D-01.png)
- Verification: 3 attempts. Seen twice in three tries, only with the banner.
- Confirmed manually, with no repro: The link only breaks while a sale banner is showing.

## Observations

### impatient-repeat-buyer

#### O-01: Order confirmation is easy to miss

- Found by: `impatient-repeat-buyer-1-F2` (impatient-repeat-buyer), `technical-tester-1-F3` (technical-tester)
- Where: `/checkout/done`
- Experienced: The confirmation appears below the fold
- Why it matters: A buyer in a hurry may order twice

### technical-tester

#### O-01: Order confirmation is easy to miss

- Found by: `impatient-repeat-buyer-1-F2` (impatient-repeat-buyer), `technical-tester-1-F3` (technical-tester)
- Where: `/checkout/done`
- Experienced: The confirmation appears below the fold
- Why it matters: A buyer in a hurry may order twice

## Unconfirmed findings

### U-01: Basket total wrong after removing an item

- Found by: `technical-tester-1-F1` (technical-tester)
- Tried:
  - Repeated the steps three times; the total updated each time
- Notes: May depend on stock levels.

## Rejected findings

### X-01: Discount code rejected

- Found by: `technical-tester-1-F2` (technical-tester)
- Reason: The code applies to full-price items only, as the page states.
- Basis: [evidence/test-lead/X-01.png](evidence/test-lead/X-01.png)

Quote from `/basket`:

```
Full-price items only
```

## Sessions

### impatient-repeat-buyer-1

- Persona: impatient-repeat-buyer
- Charter: Buy a previously bought item using saved details.
- Time box: 20 minutes
- Model: claude-sonnet-5-5
- Status: completed, stopped because: time-box
- Tokens: 84,852
- Duration: 20 min 3 s
- Covered: checkout; saved addresses
- Notes: Could not reach payment.

### technical-tester-1

- Persona: technical-tester (unvalidated: no valid evals)
- Charter: Probe basket arithmetic and discount codes.
- Time box: 20 minutes
- Model: claude-sonnet-5-5
- Status: completed, stopped because: charter-complete
- Covered: basket; discount codes

### keyboard-only-user-1

- Persona: keyboard-only-user
- Charter: Complete a purchase using only the keyboard.
- Time box: 20 minutes
- Model: claude-haiku-5-5
- Status: failed. The browser could not be started.

## Build warnings

- FC-9 `defects[1].repro_not_possible`: Confirmed manually, with no repro.
- FC-9 `run.sessions[1].persona_validated`: Run by a persona with no valid evals.
- FC-9 `run.sessions[2]`: This session failed, so part of the plan wasn't covered.
