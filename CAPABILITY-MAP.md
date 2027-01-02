# Capability Map: Testzilla

Approved 2026-11-09 for the exploratory test session orchestrator; merged with the Testzilla code review map (approved 2026-09-15) on 2026-11-12. Module ids are stable — do not rename. This map is the index of which specs exist. The overall design is in [SPEC-testzilla.md](SPEC-testzilla.md).

## v1 scope

Targets: **code** (read-only), **browser** and **API**. Modes: **code review**, **exploratory sessions** and **requirements mode**. Evals include **local persona validation** and **model comparison**.

| Module id | Kind | Responsibility | Depends on | Spec |
|---|---|---|---|---|
| `findings-contract` | reference + script | Shared schema for raw session findings and triaged results (confirmed defect, code finding, observation, requirements finding, unconfirmed, rejected) and failed sessions; script validates findings and renders the consolidated report | — | [SPEC-findings-contract.md](SPEC-findings-contract.md) (built; code target and code findings to add) |
| `persona-template` | reference + script | Persona agent file template, following agent-skills' persona structure (frontmatter, role, Approach, What you care about, Output Format, Rules, Composition), a linter that rejects personas that break the template or have no evals, and the `list` summary the test lead selects from | — | built, then held back until users can add their own personas: the spec, script, tests and template are in git history at `9eb56db`, under `testzilla/` |
| `change-scope` | skill + script | Resolve a code target (working tree, range, branch, PR, whole repo) into a normalized change set with file roles and changed line ranges | — | [SPEC-change-scope.md](SPEC-change-scope.md) (from the code review design; to move to Python) |
| `exploratory-session` | skill | The *how* every persona invokes: shared safety limits, working within a charter and time box, reading code or a requirement or using an adapter, recording raw findings per `findings-contract`. Code and requirement targets first; adapter targets added with the adapters | `findings-contract`, `change-scope`; adapters for their target types | not yet written |
| `code-reviewer` | persona + reference + evals | Read-only review against recognised practice (Clean Code, language idioms and style guides, simplicity) and the team's own conventions when available. Absorbs the code review design's `complexity-review` | `persona-template`, `exploratory-session` | not yet written |
| `sdet` | persona + reference + evals | Read-only review of tests: right level (unit, integration, API, contract, web UI), patterns, coverage of the change, parallel safety and independence. Replaces the code review design's `test-reviewer` and its test automation standards checklist | `persona-template`, `exploratory-session` | not yet written |
| `orchestrator` | command + skill | Test lead, as a fan-out command in the main agent (personas cannot launch personas): take target, type and context (optionally an earlier requirements report); select personas; write charters; launch sessions; triage; independently verify findings; produce the report; for code, offer to apply fixes | all above (each target type needs only its own modules) | not yet written |
| `impact-analysis` | skill | From the code review design: find code that depends on the change and whether tests for it exist, without running anything. Running those tests and measuring coverage waits for v2 | `change-scope` | not yet written |
| `browser-adapter` | adapter | Drive a browser (Playwright by default) for sessions and the test lead; Playwright test template for reproduction code; with `api-adapter`, defines the repro protocol | `findings-contract` | not yet written |
| `api-adapter` | adapter | Call endpoints from a spec or docs for sessions and the test lead; runnable HTTP request / API test template for reproduction code; with `browser-adapter`, defines the repro protocol | `findings-contract` | not yet written |
| `starter-personas` | agents + evals | The browser, API and requirement personas shipped with the repo (technical tester and customer types) and the `docs/personas.md` index, each persona with selection, non-selection and behavioural evals. `code-reviewer` and `sdet` are listed in the same index | `persona-template`, `exploratory-session` | not yet written |
| `requirements-mode` | skill | Run `requirements-to-tests` for the baseline analysis, then run persona sessions against the requirement; verify each finding against the exact wording or gap; output questions, suggested scenarios and acceptance criteria, and observations | `requirements-to-tests` (existing skill), `exploratory-session`, `findings-contract` | not yet written |
| `seeded-targets` | eval fixtures | Small code repositories in three or more ecosystems with planted code and test problems, a small web app and API with documented seeded defects, and a requirement with planted ambiguities, gaps and contradictions | — | not yet written |
| `eval-harness` | script + command | Single command that runs evals several times, with no-persona baselines, in skill-creator's eval formats (as `requirements-to-tests` uses), and produces a scorecard with averages and spread: detection rate, false positive rate, reproduction reliability, persona distinctiveness | `seeded-targets`, `orchestrator` | not yet written |
| `persona-validation` | command | Run the evals for a user's own (possibly private) personas and report pass/fail for selection, non-selection, expected findings and in-character behaviour | `eval-harness`, `persona-template` | not yet written |
| `model-comparison` | command | Run personas and agents across several models; report accuracy, cost and time; recommend the cheapest model that meets a user-set threshold; save the choices as default configuration | `eval-harness` | not yet written |

