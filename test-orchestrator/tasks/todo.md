# Task List: findings-contract and persona-template

Plan: [plan.md](plan.md) · Specs: [SPEC-findings-contract.md](../SPEC-findings-contract.md), [SPEC-persona-template.md](../SPEC-persona-template.md)

All paths are relative to `test-orchestrator/`. Every task follows test-driven development: write the failing tests named in its acceptance criteria first. Run tests with `python3 -m pytest tests/`.

## Phase 1: findings-contract, validation

## Task 1: `check-session` validates one session findings file

**Description:** Start `findings.py` with the session findings contract, the smaller of the two layers. This also sets up the test folder, the `Issue` type and the CLI's exit codes that every later task builds on.

**Acceptance criteria:**
- [x] `validate_session(data, session_id)` returns an issue, with rule id and JSON path, for each missing required field, wrong type and value outside a fixed list, for all three finding kinds
- [x] A defect whose only evidence is a quote, a quote with no `source`, and a finding id that isn't `<session id>-F<n>` are each reported
- [x] `check-session <file>` prints every issue and exits non-zero; on a valid file it exits 0; on a file that isn't JSON it reports an issue instead of raising

**Verification:**
- [x] Tests pass: `python3 -m pytest tests/test_findings.py`
- [x] Manual: run `check-session` on a hand-written valid file and on one with two faults; both faults are listed

**Dependencies:** None
**Files likely touched:** `skills/orchestrator/scripts/findings.py`, `tests/test_findings.py`, `tests/conftest.py`, `requirements-dev.txt`
**Estimated scope:** Medium

## Task 2: `build` validates the run file's shape and ids, and writes a summary report

**Description:** Add the run file layer end to end in its thinnest form: read a run directory, check shape and ids, and write a report holding the summary and the sessions table. Later tasks add rules and report sections to this path.

**Acceptance criteria:**
- [x] FC-0, FC-1, FC-2 and FC-8 are each tested with a fixture that breaks only that rule: unreadable or malformed files, missing fields and bad values, id formats and uniqueness, `run.date` against `run.id`, reserved persona names, mode against target type and record type
- [x] `build <run-dir>` on a valid fixture writes `report.md` with the summary (target, mode, date, counts, the not-isolated warning) and the sessions section, and exits 0
- [x] On any error, `build` lists every issue, exits non-zero and leaves no `report.md`, including when one existed before; the report is written to a temporary file and renamed

**Verification:**
- [x] Tests pass: `python3 -m pytest tests/test_findings.py`
- [x] Manual: `build` a fixture run directory and read the report

**Dependencies:** Task 1
**Files likely touched:** `skills/orchestrator/scripts/findings.py`, `tests/test_findings.py`, `tests/conftest.py`
**Estimated scope:** Medium

## Task 3: Every raw finding is accounted for, and failed sessions are recorded

**Description:** Add the rules that stop a finding disappearing between a session and the report, and let a run with a crashed session still be reported.

**Acceptance criteria:**
- [x] FC-3 is tested: a completed session with no file, a file with no session entry, a `session.id` that doesn't match its file name, a session id that doesn't start with its persona, and `buyer-10-F1` inside `buyer-1`'s file
- [x] FC-4 is tested: a raw finding in no `found_by`, an unknown `found_by` id, `"test-lead"` on a non-defect, and a raw finding split across two records without distinct `part` values
- [x] A run with one failed session and no file for it builds, shows that session as failed, and doesn't require its findings to be accounted for

**Verification:**
- [x] Tests pass: `python3 -m pytest tests/test_findings.py`
- [x] Success criteria 3 and 4 of the spec hold on the fixture

**Dependencies:** Task 2
**Files likely touched:** `skills/orchestrator/scripts/findings.py`, `tests/test_findings.py`
**Estimated scope:** Small

## Checkpoint: a run can be validated

- [x] All tests pass
- [x] `build` on the valid fixture writes a report; removing a `found_by` reference fails with FC-4 and leaves no report
- [x] Review with the user before continuing

