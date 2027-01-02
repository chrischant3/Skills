# Spec: findings-contract

Module id: `findings-contract` · Depends on: — · Status: approved 2026-11-09

## Objective

Every other module meets at the same point: *what did the sessions find, and what did the test lead make of it?* `findings-contract` defines that answer once, so session agents, the test lead, requirements mode and the eval harness all read and write the same records.

It has two layers:

- **Session findings:** what one session agent returns. Raw claims, not yet verified, and untrusted (PE-5).
- **Run file:** what the test lead writes after triage and verification. Every raw finding ends up in at least one triaged record: a confirmed defect, an observation, a requirements finding, an unconfirmed finding, or a rejected finding.

A script validates both layers and renders the report from the run file. The report is never written by hand, so it can't drift from the evidence.

**Acceptance criteria**

- Given a valid run directory, the script writes `report.md` from `findings.json` and exits 0.
- Given any contract violation, including unreadable or malformed files, it lists every violation at once, removes any earlier `report.md` so no stale report survives, and exits non-zero.
- Every raw finding from every completed session is accounted for in the run file, so nothing a session reported silently disappears.
- A session that crashed is recorded as failed, and the rest of the run can still be reported.

## Scope

Three review cycles kept finding faults in two areas that belong to other modules, so this spec no longer defines them. It defines the fields; the owning spec defines the behaviour.

| Area | Owned by | What this spec keeps |
|---|---|---|
| How a repro is run and proven: the signal for failing on the defect, passing once fixed, or being inconclusive; how a repro gets the target address and credentials; how the log is tied to the repro | `browser-adapter`, `api-adapter` | The `repro` fields: `kind`, `path`, `run_log` |
| Carrying requirements findings into later runs | `requirements-mode` | Nothing yet. Its records will be added to the run file as an additive change |

## Run Directory

One directory per run. The orchestrator creates it at `.testzilla/runs/<run-id>/` in the user's working directory, or at a path the caller gives (the eval harness always gives one, so parallel runs can't collide). `run-id` is `<YYYY-MM-DD>-<target-slug>`, with `-2`, `-3` and so on added if it already exists.

```text
.testzilla/runs/2026-11-09-shop-staging/
  .gitignore                  contains "*"; written by the orchestrator in every run directory
  findings.json               run file, written by the test lead
  report.md                   rendered by the script; never edited by hand
  sessions/<session-id>.json  session findings, one file per completed session
  evidence/<session-id>/      evidence a session collected
  evidence/test-lead/         evidence from verification
  repro/                      reproduction code and its run logs
```

**Privacy.** Reports can contain screenshots, response bodies and personal data from the target, and usually sit inside the user's own product repo. The `.gitignore` in each run directory keeps the run out of git wherever it was created, without the skill touching the user's own ignore files. To keep a report on purpose, check it for personal data and credentials, then copy it out of the run directory.

**Session isolation (PD-5).** The orchestrator gives each session agent only its own paths: `sessions/<its id>.json` and `evidence/<its id>/`. Sessions are never told where other sessions write.

## Ids

| Record | Id format | Example |
|---|---|---|
| Session | `<persona>-<n>`, or `baseline-<n>` for a no-persona baseline | `impatient-repeat-buyer-1` |
| Raw finding | `<session-id>-F<n>` | `impatient-repeat-buyer-1-F2` |
| Confirmed defect | `D-` and two or more digits | `D-01` |
| Observation | `O-` and two or more digits | `O-01` |
| Requirements finding | `RQ-` and two or more digits | `RQ-01` |
| Unconfirmed finding | `U-` and two or more digits | `U-01` |
| Rejected finding | `X-` and two or more digits | `X-01` |

- Session ids carry the persona name, so `found_by` lists show who found what, and they can't be confused with `requirements-to-tests` scenario ids (`S-001`).
- Session ids become file and folder names, so they use only lowercase letters, digits and hyphens.
- `baseline` and `test-lead` are reserved and can't be persona names. FC-2 checks this here, so private personas that were never linted are covered too.