**Changed on 2027-01-02: API testing comes first.** The first slice is [docs/specs/testzilla-api-testing.md](docs/specs/testzilla-api-testing.md): a whole run against an API, small enough to ship on its own. A trial on a sample API found all 17 of its planted bugs with two personas. In a trial of requirements testing, the existing `requirements-to-tests` skill had already covered nearly everything the personas found, so that mode is dropped for now.

In that slice, the `orchestrator` is `testzilla/SKILL.md`, `exploratory-session` is `testzilla/references/session-brief.md`, `api-adapter` is `testzilla/scripts/api_repro.py` and `repro.py`, and the personas are in `testzilla/personas/`. Next come browser testing, then people's own personas (`persona-template`). Code review and the rest keep the order below.

Original build order, code slice first:

1. `findings-contract` and `persona-template` extended for code, and `change-scope`
2. `exploratory-session` (code and requirement targets)
3. `code-reviewer`, `sdet` (parallel)
4. `orchestrator` (code targets), with the code repositories from `seeded-targets` for its evals
5. `impact-analysis`
6. `browser-adapter`, `api-adapter` (parallel), then `exploratory-session` for their targets
7. `starter-personas`
8. `requirements-mode`, and `orchestrator` for browser, API and requirement targets
9. the rest of `seeded-targets`, then `eval-harness`
10. `persona-validation`, `model-comparison` (parallel)

Personas and skills are built eval-first with `eval-driven-development`, against the seeded code repositories. Until `eval-harness` exists, their evals run with the repository's existing runner (`claude plugin eval`), as the other skills' do.

