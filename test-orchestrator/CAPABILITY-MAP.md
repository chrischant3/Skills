# Capability Map: Exploratory Test Session Orchestrator

Draft 2026-11-09, awaiting approval. Once approved, module ids are stable — do not rename. This map is the index of which specs exist. The overall design is in [SPEC.md](SPEC.md); the user-facing draft is [README.md](README.md).

## v1 scope

Targets: **browser** and **API**. Modes: **exploratory sessions** and **requirements mode**. Evals include **local persona validation** and **model comparison**.

| Module id | Kind | Responsibility | Depends on | Spec |
|---|---|---|---|---|
| `findings-contract` | reference + script | Shared schema for raw session findings and triaged results (confirmed defect, observation, unconfirmed finding, requirements finding); script validates findings and renders the consolidated report | — | not yet written |
| `persona-format` | reference + script | Persona file format (who, intent, behaviour heuristics, targets, quality criteria, "never" rules, model choice) and a linter that rejects malformed personas or personas without evals | — | not yet written |
| `browser-adapter` | adapter | Drive a browser (Playwright by default) for sessions and the test lead; Playwright test template for reproduction code | — | not yet written |
| `api-adapter` | adapter | Call endpoints from a spec or docs for sessions and the test lead; runnable HTTP request / API test template for reproduction code | — | not yet written |
| `starter-personas` | personas + evals | The personas shipped with the repo (technical tester and customer types), each with selection, non-selection and behavioural evals | `persona-format` | not yet written |
| `session-agent` | agent | Run one time-boxed session in character, with one persona, charter and adapter (or a requirement); return raw findings per `findings-contract` | `findings-contract`, `persona-format`, adapters | not yet written |
| `requirements-mode` | skill | Run `requirements-to-tests` for the baseline analysis, then run persona sessions against the requirement; verify each finding against the exact wording or gap; output questions, suggested scenarios and acceptance criteria, and observations | `requirements-to-tests` (existing skill), `session-agent`, `findings-contract` | not yet written |
| `orchestrator` | skill + command | Test lead: take target, type and context (optionally an earlier requirements report); select personas; write charters; launch sessions; triage; independently reproduce candidate defects; produce the report | all above | not yet written |
| `seeded-targets` | eval fixtures | Small web app and API with documented seeded defects, and a requirement with planted ambiguities, gaps and contradictions | — | not yet written |
| `eval-harness` | script + command | Single command that runs evals several times and produces a scorecard with averages and spread: detection rate, false positive rate, reproduction reliability, persona distinctiveness | `seeded-targets`, `orchestrator` | not yet written |
| `persona-validation` | command | Run the evals for a user's own (possibly private) personas and report pass/fail for selection, non-selection, expected findings and in-character behaviour | `eval-harness`, `persona-format` | not yet written |
| `model-comparison` | command | Run personas and agents across several models; report accuracy, cost and time; recommend the cheapest model that meets a user-set threshold; save the choices as default configuration | `eval-harness` | not yet written |

Build order: `findings-contract`, `persona-format` → `browser-adapter`, `api-adapter`, `starter-personas` (parallel) → `session-agent` → `requirements-mode`, `orchestrator` → `seeded-targets` → `eval-harness` → `persona-validation`, `model-comparison` (parallel)

`seeded-targets` has no dependencies and can be built at any point; it's listed late only because nothing needs it before `eval-harness`.

## Open questions, by the spec that settles them

| Question (from SPEC.md) | Settled in |
|---|---|
| The file format for personas and how testers add them to the repo | `persona-format` |
| How the orchestrator decides which personas suit a given target | `orchestrator` (in v1, from target type and user-supplied context; quality-criteria matching waits for `test-strategy-mode`) |
| Time box and number of sessions per run | `orchestrator` |
| Report format and where it is delivered | `findings-contract` |

## Deferred to v2

| Candidate module id | Responsibility |
|---|---|
| `test-strategy-mode` | Build a persistent project context file using the Heuristic Test Strategy Model, from supplied docs and questions to the user |
| `criteria-coverage` | Match persona quality criteria against the context file's prioritised criteria; flag criteria no persona covers (needs `test-strategy-mode`) |
| `shell-adapter` | CLI targets |
| `library-adapter` | Library targets |