## Session Findings Contract

Written by a session agent to `sessions/<session-id>.json`. The script checks the shape; the test lead checks the claims. The persona, charter and time box are not repeated here: the test lead set them, so they are recorded in the run file.

```json
{
  "session": { "id": "impatient-repeat-buyer-1", "stopped_because": "time-box" },
  "findings": [
    {
      "id": "impatient-repeat-buyer-1-F1",
      "kind": "defect",
      "title": "Saved address lost when switching tabs mid-checkout",
      "where": "/checkout/address",
      "steps": ["Open checkout in two tabs", "Edit the address in tab 1", "Submit in tab 2"],
      "expected": "The edited address is used",
      "actual": "The order uses the old address with no warning",
      "evidence": [{ "type": "screenshot", "path": "evidence/impatient-repeat-buyer-1/F1-confirmation.png" }],
      "persona_impact": "A repeat buyer who uses two tabs gets the parcel sent to the wrong place."
    }
  ],
  "coverage": ["checkout", "saved addresses"],
  "notes": "Couldn't reach payment because the test card was declined twice."
}
```

| Object | Required | Optional |
|---|---|---|
| top level | `session`, `findings` (a list, may be empty) | `coverage` (list of strings), `notes` |
| `session` | `id`, `stopped_because` | |
| finding, `kind: defect` | `id`, `kind`, `title`, `where`, `steps`, `expected`, `actual`, `evidence` | `persona_impact` |
| finding, `kind: observation` | `id`, `kind`, `title`, `experienced`, `persona_impact` | `where`, `evidence` |
| finding, `kind: requirement-issue` | `id`, `kind`, `title`, `issue_type`, and either `quote` + `locator` or `gap: true` + `missing` | `persona_impact` |

| Field | Allowed values |
|---|---|
| `stopped_because` | `time-box`, `charter-complete`, `blocked` |
| `kind` | `defect`, `observation`, `requirement-issue` |
| `issue_type` | `ambiguity`, `missing-scenario`, `contradiction`, `untestable`, `unmet-need` |
| `evidence[].type` | `screenshot`, `response`, `log`, `quote` |

**Evidence.** A `screenshot`, `response` or `log` item has a `path` to a file in the run directory. A `quote` item has the `text` and its `source`: the page, URL or locator it was copied from. A defect's `evidence` must include at least one item with a `path`; a quote on its own doesn't prove a defect.

Quotes in session files are raw claims and aren't checked against the requirement; the test lead's requirements findings are (FC-7).

## Run File Contract