Every module with prompt files follows [Prompt design](SPEC-testzilla.md#prompt-design), and its spec says which loading layer each file belongs to. Persona agents follow [Persona template](SPEC-testzilla.md#persona-template). `persona-template` defines the `description` that persona selection reads (PD-6), so it must be settled before `orchestrator`.

### Modules from the code review design, and where they went

| Original module | Now |
|---|---|
| `change-scope` | Kept, with its spec. Its scripts move from Node to Python |
| `impact-analysis` | Kept; the parts that run tests or measure coverage wait for v2 |
| `complexity-review` | Folded into `code-reviewer`: "could this be simpler?" is a Clean Code question, and two personas would compete for the same findings |
| `test-reviewer` | Replaced by `sdet` |
| `mutation-tester` | Deferred to v2: it runs the user's tests |
| `review-report` | Dropped: the orchestrator and `findings-contract`'s report do its job |

## Open questions, by the spec that settles them

| Question | Settled in |
|---|---|
| The file format for personas and how testers add them to the repo | `persona-template` (structure settled: agent-skills persona template) |
| How the orchestrator decides which personas suit a given target | `orchestrator` (in v1, from target type and user-supplied context; quality-criteria matching waits for `test-strategy-mode`) |
| Time box and number of sessions per run | `orchestrator` |
| Report format and where it is delivered | `findings-contract` |
| Does verification fit in the merge step? agent-skills' fan-out checklist requires the merge to fit in the main agent's context, but reproducing every candidate defect (especially in a browser) may not. Option: a second fan-out, one fresh verifier agent per candidate defect, separate from the persona that found it so the check stays independent. That would add a `defect-verifier` agent module before `orchestrator`. | `orchestrator` |
| What happens on hosts without subagents (for example Claude.ai)? Sessions can't run in separate contexts there, so session isolation (PD-5) and independent verification are lost. skill-creator handles the same gap by running steps one at a time and saying what is less rigorous. Options: run sessions one after another and mark the report as not isolated, or refuse and say why. | `orchestrator` |
| The repro protocol, handed over from `findings-contract` after three review cycles. What in the run log shows a repro failed on the defect, passed once fixed, or was inconclusive (crashed, couldn't log in, target down)? How does a repro get the target address and credentials without hard-coding them in a file people may commit? How is the log tied to its repro file and defect id, so target output can't fake the result? Does `findings.py` check the log? | `browser-adapter`, `api-adapter` (one shared protocol) |
| Carrying requirements findings forward, handed over from `findings-contract`. Which records does a later run add (additive to the run file)? How does an untested gap keep its question and scenarios across several runs, when each run only reads the one before? How is "the product handles this correctly" recorded, when every record type describes a problem? How are earlier runs referenced without absolute paths? | `requirements-mode` |
| Selection evals need the orchestrator to judge each persona's suitability on its own, before any limit on the number of sessions, and to make that judgement observable. Otherwise adding an unrelated persona can flip another persona's eval. | `orchestrator` |
| Persona evals, handed over from `persona-template`. Where do evals that compare two personas on the same target (contrasting pairs) live? How are selection cases held back when descriptions are tuned? During eval runs, the orchestrator should get a copy of the persona folder without `evals/`, which holds the answer key. How is a behaviour case's `target.ref` resolved, including for private personas? | `eval-harness`, `persona-validation` |
| Can a persona whose `tools` field restricts its tools still load the `exploratory-session` skill? If not, a persona run directly loses the shared safety limits, and `persona-template` needs a lint rule for it. Raised in review of `persona-template`; host behaviour not yet checked. | `exploratory-session` |
| How a code finding is recorded and checked: the quote and line-range check, the kinds of code finding (including suspected bugs and "needs a run to confirm"), how a rule's source is cited (a shipped standards reference id, or a team convention file and line), and how severity maps onto code | `findings-contract` |
| How sessions and the test lead read the change set: whole files or changed lines only, and how far outside the change a session may look (callers, the tests for changed code) | `exploratory-session`, with `change-scope` |
| Which convention files the test lead looks for when the user names none, how it handles a large or conflicting set, and how a team convention that contradicts general practice is shown | `orchestrator` |
| What goes in the two standards references (the rules, each with its source), and how a persona says which language's idioms it applied | `code-reviewer`, `sdet` |
| When both code personas flag the same lines (for example a test that is hard to read and also order-dependent), are they merged into one record or kept as two? | `orchestrator`, with `findings-contract` |
| How the offer to apply fixes works: one at a time or in batches, on a branch or the working tree, and what happens to the report afterwards | `orchestrator` |
| Port `change-scope` from the planned Node design to Python, including the PR target through `gh`, and where its change set is written in the run directory | `change-scope` |

## Deferred to v2

| Candidate module id | Responsibility |
|---|---|
| `test-strategy-mode` | Build a persistent project context file using the Heuristic Test Strategy Model, from supplied docs and questions to the user |
| `criteria-coverage` | Match persona quality criteria against the context file's prioritised criteria; flag criteria no persona covers (needs `test-strategy-mode`) |
| `independent-verification` | Remove the reliance on the test lead's self-reported records (a trade-off accepted in [SPEC-findings-contract.md](SPEC-findings-contract.md)). Two candidate approaches: a second model provider re-checks each confirmed and rejected record, so one model's blind spots don't decide the result; or a deterministic harness, not an agent, runs every repro through its adapter and writes the result into the run file itself. |
| `shell-adapter` | CLI targets, and running the user's own commands (tests, linters) for code targets, with its own safety limits |
| `mutation-tester` | From the code review design: run the project's mutation tool over changed and impacted code and report how good each test is. Needs `shell-adapter` |
| `library-adapter` | Library targets |