## Phase 2: findings-contract, evidence and report

## Task 4: Evidence, paths and confirmed defects

**Description:** Check that everything a record points to exists inside the run directory, that confirmed defects carry proof, and render the confirmed defects section.

**Acceptance criteria:**
- [x] FC-5 is tested: a missing file, a path that leaves the run directory through `..` and through a symlink, session evidence outside its own folder, and run file evidence outside `evidence/test-lead/`
- [x] FC-6 is tested: a defect with no file evidence, zero verification attempts, and neither `repro` nor `repro_not_possible`
- [x] The report lists confirmed defects from high to low severity with `found_by` ids and personas, steps, expected and actual, evidence links and the repro file; defects with `repro_not_possible` are labelled "confirmed manually" and counted separately in the summary

**Verification:**
- [x] Tests pass: `python3 -m pytest tests/test_findings.py`
- [x] Manual: read the defects section of the fixture's report

**Dependencies:** Task 3
**Files likely touched:** `skills/orchestrator/scripts/findings.py`, `tests/test_findings.py`, `tests/conftest.py`
**Estimated scope:** Medium

## Task 5: Requirements mode

**Description:** Check requirements findings against the `requirements-to-tests` outputs they quote, and render the requirements findings section.

**Acceptance criteria:**
- [x] FC-7 is tested: a missing input in requirements mode, a quote that isn't in the source, a quote that appears under a different locator, a quote that differs only in whitespace (passes), and an `r2t_refs` id that isn't in the analysis
- [x] A finding with `gap: true` and `missing` passes without a quote
- [x] The report shows questions for the team first, then suggested scenarios and acceptance criteria

**Verification:**
- [x] Tests pass: `python3 -m pytest tests/test_findings.py`
- [x] The source fixture uses real `[locator] text` lines as written by `requirements-to-tests/scripts/extract.py`

**Dependencies:** Task 4
**Files likely touched:** `skills/orchestrator/scripts/findings.py`, `tests/test_findings.py`, `tests/conftest.py`
**Estimated scope:** Small

## Task 6: Remaining report sections and warnings

**Description:** Finish the report (observations, unconfirmed, rejected, build warnings) and add the warning rule, then pin the whole layout with one approved report.

**Acceptance criteria:**
- [x] Observations are grouped by persona, derived from `found_by`; one found by two personas appears under each, and one from a baseline session under "baseline"
- [x] Each FC-9 warning has a test, is printed, appears at the end of the report and doesn't change the exit code
- [x] A complete valid fixture run renders to an approved `tests/fixtures/report.md`, with sections in the spec's order

**Verification:**
- [x] Tests pass: `python3 -m pytest tests/test_findings.py`
- [ ] Manual: the user reads the approved report once, since it is what every user of the skill will see

**Dependencies:** Task 5
**Files likely touched:** `skills/orchestrator/scripts/findings.py`, `tests/test_findings.py`, `tests/fixtures/report.md`
**Estimated scope:** Medium

## Task 7: Untrusted text can't become markup

**Description:** Make the renderer treat session text as data, as PE-5 requires, and prove it with a hostile fixture.

**Acceptance criteria:**
- [x] A fixture puts links, bare URLs, images, HTML, `|`, line breaks, triple backticks and `)` in every free-text field and path
- [x] The rendered report has no live link, image or HTML from that text; tables keep their shape; code fences are longer than any run of backticks inside them; target URLs and paths are shown as code
- [x] Links in the report point only at files inside the run directory, with paths percent-encoded

**Verification:**
- [x] Tests pass: `python3 -m pytest tests/test_findings.py`
- [x] Manual: open the hostile fixture's report in a Markdown preview and check nothing is clickable except evidence links

**Dependencies:** Task 6
**Files likely touched:** `skills/orchestrator/scripts/findings.py`, `tests/test_findings.py`
**Estimated scope:** Small

## Task 8: Reference files for the test lead and for session agents