Written by the test lead to `findings.json`. The provider contract that downstream modules depend on.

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
      }
    ]
  },
  "defects": [
    {
      "id": "D-01",
      "title": "Edited address ignored when the order is submitted from a second tab",
      "severity": "high",
      "description": "…",
      "found_by": ["impatient-repeat-buyer-1-F1"],
      "where": "/checkout/address",
      "steps": ["…"],
      "expected": "…",
      "actual": "…",
      "evidence": [{ "type": "screenshot", "path": "evidence/test-lead/D-01-attempt-2.png" }],
      "verification": { "attempts": 2, "notes": "First attempt passed because the session cookie expired; reproduced on the second." },
      "repro": { "kind": "browser", "path": "repro/D-01.spec.ts", "run_log": "repro/D-01.log" }
    }
  ],
  "observations": [],
  "requirements_findings": [],
  "unconfirmed": [],
  "rejected": []
}
```

Required fields, beyond `id` on every record:

| Record | Required | Optional |
|---|---|---|
| `run` | `id`, `date`, `mode`, `target.type`, `target.ref`, `isolated`, `inputs`, `test_lead.model`, `sessions` | `context`, `test_lead.total_tokens`, `test_lead.duration_ms` |
| `run.sessions[]` | `id`, `persona` (null for a baseline), `charter`, `time_box_minutes` or `request_limit`, `model`, `status`, and `failure` when `status` is `failed` | `total_tokens`, `duration_ms`, `persona_validated` |
| defect | `title`, `severity`, `description`, `found_by`, `where`, `steps`, `expected`, `actual`, `evidence`, `verification.attempts`, and either `repro` (`kind`, `path`, `run_log`) or `repro_not_possible` | `verification.notes`, `part` |
| observation | `title`, `found_by`, `experienced`, `why_it_matters`, and `where` in exploratory mode | `evidence`, `part` |
| requirements finding | `title`, `issue_type`, `found_by`, `question` or `suggested_scenarios`, and either `quote` + `locator` or `gap: true` + `missing` | `r2t_refs`, `suggested_acceptance_criteria`, `part` |
| unconfirmed | `title`, `found_by`, `tried` (at least one entry) | `notes`, `part` |
| rejected | `title`, `found_by`, `reason`, `basis` (at least one evidence item) | `part` |

`found_by`, `steps`, `tried`, `suggested_scenarios`, `suggested_acceptance_criteria` and `r2t_refs` are lists of strings. `part` is a string.

| Field | Allowed values |
|---|---|
| `run.mode` | `exploratory`, `requirements` |
| `target.type` | `browser`, `api`, `requirement` |
| `sessions[].status` | `completed`, `failed` |
| `severity` | `high`, `medium`, `low` |
| `issue_type`, `evidence[].type` | as in the session findings contract |

Field meanings:

- **`run.isolated`** is false when sessions couldn't run in separate contexts (for example on a host without subagents). The report says so at the top.
- **`sessions[].status`** is `failed` when a session crashed or didn't return a usable findings file. `failure` says what happened. A failed session's file, if any, is not read, and its findings are not accounted for; the report lists the session as failed so the reader knows that part of the plan wasn't covered.
- **`sessions[].persona_validated`** is false when the persona has no valid evals (see `persona-template`). It defaults to true. The report marks such a session as run by an unvalidated persona.
- **`time_box_minutes`** or **`request_limit`** is the limit the session was given. API sessions are limited by requests, because those are what the target's owner agrees to.
- **`model`** is the model id as the host reports it. If the host only gives an alias, record the alias.
- **`total_tokens` and `duration_ms`** are best effort. Authoritative cost and time for model comparison come from the eval harness, which measures each run from outside.
- **`severity`**: `high` blocks a core task, loses or corrupts data, or exposes data or access. `medium` means a core task works only with a workaround, or a non-core task fails. `low` is cosmetic or a minor inconvenience with no data impact.
- **`found_by`** lists raw finding ids. Two sessions that found the same thing are merged into one record. A defect or an observation may instead list `"test-lead"` when the test lead found it while verifying something else; no other record type may.
- **`part`** says which claim of a raw finding this record covers. It is required, and must differ between records, whenever one raw finding is split across several records, because SPEC-testzilla.md has the test lead check each claim in a finding on its own.
- **`repro`** points to the reproduction code and the log of running it against the defect. `kind` is the name of the adapter that runs it. It isn't a fixed list, so new adapters don't change this contract. What the log must show is defined by that adapter's spec (see [Scope](#scope)).
- **`repro_not_possible`** replaces `repro` when the adapter can't automate the defect (for example a timing-dependent race). It holds the reason. These defects are labelled "confirmed manually" and counted separately in the report, and each raises a warning, so overuse is visible.
- **`rejected.basis`** is the evidence that the behaviour is correct, such as a screenshot of the page text or a quote with its source, so rejecting a finding takes proof, as confirming one does.
- **Personas on a record** are not stored. The report derives them from the sessions in `found_by`, which handles merged findings and baselines.
- **`r2t_refs`** point to `R-`, `Q-` or `S-` ids in the `requirements-to-tests` analysis. A `Q-` id means that question. `requirements-to-tests` gaps have no ids, so a gap is referenced through its `question_id` when it has one; otherwise `r2t_refs` is left out.
- **`inputs.requirement_source`** is the `source.md` that `requirements-to-tests` extracted, which has one `[locator] text` line per block. `inputs.requirements_analysis` is its `analysis.json`. Both paths are relative to the run directory, or absolute.

**Compatibility.** Readers ignore fields they don't know, so adding a field or a record list is a compatible change. Removing or renaming a field, or adding a value to one of the fixed lists above, is a breaking change.

### Validation rules

The script checks every rule below and reports all violations, each with its rule id and JSON path. It never raises on bad input: an unreadable file or wrong type is reported as an issue like any other. Errors block the build. Warnings are printed and listed at the end of the report, but don't block it.

| Id | Level | Rule |
|---|---|---|
| FC-0 | error | `findings.json` and each file named in `run.inputs` exist. They, and each completed session's file, can be read; the JSON files parse; every field has the expected type. A completed session with no file at all is FC-3. |
| FC-1 | error | Every required field in the tables above is present and not blank, every evidence item has the fields its type needs (see Evidence), and every field with a fixed list has an allowed value. |
| FC-2 | error | Ids are unique within the run and follow the formats in [Ids](#ids). `run.date` matches the date in `run.id`. No session's `persona` is `baseline` or `test-lead`. |
| FC-3 | error | Each completed session has a file named after its id, whose `session.id` matches. `sessions/` holds no file for a session missing from `run.sessions`. A session id starts with its persona name, or with `baseline` when `persona` is null. Every raw finding id is its session id followed by `-F` and a number. |
| FC-4 | error | Every raw finding from a completed session appears in at least one `found_by`. Every `found_by` id is such a raw finding, or `"test-lead"` on a defect or an observation. A raw finding in more than one record has a distinct `part` on each. |
| FC-5 | error | Every evidence, `basis`, `repro.path` and `repro.run_log` path resolves inside the run directory, after following symlinks and `..`, and exists. Session evidence is inside `evidence/<its session id>/`; run file evidence and `basis` inside `evidence/test-lead/`; repro files inside `repro/`. |
| FC-6 | error | Every defect, raw or confirmed, has at least one evidence item with a `path`. Every confirmed defect also has `verification.attempts` ≥ 1, and either a `repro` or a `repro_not_possible` reason, not both. |
| FC-7 | error | In `requirements` mode, `requirement_source` and `requirements_analysis` are both given. Every requirements finding's `quote` appears within a single line of the requirement source that carries its `locator` (ignoring differences in whitespace). Every `r2t_refs` id exists in the analysis. |
| FC-8 | error | `mode` is `requirements` exactly when `target.type` is `requirement`. Defects appear only in `exploratory` mode, and requirements findings only in `requirements` mode. |
| FC-9 | warning | A defect uses `repro_not_possible`; a defect was reproduced on its first attempt with no `verification.notes`; a raw `defect` became an observation; a session failed; a session ran an unvalidated persona; a session found nothing and stopped because it was `blocked`; or the run directory has no `.gitignore`. |

A requirements finding with `gap: true` can't be checked against the source, because it describes something that isn't there. The test lead's `missing` text is what a reader judges.

### Untrusted text in the report

Session text (titles, steps, quotes, notes, reasons) is data written by agents that read the target, so the renderer treats it that way:

- Free text is escaped so it can't create links, images, HTML or headings. Table cells also escape `|` and line breaks.
- Quotes and `actual` values are rendered in code blocks whose fence is longer than the longest run of backticks in the text.
- URLs and paths from the target (`target.ref`, `where`, quote sources) are rendered as code, so they don't become clickable links.
- Links point only at files inside the run directory, with paths percent-encoded.

## Report

`report.md` uses this order, so the most actionable content comes first:

1. Summary: target, mode, `run.date`, sessions run and failed, a count for each category (with manually confirmed defects counted separately), and a warning at the top if `run.isolated` is false.
2. Confirmed defects, high to low severity. Each shows its `found_by` ids and personas, steps, expected and actual, evidence links, and the repro file (or why there's no repro).
3. Requirements findings (requirements mode): questions for the team first, then suggested scenarios and acceptance criteria.
4. Observations, grouped by persona; an observation found by several personas is listed under each, and the test lead's own come last.
5. Unconfirmed findings, with what was tried.
6. Rejected findings: title, `found_by` ids, reason and basis, so readers can check the test lead's judgement.
7. Sessions: persona (marked if unvalidated), charter, model, status, tokens, duration, why it stopped, and what it covered.
8. Build warnings, if any.

## How the Eval Harness Uses This

- **Detection and false positive rates** come from matching the run's records to the seeded target's answer key. The harness's grader does the matching with evidence, as in skill-creator. It matches confirmed defects for seeded defects, observations for seeded usability issues, and requirements findings for planted ambiguities, gaps and contradictions. The test lead never sees the answer key, so the contract has no seeded-issue field. A confirmed record that matches nothing, and that the grader can't show is real, counts as a false positive.
- **`rejected` and `unconfirmed`** show what the test lead filtered out. A seeded issue that a session found but the test lead rejected or left unconfirmed counts as a missed detection.
- **Reproduction reliability** uses `repro.kind` and `repro.path` to re-run each repro through its adapter. The protocol is the adapters'.
- **Persona distinctiveness and behavioural evals** use the host's transcripts of each session, which the harness captures. The contract doesn't carry transcripts.
- **Model comparison** uses the harness's own measurements, with the `model` fields here identifying which model ran each session and the test lead.

## Implementation Shape

- `testzilla/scripts/findings.py`: Python 3.10+, standard library only. Pure functions `validate_session(data, session_id)`, `validate_run(run, run_dir)` and `render_report(run, sessions)`, plus a CLI. Like `requirements-to-tests/scripts/build_outputs.py`, validation returns issues rather than raising and separates errors from warnings. Unlike it, there's no workbook, so no third-party dependency.
- `testzilla/references/findings-schema.md`: the run file contract for the test lead. Loaded before writing `findings.json` in a run, or when the build reports an error.
- `testzilla/references/session-findings.md`: the session findings contract for session agents. Loaded at the start of every session.

## Commands

```text
python3 testzilla/scripts/findings.py check-session <run-dir>/sessions/<session-id>.json
python3 testzilla/scripts/findings.py build <run-dir>
python3 -m pytest testzilla/tests/test_findings.py
```

Run from the repository root. Both commands print one line per issue, as `<level> <rule> <path>: <message>`, and exit non-zero if any issue is an error.

- `check-session` checks one session file on its own: it parses, has its required fields and allowed values, and its ids match its file name. The test lead runs it as each session returns; if it fails, the test lead asks the session to fix its file once, and records it as `failed` if it still isn't right. Session agents don't run the script.
- `build` runs every rule on the run file and the completed sessions' files, then writes `report.md` to a temporary file and renames it into place, so a crash can't leave a partial report.

## Code Style

```python
@dataclass(frozen=True)
class Issue:
    """One contract violation: the rule broken, where, and whether it blocks the build."""

    rule: str  # "FC-4"
    path: str  # "defects[0].found_by[1]"
    message: str
    level: str  # "error" or "warning"


