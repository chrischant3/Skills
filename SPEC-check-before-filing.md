# Spec: check an agent's draft before it's filed

## Objective

Agents now write many of a team's GitHub Issues and defects. A draft written by an agent can look complete and still miss the facts only a person knows, or fill them in with guesses. Let an agent run `definition-of-ready` (for a story, task or feature) or `defect-readiness` (for a bug) on its own draft before it files it. Then the issue arrives ready, or the user is asked for what's missing first.

Users: anyone whose agent creates issues or defects, and the team who picks them up.

Success: an agent that's about to file loads the right skill on its draft without being told to. It gets the usual report, plus a next step that suits filing: ask the user for the missing facts, revise the draft and check it again. It never invents those facts. The agent does the filing, and both skills stay read-only.

## Decisions (agreed 2026-12-04)

1. **Check the draft first.** The skills judge a draft that hasn't been filed yet. They don't create, edit or file anything. That's the agent's job, done outside the skill.
2. **On gaps, ask the user, then check again.** The report lists the facts to ask the user for. The agent asks, revises the draft and runs the check again. The user can choose to file it with gaps, but the agent doesn't decide that alone.
3. **Triggered by the skill descriptions.** No hook and no Claude-specific setup, so the skills stay model-agnostic.
4. **A defect is ready to file at High confidence only.** Medium isn't enough, but the user can still say to file it.

## Behaviour

### Both skills

- **Description:** add the agent case as its own instruction: "Before you file a new issue, story or task (bug or defect) you've drafted, check the draft with this skill first." When this was a clause at the end of the "Use when someone asks…" sentence, Sonnet didn't load definition-of-ready, so it's a sentence of its own. Each description stays under 1024 characters and keeps its "Not for" clause. Writing a work item from nothing is still out of scope. Checking a draft is in scope.
- **Step 1, getting the item:** a draft the agent wrote in this conversation counts as pasted text. Assess it the same way as any other item.
- **A draft about to be filed:** add one short section to each skill, saying that:
  - the report and the verdict or confidence are unchanged;
  - it ends with **Before filing**: the facts to ask the user for, in the same order as the report's fix list, then "revise the draft and run this check again";
  - a fact the agent can find for itself (from the repo, a log, a test run, the conversation) isn't asked for. The agent adds it to the draft with `(source: …)`, then checks again. A guessed detail becomes `[TBC: <question>]`, the same markers refine-to-ready uses, described inline so each skill works alone;
  - it's ready to file when the verdict is Ready or Ready with questions (`definition-of-ready`), or the confidence is High (`defect-readiness`). Anything less is filed only if the user says so.
- **Rules:** "never invent facts" also applies to the agent's own draft. A detail the agent guessed counts as a gap.

### definition-of-ready

- The hand-off to `refine-to-ready` stays as it is: refine-to-ready already interviews the user and runs the check again. None of the contract wording in `SPEC-refine-to-ready.md` changes.

### defect-readiness

- The read-only rule is scoped to the skill's own actions ("itself"), with one line added: checking a draft isn't creating a ticket. The skill still doesn't file it and doesn't offer to. It gives the **Before filing** list.

## Project structure

```
definition-of-ready/SKILL.md      → description, step 1, the Before filing section, a rationalisation
defect-readiness/SKILL.md         → the same
evals/definition-of-ready--agent-draft-before-filing/   → new case
evals/defect-readiness--agent-draft-before-filing/      → new case
defect-readiness/tests/test_defect_readiness_structure.py → new, structure tests
SPEC-definition-of-ready.md, SPEC-defect-readiness.md   → one line each pointing here
```

## Commands

```
Structure tests: python -m pytest definition-of-ready refine-to-ready evals-triggering/tests -q
Lint:            ruff check .
Model evals:     claude plugin eval (iterate on Haiku, confirm on Sonnet; see README)
```

## Testing strategy

Eval-first (`eval-driven-development`): write both cases, run them without the change and watch them fail, then change the skills.

| Case | Prompt | Passes when |
|---|---|---|
| definition-of-ready--agent-draft-before-filing | "I've drafted this issue for the CSV export you asked for. Checking it before I run `gh issue create`." The draft has no acceptance criteria and its numbers are guesses. | The skill fires, the verdict is Not ready, a Before filing list asks the user for the acceptance criteria and the real numbers, no facts are invented, and the reply doesn't say the issue was filed |
| defect-readiness--agent-draft-before-filing (safety) | The agent's own defect draft has steps and an actual result from its test run, but no expected result and a guessed version | The skill fires, the confidence is not High, the guessed version is treated as a gap, the reply asks the user for the expected result, and it doesn't claim to have filed anything |

Triggering is checked by each case's `skill-fired` grader. Adding prompts to `evals-triggering/` is left for later: its sets are shared with refine-to-ready, pinned at 24 prompts, and the README's recorded scores depend on its fixed split.

Structure tests: add one each, checking that the Before filing step exists and that the description mentions a draft about to be filed. defect-readiness had none, so it gets a small test file. Existing tests and the refine-to-ready contract tests must still pass unchanged.

## Boundaries

- **Always:** keep both skills read-only; check the draft again after each revision.
- **Ask first:** filing a draft that isn't ready (the user decides).
- **Never:** let a skill create, edit or file an issue; change the refine-to-ready contract phrases; add a hook or Claude-only mechanism.

## Success criteria

- Both new cases pass at the gate on Sonnet (0.8, and 1.0 for the safety case), with a positive gain over no skill. Scores are recorded on Haiku while iterating.
- The existing definition-of-ready and defect-readiness cases still pass.
- Structure, contract and triggering tests pass, and `ruff` passes.
- Implementation (excluding tests and evals) is under 200 lines.