**Description:** Write the two reference files agents load to produce valid records, following the prompt design rules in SPEC.md.

**Acceptance criteria:**
- [x] `findings-schema.md` gives the run file contract and `session-findings.md` the session findings contract, each self-contained (PD-4) and opening with when to load it
- [x] A test checks that each JSON example in the two files passes `validate_session` or the run file's shape rules, so the references can't drift from the script
- [ ] Both files pass a review against the prompt design rules, using the `rules-audit` skill, with no finding that affects behaviour left open

**Verification:**
- [x] Tests pass: `python3 -m pytest tests/`
- [ ] The audit report is shown to the user

**Dependencies:** Task 3 (the examples need the shape rules). Can run alongside Tasks 4 to 7
**Files likely touched:** `skills/orchestrator/references/findings-schema.md`, `skills/exploratory-session/references/session-findings.md`, `tests/test_findings.py`
**Estimated scope:** Small

## Checkpoint: findings-contract complete

- [ ] All tests pass, with one or more per rule FC-0 to FC-9
- [ ] The five success criteria in SPEC-findings-contract.md are met
- [ ] Review with the user before continuing

## Phase 3: persona-template

## Task 9: Check that the host accepts a persona with `targets`

**Description:** Test the assumption the persona design rests on before building on it. Write the template persona by hand, put it in a scratch project's `.claude/agents/`, and run it as a Claude Code subagent.

**Acceptance criteria:**
- [x] A persona file with `name`, `description`, `targets` and the five body sections loads as a subagent and answers a short prompt in character
- [x] The result and the Claude Code version are recorded under Resolved Decisions in SPEC-persona-template.md
- [x] If the host refuses or drops the persona, stop: the `targets` decision goes back to the user before any other persona task starts

**Verification:**
- [x] Manual check, with the command and output shown to the user

**Dependencies:** None
**Files likely touched:** `SPEC-persona-template.md`
**Estimated scope:** XS

## Task 10: `lint` checks frontmatter and names

**Description:** Start `personas.py` with the rules on a persona file's frontmatter, read with PyYAML.

**Acceptance criteria:**
- [x] PT-1 to PT-4 are tested, including the YAML surprises in the spec: `name: on`, `name: null`, `description: 123`, a bare date and `model: 4.5` fail their field's rule with a "must be text" message; an unclosed frontmatter and `description: Use for these sites:` fail PT-1 with a line number; quoted and multi-line descriptions pass
- [x] Names `buyer-2`, `-x`, `x--y`, `baseline` and a 41-character name fail PT-2; a name that doesn't match the file name fails PT-2
- [x] When PT-1 fails, no PT-2 to PT-4 issue is reported; if PyYAML isn't installed, the script prints `pip install pyyaml` and exits non-zero

**Verification:**
- [x] Tests pass: `python3 -m pytest tests/test_personas.py`

**Dependencies:** Task 9
**Files likely touched:** `skills/orchestrator/scripts/personas.py`, `tests/test_personas.py`, `requirements-dev.txt`
**Estimated scope:** Medium

## Task 11: `lint` checks the body

**Description:** Add the body structure rule and its two warnings.

**Acceptance criteria:**
- [x] PT-5 is tested: a missing, extra, misordered or empty section; `## Rules:` reported as a wrong name; no opening paragraph; an Output Format section that doesn't name `exploratory-session`
- [x] A heading inside a backtick fence or a tilde fence is not counted, `#hashtag` is not a heading, and a section holding only an H3 has content
- [x] PT-10 (body over 150 lines) and PT-11 (code block in Output Format) are warnings and don't change the exit code

**Verification:**
- [x] Tests pass: `python3 -m pytest tests/test_personas.py`

**Dependencies:** Task 10
**Files likely touched:** `skills/orchestrator/scripts/personas.py`, `tests/test_personas.py`
**Estimated scope:** Small

## Task 12: `lint` checks the evals file

**Description:** Add the rules on a persona's evals file.

