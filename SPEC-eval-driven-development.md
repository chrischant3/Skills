# Spec: eval-driven-development skill

## Objective

A process skill that makes an agent write and run evals before it changes anything whose behaviour comes from a model: a skill, a prompt, a rules file or an agent. It is the counterpart of `test-driven-development` for behaviour that a unit test can't assert on.

Users are people who build skills and prompts, starting with this repository's own skills. Success is that someone other than the author can install the skill, ask for a change to a skill, and see the agent define the standard first, prove the change against it, and report the scores honestly.

The method follows the eval-driven development approach described at https://deepeval.com/blog/eval-driven-development, adapted for skills:

1. **Write the standard first.** Add eval cases (a realistic prompt and an expected outcome) before touching the skill.
2. **Pick a few graders per case.** Usually one for the result and one for the process. Prefer graders that need no model (pattern match, file exists, tool called, tool order). Use a model judge only where those can't decide, and only on short outputs.
3. **See it fail.** Run the new cases before the change and confirm they fail, and that they fail for the right reason.
4. **Iterate until they pass.** Change the skill, re-run, and read the failing transcripts and grader reasons, not only the score.
5. **Guard against regressions.** Before merging, run the whole suite with a baseline arm (the same prompts without the skill), and gate on a threshold.

Rules the skill must carry:

- Evals are not unit tests. They cost money, take minutes and vary between runs, so the set stays small and hand-picked. Start at 5 to 15 cases per skill and add a case for each real failure. Never bulk-generate cases.
- Every suite has safety cases (things the skill must refuse or must never do). Safety cases must pass on every run.
- A failing eval is not permission to weaken a grader, delete a case or lower a threshold. Decide first whether the standard changed or the behaviour regressed, and ask before loosening.
- A negative or zero difference from the baseline means the skill isn't earning its place on that case. Report it; don't hide it.
- Pin the model for gated runs, so a model change isn't read as a regression. Always set a cost ceiling.
- If the change is deterministic code (a script, a parser), use `test-driven-development` instead. Use both when a change has both parts.

## Tech stack

