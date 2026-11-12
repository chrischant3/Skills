# Capability Map: Exploratory Test Session Orchestrator

Approved 2026-11-09. Module ids are stable — do not rename. This map is the index of which specs exist. The overall design is in [SPEC.md](SPEC.md); the user-facing draft is [README.md](README.md).

## v1 scope

Targets: **browser** and **API**. Modes: **exploratory sessions** and **requirements mode**. Evals include **local persona validation** and **model comparison**.

| Module id | Kind | Responsibility | Depends on | Spec |
|---|---|---|---|---|
| `findings-contract` | reference + script | Shared schema for raw session findings and triaged results (confirmed defect, observation, requirements finding, unconfirmed, rejected) and failed sessions; script validates findings and renders the consolidated report | — | [SPEC-findings-contract.md](SPEC-findings-contract.md) |
| `persona-template` | reference + script | Persona agent file template, following agent-skills' persona structure (frontmatter, role, Approach, What you care about, Output Format, Rules, Composition), a linter that rejects personas that break the template or have no evals, and the `list` summary the test lead selects from | — | [SPEC-persona-template.md](SPEC-persona-template.md) |
| `browser-adapter` | adapter | Drive a browser (Playwright by default) for sessions and the test lead; Playwright test template for reproduction code; with `api-adapter`, defines the repro protocol | `findings-contract` | not yet written |
| `api-adapter` | adapter | Call endpoints from a spec or docs for sessions and the test lead; runnable HTTP request / API test template for reproduction code; with `browser-adapter`, defines the repro protocol | `findings-contract` | not yet written |
| `starter-personas` | agents + evals | The persona agents shipped with the repo (technical tester and customer types) and the `docs/personas.md` index, each persona with selection, non-selection and behavioural evals | `persona-template`, `exploratory-session` | not yet written |
| `exploratory-session` | skill | The *how* every persona invokes: shared safety limits, working within a charter and time box, using the adapter (or reading a requirement), recording raw findings per `findings-contract` | `findings-contract`, adapters | not yet written |
| `requirements-mode` | skill | Run `requirements-to-tests` for the baseline analysis, then run persona sessions against the requirement; verify each finding against the exact wording or gap; output questions, suggested scenarios and acceptance criteria, and observations | `requirements-to-tests` (existing skill), `exploratory-session`, `findings-contract` | not yet written |
| `orchestrator` | command + skill | Test lead, as a fan-out command in the main agent (personas cannot launch personas): take target, type and context (optionally an earlier requirements report); select personas; write charters; launch sessions; triage; independently reproduce candidate defects; produce the report | all above | not yet written |
| `seeded-targets` | eval fixtures | Small web app and API with documented seeded defects, and a requirement with planted ambiguities, gaps and contradictions | — | not yet written |
| `eval-harness` | script + command | Single command that runs evals several times, with no-persona baselines, in skill-creator's eval formats (as `requirements-to-tests` uses), and produces a scorecard with averages and spread: detection rate, false positive rate, reproduction reliability, persona distinctiveness | `seeded-targets`, `orchestrator` | not yet written |
| `persona-validation` | command | Run the evals for a user's own (possibly private) personas and report pass/fail for selection, non-selection, expected findings and in-character behaviour | `eval-harness`, `persona-template` | not yet written |
| `model-comparison` | command | Run personas and agents across several models; report accuracy, cost and time; recommend the cheapest model that meets a user-set threshold; save the choices as default configuration | `eval-harness` | not yet written |

Build order: `findings-contract`, `persona-template` → `browser-adapter`, `api-adapter` (parallel) → `exploratory-session` → `starter-personas` → `requirements-mode`, `orchestrator` → `seeded-targets` → `eval-harness` → `persona-validation`, `model-comparison` (parallel)

`seeded-targets` has no dependencies and can be built at any point; it's listed late only because nothing needs it before `eval-harness`.

Every module with prompt files follows [Prompt design](SPEC.md#prompt-design) in SPEC.md, and its spec says which loading layer each file belongs to. Persona agents follow [Persona template](SPEC.md#persona-template). `persona-template` defines the `description` that persona selection reads (PD-6), so it must be settled before `orchestrator`.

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

## Deferred to v2

| Candidate module id | Responsibility |
|---|---|
| `test-strategy-mode` | Build a persistent project context file using the Heuristic Test Strategy Model, from supplied docs and questions to the user |
| `criteria-coverage` | Match persona quality criteria against the context file's prioritised criteria; flag criteria no persona covers (needs `test-strategy-mode`) |
| `independent-verification` | Remove the reliance on the test lead's self-reported records (a trade-off accepted in [SPEC-findings-contract.md](SPEC-findings-contract.md)). Two candidate approaches: a second model provider re-checks each confirmed and rejected record, so one model's blind spots don't decide the result; or a deterministic harness, not an agent, runs every repro through its adapter and writes the result into the run file itself. |
| `shell-adapter` | CLI targets |
| `library-adapter` | Library targets |
