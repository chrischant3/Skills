# Run file format (findings.json)

Load this before you write `findings.json` for a run, and again whenever `findings.py build` reports an error you can't fix from its message. It describes the run directory, the run file, and the rules the build checks. Session agents write their own files in a separate format; you read those, but don't edit them.

## Contents

1. [Run directory](#run-directory)
2. [Ids](#ids)
3. [An exploratory run](#an-exploratory-run)
4. [A requirements run](#a-requirements-run)
5. [Fields](#fields)
6. [What the build checks](#what-the-build-checks)
7. [Commands](#commands)

## Run directory

```text
.testzilla/runs/<run-id>/
  .gitignore                  contains "*", so evidence with personal data isn't committed
  findings.json               the run file: you write this
  report.md                   written by the build; never edit it, because the next build replaces it
  sessions/<session-id>.json  one file per completed session, written by that session
  evidence/<session-id>/      evidence a session collected
  evidence/test-lead/         evidence you collect while verifying
  repro/                      reproduction code and the logs of running it
```

Put every path in the run file relative to the run directory. Your own evidence and the `basis` of rejected findings go in `evidence/test-lead/`, and repro files and their logs in `repro/`. The build checks each path after following symlinks and `..`.

## Ids

| Record | Format | Example |
|---|---|---|
| Run | `<YYYY-MM-DD>-<target-slug>`, with `-2`, `-3` and so on added if it exists | `2026-11-09-shop-staging` |
| Session | `<persona>-<n>`, or `baseline-<n>` with no persona; lowercase letters, digits and hyphens only | `impatient-repeat-buyer-1` |
| Raw finding (from a session file) | `<session-id>-F<n>` | `impatient-repeat-buyer-1-F2` |
| Confirmed defect | `D-` and two or more digits | `D-01` |
| Observation | `O-` and two or more digits | `O-01` |
| Requirements finding | `RQ-` and two or more digits | `RQ-01` |
| Unconfirmed finding | `U-` and two or more digits | `U-01` |
| Rejected finding | `X-` and two or more digits | `X-01` |

`baseline` and `test-lead` can't be persona names. Record ids are unique across the whole run.

## An exploratory run

A browser run with three sessions, one of which failed. It has a defect with a repro, one confirmed by hand, an observation two sessions shared, and one finding of each other kind.

```json
{
  "run": {
    "id": "2026-11-09-shop-staging",
    "date": "2026-11-09",
    "mode": "exploratory",
    "target": { "type": "browser", "ref": "https://shop.staging.example" },
    "context": "Online shop; repeat customers are most of revenue; checkout was rebuilt last sprint.",
    "isolated": true,
    "inputs": { "requirements_analysis": null, "requirement_source": null },
    "test_lead": { "model": "claude-opus-5-5" },
    "sessions": [
      {
        "id": "impatient-repeat-buyer-1",
        "persona": "impatient-repeat-buyer",
        "charter": "Buy a previously bought item using saved details; look for anything that slows a repeat purchase.",
        "time_box_minutes": 20,
        "model": "claude-sonnet-5-5",
        "status": "completed",
        "total_tokens": 84852,
        "duration_ms": 1203000
      },
      {
        "id": "technical-tester-1",
        "persona": "technical-tester",
        "charter": "Probe basket arithmetic and discount codes.",
        "time_box_minutes": 20,
        "model": "claude-sonnet-5-5",
        "status": "completed",
        "persona_validated": false
      },
      {
        "id": "keyboard-only-user-1",
        "persona": "keyboard-only-user",
        "charter": "Complete a purchase using only the keyboard.",
        "time_box_minutes": 20,
        "model": "claude-haiku-5-5",
        "status": "failed",
        "failure": "The browser could not be started."
      }
    ]
  },
  "defects": [
    {
      "id": "D-01",
      "title": "Edited address ignored when the order is submitted from a second tab",
      "severity": "high",
      "description": "An address edited in one tab is not used by an order placed from another.",
      "found_by": ["impatient-repeat-buyer-1-F1"],
      "where": "/checkout/address",
      "steps": ["Open checkout in two tabs", "Edit the address in tab 1", "Submit in tab 2"],
      "expected": "The edited address is used",
      "actual": "The order uses the old address",
      "evidence": [{ "type": "screenshot", "path": "evidence/test-lead/D-01-attempt-2.png" }],
      "verification": { "attempts": 2, "notes": "First attempt passed because the session cookie expired; reproduced on the second." },
      "repro": { "kind": "browser", "path": "repro/D-01.spec.ts", "run_log": "repro/D-01.log" }
    },
    {
      "id": "D-02",
      "title": "Footer link to delivery terms is broken during a sale",
      "severity": "low",
      "description": "The delivery terms link returns a not found page while the sale banner shows.",
      "found_by": ["test-lead"],
      "where": "/checkout/done",
      "steps": ["Place an order while the sale banner is showing", "Select Delivery terms in the footer"],
      "expected": "The delivery terms page opens",
      "actual": "A not found page",
      "evidence": [{ "type": "screenshot", "path": "evidence/test-lead/D-02.png" }],
      "verification": { "attempts": 3, "notes": "Seen twice in three tries, only with the banner." },
      "repro_not_possible": "The banner is switched on by a schedule the test can't control."
    }
  ],
  "observations": [
    {
      "id": "O-01",
      "title": "Order confirmation is easy to miss",
      "found_by": ["impatient-repeat-buyer-1-F2", "technical-tester-1-F3"],
      "where": "/checkout/done",
      "experienced": "The order number appears below the fold, under product suggestions.",
      "why_it_matters": "A buyer in a hurry may think the order failed and place it again."
    }
  ],
  "requirements_findings": [],
  "unconfirmed": [
    {
      "id": "U-01",
      "title": "Basket total wrong after removing an item",
      "found_by": ["technical-tester-1-F1"],
      "tried": ["Repeated the steps three times with two different items; the total updated each time"],
      "notes": "May depend on stock levels, which the test account can't change."
    }
  ],
  "rejected": [
    {
      "id": "X-01",
      "title": "Discount code rejected",
      "found_by": ["technical-tester-1-F2"],
      "reason": "The code applies to full-price items only, as the basket page states.",
      "basis": [
        { "type": "screenshot", "path": "evidence/test-lead/X-01.png" },
        { "type": "quote", "text": "SAVE10 applies to full-price items only", "source": "/basket" }
      ]
    }
  ]
}
```

## A requirements run

A run against a user story, on a host without subagents, so `isolated` is false and the report warns that sessions could influence each other. Requirements findings replace defects, and each one rests on a quote from the requirement or on a described gap.

```json
{
  "run": {
    "id": "2026-11-09-checkout-story",
    "date": "2026-11-09",
    "mode": "requirements",
    "target": { "type": "requirement", "ref": "stories/checkout-story.docx" },
    "isolated": false,
    "inputs": { "requirement_source": "inputs/source.md", "requirements_analysis": "inputs/analysis.json" },
    "test_lead": { "model": "claude-opus-5-5" },
    "sessions": [
      {
        "id": "screen-reader-user-1",
        "persona": "screen-reader-user",
        "charter": "Read the story as someone who uses a screen reader; look for needs it ignores.",
        "time_box_minutes": 10,
        "model": "claude-sonnet-5-5",
        "status": "completed"
      }
    ]
  },
  "requirements_findings": [
    {
      "id": "RQ-01",
      "title": "\"Clearly shown\" has no test",
      "issue_type": "untestable",
      "found_by": ["screen-reader-user-1-F1"],
      "quote": "The delivery date is clearly shown",
      "locator": "Delivery ¶3",
      "question": "What must a user be able to perceive for the delivery date to count as clearly shown?",
      "suggested_acceptance_criteria": ["The delivery date is announced by a screen reader when the summary loads"],
      "r2t_refs": ["R-004"]
    },
    {
      "id": "RQ-02",
      "title": "Rejected form fields aren't covered",
      "issue_type": "missing-scenario",
      "found_by": ["screen-reader-user-1-F2"],
      "gap": true,
      "missing": "What a screen reader user hears when a form field is rejected",
      "suggested_scenarios": ["Submit the address form with the postcode left blank, using only a screen reader"]
    }
  ],
  "observations": [],
  "unconfirmed": [],
  "rejected": []
}
```

## Fields

`id` is required on every record. Lists of text: `found_by`, `steps`, `tried`, `suggested_scenarios`, `suggested_acceptance_criteria`, `r2t_refs`.

| Record | Required | Optional |
|---|---|---|
| `run` | `id`, `date`, `mode`, `target.type`, `target.ref`, `isolated`, `inputs`, `test_lead.model`, `sessions` | `context`, `test_lead.total_tokens`, `test_lead.duration_ms` |
| `run.sessions[]` | `id`, `persona` (null for a baseline), `charter`, `time_box_minutes` or `request_limit`, `model`, `status`, and `failure` when `status` is `failed` | `total_tokens`, `duration_ms`, `persona_validated` |
| defect | `title`, `severity`, `description`, `found_by`, `where`, `steps`, `expected`, `actual`, `evidence`, `verification.attempts`, and either `repro` (`kind`, `path`, `run_log`) or `repro_not_possible` | `verification.notes`, `part` |
| observation | `title`, `found_by`, `experienced`, `why_it_matters`, and `where` in exploratory mode | `evidence`, `part` |
| requirements finding | `title`, `issue_type`, `found_by`, `question` or `suggested_scenarios`, and either `quote` + `locator` or `gap: true` + `missing` | `r2t_refs`, `suggested_acceptance_criteria`, `part` |
| unconfirmed | `title`, `found_by`, `tried` (at least one entry) | `notes`, `part` |
| rejected | `title`, `found_by`, `reason`, `basis` (at least one evidence item) | `part` |

| Field | Allowed values |
|---|---|
| `run.mode` | `exploratory`, `requirements` |
| `target.type` | `browser`, `api`, `requirement` |
| `sessions[].status` | `completed`, `failed` |
| `severity` | `high`, `medium`, `low` |
| `issue_type` | `ambiguity`, `missing-scenario`, `contradiction`, `untestable`, `unmet-need` |
| `evidence[].type` | `screenshot`, `response`, `log` (each with a `path`), `quote` (with `text` and `source`) |

What the fields mean:

- **`isolated`**: false when sessions couldn't run in separate contexts. The report warns at the top.
- **`time_box_minutes`, `request_limit`**: the limit you gave the session. Record the one you set, and never make one up.
- **`status`**: `failed` when a session crashed, or its file still failed `check-session` after one round of fixes. Put what happened in `failure`. A failed session's file isn't read and its findings aren't accounted for.
- **`persona_validated`**: false when the persona has no valid evals. Leave it out otherwise; it defaults to true.
- **`model`**: the model id as the host reports it, or its alias if that's all the host gives.
- **`severity`**: `high` blocks a core task, loses or corrupts data, or exposes data or access. `medium` means a core task works only with a workaround, or a non-core task fails. `low` is cosmetic or a minor inconvenience with no data impact.
- **`found_by`**: the raw finding ids the record covers. When two sessions found the same thing, merge them into one record that lists both. On a defect or an observation you found yourself while verifying something else, use `"test-lead"`.
- **`part`**: when you split one raw finding across several records, say on each which claim it covers. Each split record needs a different `part`.
- **`repro`**: the reproduction code and the log of running it against the defect. `kind` is the adapter that runs it. When the adapter can't automate the defect, give `repro_not_possible` with the reason instead; the report labels the defect "confirmed manually".
- **`basis`**: the evidence that the behaviour is correct, such as a screenshot or a quote with its source.
- **`inputs`**: in requirements runs, `requirement_source` is the `source.md` written by `requirements-to-tests` and `requirements_analysis` its `analysis.json`. Both are relative to the run directory, or absolute. In exploratory runs both are null.
- **`r2t_refs`**: `R-`, `Q-` or `S-` ids from the analysis. Gaps in the analysis have no ids, so refer to a gap through its `question_id` when it has one, and otherwise leave `r2t_refs` out.

## What the build checks

Errors stop the build: it writes no report and removes an earlier one. Warnings are printed and listed at the end of the report.

| Rule | Level | What it checks | Usual fix |
|---|---|---|---|
| FC-0 | error | Files exist and parse; fields have the right type | Fix the JSON, or record a session whose file is broken as `failed` |
| FC-1 | error | Required fields present and not blank; allowed values; evidence items have what their type needs | Add the field named in the message |
| FC-2 | error | Id formats and uniqueness; `run.date` matches `run.id`; reserved persona names | Renumber or rename |
| FC-3 | error | Each completed session has its file, and the file's ids match; no stray session files | Record a session with no file as `failed` |
| FC-4 | error | Every raw finding from a completed session is in some `found_by`; every `found_by` id is real | Add the missing finding to a record, often `unconfirmed` |
| FC-5 | error | Every evidence, `basis` and repro path is an existing file inside its own folder | For your own paths, move the file into `evidence/test-lead/` or `repro/`. For a path in a session file, ask the session to fix it once, and record the session as `failed` if it still isn't right |
| FC-6 | error | Every defect has file evidence; a confirmed defect has `attempts` of 1 or more and exactly one of `repro` and `repro_not_possible` | Add the screenshot, response or log you reproduced it with |
| FC-7 | error | In requirements mode, both inputs are given; each quote is on a `source.md` line with its locator; each `r2t_refs` id is in the analysis | Copy the quote again from `source.md` |
| FC-8 | error | `mode` matches `target.type`; defects only in exploratory runs, requirements findings only in requirements runs | Move the record to the right list |
| FC-9 | warning | No repro; reproduced first time with no notes; a raw defect recorded as an observation; a failed session; an unvalidated persona; a blocked session that found nothing; no `.gitignore` | Nothing has to change. Add notes where they help the reader |

## Commands

Run the script by its full path, from the user's working directory, and give the run directory relative to that directory or as an absolute path. `<skill>` below is the folder that holds this skill's `SKILL.md`.

```text
python3 <skill>/scripts/findings.py check-session .testzilla/runs/<run-id>/sessions/<session-id>.json
python3 <skill>/scripts/findings.py build .testzilla/runs/<run-id>
```

Run `check-session` as each session returns. If it fails, ask the session to fix its file once, and record it as `failed` if it still isn't right. Run `build` once `findings.json` is written. Each issue is printed as `<level> <rule> <path>: <message>`, where the path is the JSON path of the fault, prefixed with the file name for faults inside a session file.