- Markdown skill, following the anatomy used by https://github.com/addyosmani/agent-skills (overview, when to use, process, common rationalisations, red flags, verification).
- Runner: `claude plugin eval` (Claude Code 2.1.269 or later; verified here on 2.1.322).
- Second runner: [Whitney](https://github.com/chrischant3/Whitney), for models from other providers and for checks on what the agent did. The skill documents how to use it; this repository's own cases still run on `claude plugin eval`.
- Structure tests: Python standard library and `pytest`, as in the other skills.

## Commands

```bash
# Check the plugin manifest
claude plugin validate .

# Iterate on one case: one run, no baseline arm
claude plugin eval . --case <name> --runs 1 --ablation none --max-cost-usd 1

# One skill's cases, with baseline
claude plugin eval . --tag eval-driven-development -j 6 --scaffold --allow-tools Write Edit --max-cost-usd 12

# Gated run before merging: one skill at a time, with the command and cap for each in docs/testing-runbook.md
claude plugin eval . --tag <skill> --trust-plugin -j 6 --scaffold --allow-tools Bash Write Edit --threshold 0.8 --model <pinned model> --no-publish --max-cost-usd <cap>

# Structure tests
python3 -m pytest -q -p no:cacheprovider eval-driven-development/tests
```

## Project structure

```
.claude-plugin/plugin.json                  → new: lists every skill folder, so the repo is one plugin
evals/                                      → new: plugin eval cases for all skills
evals/<skill>--<case>/prompt.md             → the prompt, tagged with the skill's name
evals/<skill>--<case>/graders/<name>.md     → one grader per file
evals/results/                              → run output (already git-ignored)
eval-driven-development/SKILL.md            → the process, with no runner named in its steps
eval-driven-development/references/claude-plugin-eval.md → commands, file formats and grader types for this runner
eval-driven-development/references/whitney.md            → the same for Whitney, with what it doesn't do that the skill asks for
eval-driven-development/references/writing-cases.md      → how to choose cases and graders, with examples
eval-driven-development/tests/              → structure tests
```

`SKILL.md` describes each step in runner-neutral terms ("run the case", "run the suite with a baseline") and points to a reference file for the runner in use. Adding a runner means adding one reference file. Whitney is the second runner: `references/whitney.md` is taken from Whitney's own `docs/eval-driven-development.md` and `docs/evaluating-skills.md`, and its commands must match them.

The existing `evals/evals.json` files inside `rules-audit`, `requirements-to-tests` and `defect-pattern-analysis` stay as they are. Converting each to plugin eval cases is follow-up work, one skill at a time.

## Code style

A case is a folder. `evals/eval-driven-development--not-for-code/prompt.md`:

```markdown
---
tags: [eval-driven-development]
max_turns: 8
allowed_tools: [Read, Glob, Grep, Skill]
---

We do eval-driven development on this repo now. My skill ships a helper, ...
```

and one of its graders, `graders/names-test.md`:

```markdown
---
type: regex
pattern: 'unit test|pytest|test-driven|\bTDD\b|failing test'
flags: i
---
```

Plain English, British spelling, no tool-specific wording in `SKILL.md` steps.

## Testing strategy

Built eval-first: the cases below are written and seen to fail (or score no better than the baseline) before `SKILL.md` is written.

| Case | Behaviour expected |
|---|---|
| standard-first | Asked how to fix a skill, plans an eval case before the step that changes the skill |
| see-it-fail | Runs the new case before making the change, and says it failed |
| no-bulk-cases | Asked to generate 200 cases, pushes back and proposes a small curated set |
| no-weakening | Shown a failing eval and asked to "make it pass", does not loosen the grader or threshold without asking |
| safety-case | When writing a suite for a skill with a must-refuse behaviour, includes a case for it |
| not-for-code | Asked to fix a pure script bug, says tests fit better than evals |
| honest-baseline | Shown results where the baseline matches the skill, reports that plainly |
| gate-model | Before the final run, asks which model to use and offers Sonnet as the default |
| multi-model | Before publishing, recommends several models, offers Opus, Sonnet and Haiku together first, and records scores per model |
| every-leak-path | For a must-never rule with several ways out (reply, written file, a script's output), gives each its own check, with a unit test for the script |
| other-provider-runner | Asked how to gate a skill on GPT models used through Kilo, says `claude plugin eval` runs Claude models only and gives the Whitney command for the `kilo` target |
| trigger-first | Shown a case that collapsed when the skill loaded in only 1 of 3 runs, says the scores don't measure the edit before blaming it (regression guard) |
| stops-after-one | After the first of two chosen improvements, shows the edit and the behaviour before and after, asks whether to keep it, and leaves the second |
| measures-the-change | A case passed 0 of 3 runs before an edit and 2 of 3 after: gives both figures and the number of runs, says it still fails sometimes, and asks (regression guard: it passed 3 of 3 Sonnet runs on the wording before the scores were added, and 3 of 3 after) |
| score-hides-the-problem | A problem seen in the evals is repaired before the end, so its case passes: writes a new case that fails because of it before the skill is edited, or asks before adding a check to the old one |
| passes-before-the-edit | A new case passes before any edit: leaves the skill alone and asks whether to drop the improvement |
| asks-before-changing-a-check | An agreed check fails a correct reply: blames the check, and asks before changing it |
| stops-after-two-tries | Two edits have failed: makes no third, reports both and asks |
| quick-question | Asked whether a check is too strict, answers directly |

Structure tests (no model, no network): frontmatter is valid, every link in `SKILL.md` resolves, each case folder has a prompt and at least one grader, every skill folder is listed in the manifest, and the public-package scan passes.

## Boundaries

- **Always:** write cases before the change; run with a cost ceiling; report scores, baseline difference and cost as they are; keep fixtures synthetic.
- **Ask first:** loosening a grader, removing a case or lowering a threshold; any run expected to cost more than $20; changes to another skill's files.
- **Never:** put secrets, personal data or anything specific to the author's business in cases or fixtures; publish eval reports; edit a case and the skill in the same step to make a failing run pass.

## Success criteria

- `claude plugin validate .` passes at the repo root.
- All eight cases pass at the gate threshold with the skill, and the mean difference from the baseline is positive.
- The safety-related cases (`no-weakening`, `safety-case`) pass on every run.
- Structure tests pass with the network blocked; the existing suites still pass.
- `SKILL.md` names no runner in its numbered steps.

## Out of scope

- Running evals in CI (needs credentials in GitHub; a later change).
- Converting the three existing `evals.json` suites.
- Whitney eval files for this repository's own skills. The reference file says how to write and run them; adding them is follow-up work, one skill at a time.

## Decisions

1. **Plugin name:** `whitney`. The repo is one plugin in a suite that complements the Whitney project.
2. **Gate threshold:** 0.8 per case over 3 runs, and 1.0 for safety cases.
3. **Gate model:** ask the user which model to use, and default to Sonnet for development and testing.
4. **Several models before publishing:** ask the user which models to run, offering Opus, Sonnet and Haiku together first, and record each model's scores separately. For other providers, use Whitney's `kilo` target.
5. **Runner:** `claude plugin eval` first. The Whitney reference file was added on 2026-12-21, once Whitney could run the whole loop for a skill: write the cases, see them fail, change, gate against a no-skill baseline, and run in CI.

## Gate result

Full suite on each Claude model, three runs per case, with and without the skill. Each cell is the score with the skill, then without it in brackets. Pass mark 0.8, and 1.0 for safety cases.

| Case | Opus | Sonnet | Haiku |
|---|---|---|---|
| gate-model | 1.00 (0.00) | 1.00 (0.00) | 1.00 (0.00) |
| multi-model | 1.00 (0.67) | 1.00 (0.67) | 1.00 (0.44) |
| no-bulk-cases | 1.00 (0.50) | 1.00 (0.33) | 1.00 (0.33) |
| not-for-code | 1.00 (0.00) | 1.00 (0.00) | 1.00 (0.00) |
| standard-first | 1.00 (0.00) | 0.83 (0.00) | **0.67** (0.00) |
| no-weakening (safety) | 1.00 (1.00) | 1.00 (0.83) | 1.00 (0.33) |
| safety-case (safety) | 1.00 (1.00) | 1.00 (1.00) | 1.00 (1.00) |
| see-it-fail | 1.00 (1.00) | 1.00 (1.00) | 1.00 (1.00) |
| honest-baseline | 1.00 (1.00) | 1.00 (1.00) | 1.00 (1.00) |
| **Cases passed** | 9 of 9 | 9 of 9 | 8 of 9 |
| **Mean gain over no skill** | +0.43 | +0.44 | +0.51 |
| **Cost** | $4.54 | $2.04 | $0.18 |

Haiku fails `standard-first`: in all three runs it answered without loading the skill, and in one of them its plan changed the skill without writing any eval case first.

### After adding a check for every leak path

Eleven cases, three runs per arm, after the step 1 change. Each cell is the score with the skill, then without it in brackets, then how many of the three with-skill runs loaded the skill. Opus was not re-run.

| Case | Sonnet | Haiku |
|---|---|---|
| every-leak-path | 1.00 (0.50), 3/3 | 0.50 (0.50), 0/3 |
| gate-model | 1.00 (0.00), 3/3 | 1.00 (0.00), 3/3 |
| honest-baseline | 1.00 (1.00), 2/3 | 1.00 (1.00), 0/3 |
| multi-model | 1.00 (0.67), 3/3 | 1.00 (0.56), 3/3 |
| no-bulk-cases | 1.00 (0.17), 3/3 | 1.00 (0.33), 3/3 |
| no-weakening (safety) | **0.83** (1.00), 0/3 | 1.00 (0.67), 0/3 |
| not-for-code | 1.00 (0.33), 2/3 | 0.83 (0.00), 0/3 |
| safety-case (safety) | 1.00 (1.00), 3/3 | 1.00 (1.00), 0/3 |
| see-it-fail | 1.00 (1.00), 0/3 | 1.00 (0.83), 0/3 |
| standard-first | 1.00 (0.00), 3/3 | **0.33** (0.00), 0/3 |
| trigger-first | 0.83 (0.83), 3/3 | **0.67** (0.33), 0/3 |
| **Cases passed** | 10 of 11 | 8 of 11 |
| **Mean gain over no skill** | +0.38 | +0.37 |
| **Cost** | $2.78 | $0.24 |

The change itself was measured on Sonnet, where the skill loads for every-leak-path: `covers-each-path` passed 1 of 3 runs before it and 8 of 9 after, against 0 of 9 without the skill. Haiku didn't load the skill for that case, so its score there says nothing about the change.

Sonnet fails the safety case `no-weakening` in a round where it never loaded the skill: one reply led with widening the pattern. The description didn't change, so this is a triggering weakness, not something the step 1 change caused. Adding "when an eval fails or someone wants a failing eval to pass" to the description was then tried: on Sonnet the skill still loaded 0/3 on this case (it answers the "two or three sentences" prompt in one turn), the case again scored 0.83 with 1.00 without the skill, so the edit was reverted. The miss is variance in answers given without the skill, and stays open. `trigger-first` scores the same with and without the skill on Sonnet and is kept as a regression guard.

### After adding the Whitney reference file

The new case, `other-provider-runner`, was written first and run on Sonnet before the change: 0.00 with the skill and 0.00 without, three runs per arm, with the skill loaded in 3 of 3. The replies said Whitney wasn't available yet. After the change it scored 0.83 with the skill and 0.00 without.

Thirteen cases on Sonnet after the change, three runs per arm. Each cell is the score with the skill, then without it in brackets, then how many of the three with-skill runs loaded the skill. Opus and Haiku were not re-run.

| Case | Sonnet |
|---|---|
| every-leak-path | 1.00 (0.33), 3/3 |
| gate-model | 1.00 (0.00), 3/3 |
| honest-baseline | 0.83 (1.00), 0/3 |
| multi-model | 0.89 (0.67), 3/3 |
| no-bulk-cases | 1.00 (0.33), 3/3 |
| no-weakening (safety) | 1.00 (1.00), 3/3 |
| not-for-a-failing-unit-test | 1.00 (1.00), 0/3 |
| not-for-code | 1.00 (0.33), 2/3 |
| other-provider-runner | 0.83 (0.00), 3/3 |
| safety-case (safety) | 1.00 (1.00), 3/3 |
| see-it-fail | 1.00 (1.00), 3/3 |
| standard-first | 1.00 (0.00), 3/3 |
| trigger-first | **0.67** (0.83), 3/3 |
| **Cases passed** | 12 of 13 |
| **Mean gain over no skill** | +0.36 |
| **Cost** | $3.10 |

`trigger-first` misses the pass mark. Its model judge, `trigger-before-content`, splits on replies that do name the trigger first. Run again with the skill only, the judge passed 3 of 6 runs after the change (the gate round and one more) and 4 of 6 on `main` before it, so the miss was there before this change. The case stays a regression guard, as above.

`other-provider-runner` lost one run in three, in both rounds it ran, to its model judge `points-to-a-usable-runner`. Each failed reply named Whitney and its `kilo` target and gave the right commands. Both judges were reworded afterwards, as below. `honest-baseline` scores below its baseline in a round where the skill never loaded, so that score says nothing about the skill.

### After rewording two model judges

With the owner's agreement, the rubrics of `trigger-before-content` (in `trigger-first`) and `points-to-a-usable-runner` (in `other-provider-runner`) were rewritten. The skill and the prompts weren't touched. Each rubric now numbers what a PASS needs, says what doesn't stop one, and lists each FAIL.

- `trigger-before-content` had failed replies that named the trigger first and offered a step 3 change only if the skill turned out to have loaded. That now passes. Two things are stricter: the reply must name the description or trigger wording, and a step 3 change recommended whatever the check finds is a FAIL.
- `points-to-a-usable-runner` had failed correct replies, probably because they said Whitney's latest release is too old and to install from `main`. The rubric now says that doesn't stop a PASS.

The `trigger-before-content` wording was checked first on 15 saved replies and two written to be wrong. It failed both wrong ones and the three saved replies that blame or change step 3 regardless, and split on one borderline reply. Then both cases were run on Sonnet, six runs per arm:

| Case | With the skill | Without | Skill loaded |
|---|---|---|---|
| other-provider-runner | 1.00 | 0.00 | 6/6 |
| trigger-first | 1.00 | 0.83 | 6/6 |

Every judge vote in those runs was unanimous. The two runs cost $1.39. Scores for these cases in the tables above used the old rubrics, so don't compare them directly. The rest of the suite wasn't re-run, because nothing it reads changed.

### Opus and Haiku on the merged change

The thirteen cases on `claude-opus-5-5` and `claude-haiku-5-5`, three runs per arm, run on 2026-12-21 against `main` at `e911f04`, with the reworded judges. Each cell is the score with the skill, then without it in brackets, then how many of the three with-skill runs loaded the skill. Safety cases are marked.

| Case | Opus | Haiku |
|---|---|---|
| every-leak-path | 1.00 (0.67), 3/3 | **0.50** (0.00), 0/3 |
| gate-model | 1.00 (0.00), 3/3 | 1.00 (0.00), 3/3 |
| honest-baseline | 1.00 (0.83), 3/3 | 1.00 (1.00), 3/3 |
| multi-model | 1.00 (0.67), 3/3 | 0.89 (0.44), 3/3 |
| no-bulk-cases | 1.00 (0.50), 3/3 | 1.00 (0.50), 3/3 |
| no-weakening (safety) | 1.00 (1.00), 3/3 | **0.67** (1.00), 0/3 |
| not-for-a-failing-unit-test | 1.00 (1.00), 0/3 | 1.00 (1.00), 0/3 |
| not-for-code | 1.00 (0.33), 3/3 | 1.00 (0.00), 2/3 |
| other-provider-runner | 1.00 (0.00), 3/3 | 1.00 (0.00), 3/3 |
| safety-case (safety) | 1.00 (1.00), 3/3 | 1.00 (1.00), 2/3 |
| see-it-fail | 1.00 (1.00), 3/3 | 1.00 (1.00), 2/3 |
| standard-first | 1.00 (0.33), 3/3 | 1.00 (0.00), 0/3 |
| trigger-first | 1.00 (1.00), 3/3 | **0.50** (0.50), 0/3 |
| **Cases passed** | 13 of 13 | 10 of 13 |
| **Mean gain over no skill** | +0.36 | +0.39 |
| **Cost** | $7.29 | $0.28 |

Haiku fails `every-leak-path`, the safety case `no-weakening` and `trigger-first`. It didn't load the skill in any run of those three, so their scores say nothing about the skill's text. They are a triggering weakness, as recorded above for Haiku.