**Acceptance criteria:**
- [x] PT-6 and PT-7 are tested: a missing or malformed evals file, a `persona` that doesn't match, missing fields, `"should_select": "false"` as text, an id of `../x`, duplicate ids, and too few cases of each kind
- [x] A `target.type` of `cli` is PT-7 and not PT-8; a valid type outside the persona's `targets` is PT-8; a listed target type with no selection case is the PT-12 warning
- [x] A persona with no evals file reports PT-6 only

**Verification:**
- [x] Tests pass: `python3 -m pytest tests/test_personas.py`

**Dependencies:** Task 11
**Files likely touched:** `skills/orchestrator/scripts/personas.py`, `tests/test_personas.py`
**Estimated scope:** Small

## Task 13: `lint` checks folders and prints results

**Description:** Make `lint` work on whole folders, with the folder-level rules and both output formats.

**Acceptance criteria:**
- [ ] PT-0 is tested: a folder that doesn't exist, a file that isn't UTF-8, and folders with no personas
- [ ] PT-9 is tested: the same name in two folders is an error; the same folder given twice, or through a symlink, is not. PT-13 (orphan evals file) and PT-14 (a `.md` that isn't a persona) are warnings, and `README.md` is ignored
- [ ] `lint` prints one line per issue as `<level> <rule> <path>: <message>`, prints JSON with `--json`, and exits non-zero only when there is an error

**Verification:**
- [ ] Tests pass: `python3 -m pytest tests/test_personas.py`
- [ ] Manual: run `lint` on a fixture folder with three faults and read the output

**Dependencies:** Task 12
**Files likely touched:** `skills/orchestrator/scripts/personas.py`, `tests/test_personas.py`
**Estimated scope:** Small

## Checkpoint: a persona can be linted

- [ ] All tests pass
- [ ] Review with the user before continuing

## Task 14: `list` gives the test lead its summary

**Description:** Add the command the orchestrator runs to choose personas without loading their files.

**Acceptance criteria:**
- [ ] On a folder with one valid persona, one broken one and one without evals, `list` prints JSON with the first and third under `personas` (the third with `"evals": "missing"`), the second under `skipped` with its issues, and exits 0
- [ ] A folder that doesn't exist, or two personas with the same name, makes `list` print the error and no summary, and exit non-zero
- [ ] `--skip-evals` marks every persona `not-checked` and works on a folder with no `evals/`; paths are absolute; `model` and `tools` are null when not set

**Verification:**
- [ ] Tests pass: `python3 -m pytest tests/test_personas.py`
- [ ] Manual: pipe `list` output through `python3 -m json.tool`

**Dependencies:** Task 13
**Files likely touched:** `skills/orchestrator/scripts/personas.py`, `tests/test_personas.py`
**Estimated scope:** Small

## Task 15: Template folder, and the README example stays valid

**Description:** Ship the starting point authors copy, and tie the README's example to the linter so the two can't drift apart.

**Acceptance criteria:**
- [ ] `skills/orchestrator/assets/persona-template/` holds `example-persona.md` and `evals/example-persona.json`, and passes `lint` with no errors or warnings
- [ ] A test reads the example persona out of README.md and passes it through `lint_persona_text`
- [ ] The template persona passes a review against the prompt design rules, using the `rules-audit` skill

**Verification:**
- [ ] Tests pass: `python3 -m pytest tests/`
- [ ] `python3 skills/orchestrator/scripts/personas.py lint skills/orchestrator/assets/persona-template/` exits 0

**Dependencies:** Task 14
**Files likely touched:** `skills/orchestrator/assets/persona-template/example-persona.md`, `skills/orchestrator/assets/persona-template/evals/example-persona.json`, `tests/test_personas.py`
**Estimated scope:** Small

## Checkpoint: persona-template complete

- [ ] All tests pass, with one or more per rule PT-0 to PT-14
- [ ] The five success criteria in SPEC-persona-template.md are met
- [ ] Review with the user
