# Implementation Plan: findings-contract and persona-template (Exploratory Test Session Orchestrator)

Specs: [SPEC-findings-contract.md](../SPEC-findings-contract.md), [SPEC-persona-template.md](../SPEC-persona-template.md), [SPEC.md](../SPEC.md) · Map: [CAPABILITY-MAP.md](../CAPABILITY-MAP.md)

Tasks are in [todo.md](todo.md). The repo root's `tasks/` folder holds a different plan (Testzilla's `change-scope`), so this plan lives in `test-orchestrator/tasks/`.

## Overview

Build the two modules nothing else depends on and everything else needs: the findings contract (`findings.py`, which validates a run and renders its report) and the persona template (`personas.py`, which lints personas and lists them for the test lead). Each is one Python script with tests, plus the reference or template files that go with it. Work is sliced by behaviour a user can run: each task ends with a command that does one more thing, with tests written first.

## Architecture Decisions

- **Two standalone scripts.** `findings.py` and `personas.py` are each run by path and don't import each other. Both define the same small `Issue` dataclass. A shared module would save about ten lines and make each script depend on its location.
- **Pure core, thin CLI.** Validation and rendering are pure functions that take data and return issues or text. The CLI does the file reading, writing and exit codes. Tests call the functions directly and use the CLI only for exit codes and files written.
- **Fixtures are built in the tests.** Each test starts from one valid run (or persona) built by a helper in a temporary directory and breaks one thing, as `requirements-to-tests` does with its example analysis. Only the approved `report.md` and the template persona folder are files on disk.
- **Tests first, one per rule.** The specs' rule ids (FC-0 to FC-9, PT-0 to PT-14) are the test list. The review cycles left the remaining contradictions to be found here, so a rule that can't be tested as written goes back to the spec before any code is written for it.
- **Dependencies.** `findings.py` uses the standard library only. `personas.py` needs PyYAML. Tests need pytest. `test-orchestrator/requirements-dev.txt` lists both.
- **Riskiest assumption first.** The persona design relies on the host ignoring the `targets` field. Task 9 checks that before any linter code is written.

## Dependency Graph

```
findings-contract                          persona-template

Task 1 (check-session)                     Task 9 (does the host accept `targets`?)
    └── Task 2 (build: shape, ids,             └── Task 10 (lint: frontmatter and names)
        summary report)                             └── Task 11 (lint: body)
        └── Task 3 (accounting,                         └── Task 12 (lint: evals)
            failed sessions)                                └── Task 13 (lint: folders, output)
            ├── Task 4 (evidence, defects)                      └── Task 14 (list)
            │     └── Task 5 (requirements mode)                    └── Task 15 (template folder,
            │           └── Task 6 (rest of report,                     README example)
            │               warnings)
            │                 └── Task 7 (untrusted text)
            └────────────────────── Task 8 (reference files)
```

The two tracks share nothing and can be built in either order, or in parallel.

## Task List

### Phase 1: findings-contract, validation
- [x] Task 1: `check-session` validates one session findings file
- [x] Task 2: `build` validates the run file's shape and ids, and writes a summary report
- [x] Task 3: Every raw finding is accounted for, and failed sessions are recorded

### Checkpoint: a run can be validated
- [x] All tests pass
- [x] `build` on the valid fixture writes a report; removing a `found_by` reference fails with FC-4 and leaves no report
- [x] Review with the user

### Phase 2: findings-contract, evidence and report
- [x] Task 4: Evidence, paths and confirmed defects
- [x] Task 5: Requirements mode
- [x] Task 6: Remaining report sections and warnings
- [x] Task 7: Untrusted text can't become markup
- [ ] Task 8: Reference files for the test lead and for session agents

### Checkpoint: findings-contract complete
- [ ] All tests pass, one or more per rule FC-0 to FC-9
- [ ] The five success criteria in SPEC-findings-contract.md are met
- [ ] Review with the user

### Phase 3: persona-template
- [x] Task 9: Check that the host accepts a persona with `targets`
- [x] Task 10: `lint` checks frontmatter and names
- [x] Task 11: `lint` checks the body
- [x] Task 12: `lint` checks the evals file
- [x] Task 13: `lint` checks folders and prints results

### Checkpoint: a persona can be linted
- [ ] All tests pass
- [ ] Review with the user

- [x] Task 14: `list` gives the test lead its summary
- [x] Task 15: Template folder, and the README example stays valid

### Checkpoint: persona-template complete
- [ ] All tests pass, one or more per rule PT-0 to PT-14
- [ ] The five success criteria in SPEC-persona-template.md are met
- [ ] Review with the user

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| A host refuses or mishandles the extra `targets` field | High: the persona design is reopened | Task 9 checks it first, before any persona code |
| A rule can't be tested as the spec words it | Medium | Stop, fix the spec, then write the test. Don't bend the test to fit |
| The approved `report.md` fixture makes every wording change a test failure | Low | One approved file only; other rendering tests assert on specific lines |
| Symlink tests behave differently on Windows | Low | Skip those tests where symlinks can't be created, and say so in the test |
| The folder name `skills/orchestrator/` changes when the `orchestrator` spec is written | Low | Paths appear in one constant per test file and in the two specs' Commands sections |

## Open Questions

- **CI.** This repo has no CI workflow, so tests run locally only. Adding one is outside these two specs. Should it be a task here, or wait until the plugin's own scaffolding is planned?
- **Installing PyYAML for development.** Done for Task 10: `test-orchestrator/.venv`, git-ignored at the repo root. Run tests with `.venv/bin/python -m pytest tests/`.
- **Should `check-session` also check a session's evidence paths (FC-5)?** Found by the Task 8 audit. Today a bad evidence path in a session file passes `check-session` and only fails `build`, and the test lead may not edit session files. `findings-schema.md` now says to record such a session as `failed`, which the contract already allows. Checking paths in `check-session` would catch it as each session returns. That changes what `check-session` accepts and one existing test, so it waits for the owner's decision.
- **Handed over from the Task 8 audit**, for the specs that own them:
  - `orchestrator` and `exploratory-session`: the references state three behaviour rules that belong in those skills (PE-4): don't edit session files, the order of `check-session` and `build`, and writing only to the session's own paths. Move them, with reasons, when the skills are written, and use the references' load triggers word for word in the skills' pointers.
  - `requirements-mode`: a one-line meaning for each `issue_type` (some overlap, such as `missing-scenario` and `unmet-need`), and how to record a contradiction between two lines when FC-7 checks a quote against one line.
- **Left open after the hardening reviews (2026-11-10)**, accepted as trade-offs unless the owner wants them fixed:
  - A symlinked `sessions/` or `evidence/` folder that points elsewhere inside the run gets a misleading FC-3 or FC-5 message, because the folder itself isn't resolved. Nothing outside the run is read.
  - If the run directory's own path is swapped for a symlink while `build` runs, the report follows it. Agents create the run directory before any session starts, so this needs a hostile process on the same machine.
  - Negative `time_box_minutes`, `total_tokens` and `duration_ms` are accepted. The contract doesn't say whether they should be.
  - Python 3.10 is supported but untested here: development runs on 3.14. The integer-length limit is now enforced by the scripts, so it no longer depends on the version.