def validate_run(run: dict, run_dir: Path) -> list[Issue]:
    """Check a run file and its session files against the contract.

    Returns every violation found. The run is valid if no issue has level "error".
    """
```

## Testing Strategy

- **Unit (pytest):** one test per rule (FC-0 to FC-9), each with a minimal fixture that breaks only that rule, asserting its rule id and path. Named cases: a quote that appears under a different locator (FC-7); `buyer-10-F1` inside `buyer-1`'s file (FC-3); a path that leaves the run directory through `..` or a symlink (FC-5); a defect whose only evidence is a quote (FC-6).
- **Failed sessions:** a run with one failed session and no file for it builds, lists the session as failed, and raises a warning.
- **Rendering:** a complete valid fixture run in `tests/fixtures/` rendered and compared against an approved `report.md`. A hostile-text fixture puts links, bare URLs, images, HTML, `|`, triple backticks and `)` in every free-text field and path, and asserts none of it renders as markup or a link.
- **CLI:** in a temporary directory, `build` writes `report.md` and exits 0 for the valid fixture. For each invalid fixture, including malformed JSON, it exits non-zero and leaves no `report.md`, including when one existed before.
- **Prompt files:** both reference files go through the [Prompt design](SPEC-testzilla.md#prompt-design) review. They describe formats and hold no critical rules (PE-1); those live in the skills that load them, whose evals check them.

## Boundaries

- **Always:** Report every violation in one pass. Write only `report.md`, and only inside the run directory. Read only the run directory and the files named in `run.inputs`.
- **Ask first:** Any breaking change to the contract once another module consumes it. Adding a third-party dependency.
- **Never:** Edit `findings.json` or session files. Execute repro files or anything else from the run directory. Make network calls. Embed evidence in the report instead of linking to it. Render session text as markup.

## Success Criteria

1. Every rule has a fixture test, and all tests pass.
2. The valid fixture renders to the approved `report.md`, and the hostile-text fixture renders with no live links, images or HTML.
3. Removing one raw finding from every `found_by` in the fixture makes `build` fail with FC-4, naming that finding, and leaves no `report.md`.
4. A run with a failed session still builds and shows that session as failed.
5. Both reference files pass the prompt design review with no rule broken that affects behaviour.

## Resolved Decisions

- Outputs are `report.md` and `findings.json`; no workbook.
- Findings the test lead shows are not defects are kept as `rejected`, with the reason and evidence for it. The false positive rate is measured by the eval harness on confirmed records, not from `rejected`.
- Confirmed defects carry `high`, `medium` or `low` severity, defined above.
- The script is Python standard library only, and never executes anything from the run directory.
- Reports live in `.testzilla/runs/` in the user's working directory, and every run directory is git-ignored by its own `.gitignore`.
- The repro protocol belongs to the adapter specs, and carry-forward to the `requirements-mode` spec (see [Scope](#scope)).
- This spec had three fresh-context review cycles. Remaining contradictions are expected to surface when the one-test-per-rule suite is written first.

## Trade-offs Accepted

- **Records are self-reported by the test lead.** The contract catches mistakes, such as a lost finding or a missing repro, but not deliberate forgery or lazy triage: a test lead can still file many findings under one unconfirmed record. The report shows every `found_by` list, so a reader can see it. The eval harness gives independent proof on seeded targets only. Closing this for real runs is on the roadmap as `independent-verification` in [CAPABILITY-MAP.md](CAPABILITY-MAP.md#deferred-to-v2): a second model provider, or a harness that runs the repros itself.
- **Session isolation is by instruction.** Sessions are only told their own paths; the host may still let them read the whole run directory.
- **Usage figures in the run file are best effort.** Model comparison relies on the eval harness's own measurements.
- **A failed session's partial findings are dropped.** The session is reported as failed and can be re-run.

## Open Questions

None blocking.

- **Should `check-session` also check a session's evidence paths (FC-5)?** Today a bad evidence path in a session file passes `check-session` and only fails `build`, and the test lead may not edit session files. `findings-schema.md` says to ask the session to fix it once, then record it as `failed`. Checking paths in `check-session` would catch it as each session returns, but changes what the command accepts, so it waits for the owner's decision.
- **Should negative `time_box_minutes`, `total_tokens` and `duration_ms` be rejected?** They are accepted today, and the contract doesn't say.

Accepted after the hardening reviews on 2026-11-10: a symlinked `sessions/` or `evidence/` folder that points elsewhere inside the run gets a misleading FC-3 or FC-5 message, though nothing outside the run is read. If the run directory itself is swapped for a symlink while `build` runs, the report follows it, which needs a hostile process on the same machine.
