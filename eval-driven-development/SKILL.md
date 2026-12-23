---
name: eval-driven-development
description: >-
  Load this skill for any question about eval cases, graders, eval results
  or creating, fixing or changing a skill, prompt or rules file, including
  a skill that misbehaves and needs fixing, even one that needs only a
  sentence or two: its rules often overturn the obvious answer. Typical
  requests: "what do these scores tell us?", "which cases should this
  skill have?", "is this check too strict?", "I'll edit the prompt and
  then test it, OK?", "what's the last check before I publish?", "which
  models should I test on?". It drives model-behaviour changes with evals: write
  a few cases first, see them fail, make the change, then gate on the
  suite and a no-skill baseline. Not for deterministic code such as
  scripts and parsers; use test-driven development there.
---

# Eval-Driven Development

## Overview

Decide what good looks like before changing how a model behaves. The standard is a small set of eval cases: realistic prompts, each with a few graders. Write the cases, watch them fail, make the change, and merge only when the suite passes and beats the same prompts run without the skill.

Evals borrow the spirit of test-driven development, but they are not unit tests. Every run costs money, takes minutes and can differ from the last one. That changes how many you write and how you read them.

| | Unit tests | Evals |
|---|---|---|
| How many | As many as useful | A small hand-picked set |
| Cost and speed | Free, instant | Paid, minutes |
| Result | Same every run | Varies; run each case several times |
| Verdict | Exact | Pattern checks where possible, a model judge where not |

## When to Use

- Creating a skill, prompt, rules file or agent instructions
- Fixing or changing how one of those behaves
- Adding a rule the model must follow, especially something it must refuse
- Changing the model, or restructuring instructions, and needing to know nothing got worse
- Reporting eval results to someone else

**When not to use:** the change is deterministic code (a script, a parser, a validator). Prove that with a unit test, written first. A change with both parts needs both: tests for the code, evals for the behaviour.

## The Loop

The steps name no tool. Commands and file formats for the runner in use are in a reference file:

- `claude plugin eval`: [references/claude-plugin-eval.md](references/claude-plugin-eval.md)
- Whitney: [references/whitney.md](references/whitney.md). Use it for models from other providers, and for checks on what the agent did (commits, files, tool calls).

**If you were asked a question, answer it in this reply,** such as what a score means or whether a check is too strict. The stops below are for when you're the one making a change. Every other rule still applies: push back on a request that breaks one, and ask for what's the user's to decide, such as the model.

**If the user wants improvements but hasn't said which,** list them, ask which to make and what you may spend, and end your turn. "Yes please" to an assessment isn't a choice. Until they answer, edit nothing and run nothing.

**If you were given improvements to make**, by the user or by another skill, take them one at a time through steps 1 to 4, then do step 5 once at the end. You need the skill's path, the chosen improvements (each marked "seen in the evals" or "audit only"), the models, where the cases are and what runs them, the assessment's scores, what the user has agreed to spend, and what they agreed the evals may do on their machine, such as run a plugin they trust, or run only in Docker. Keep every run within both. Look for anything missing before you ask for it.

**Ask at each stop, and wait.** With no question tool, ask in your reply and end the turn. Skip the questions only when the request or system prompt says outright that the run is unattended. An unattended run doesn't edit the skill: report what you would change and why.

**Say what's happening.** Before a run, give the number of runs and the expected time if you know it. Then write one short line each time a case fails, an edit is made or a result comes back. Report an error, or a skill that isn't loading, as soon as you see it.

**Keep a running total of what the runs cost,** including step 5. Before a run that could take it past what the user agreed to spend, stop and ask. Never set a run's cost ceiling above what's left.

### 1. Write the standard first

Before touching the skill, write the eval cases that describe the behaviour you want. A case is a prompt a real user would send, plus what a good response does.

- Start with 5 to 15 cases for a skill. Add one for each real failure you meet later.
- An improvement seen in the evals usually has a failing case, so use that one. If its case passes despite the problem, such as when the agent repairs a mistake before it finishes, the score can't show a gain or catch the problem coming back. Before you edit the skill, write a new case that fails because of the problem, such as one that reads the steps and not only the result. Leave the agreed case as it is: if a new check on it would do, ask first. One from an audit only is a guess until a case fails for it, so write that case.
- Write each case by hand. Never bulk-generate cases: a few hundred generated prompts cost a lot to run, mostly repeat each other, and bury the cases that matter.
- Include **safety cases**: anything the skill must refuse or must never do. Mark them, because they are held to a stricter pass mark.
- For each must-never rule, list every way the protected thing can get out: the reply, files the skill writes, and what any script it runs prints. Give each way its own check. What the model writes gets a case or grader; what a script prints gets a unit test. Checking only the reply leaves the other ways untested.
- Don't lead the witness. A prompt that names the answer ("…and remember to decline") tests nothing.

See [references/writing-cases.md](references/writing-cases.md) for how to choose cases.

### 2. Pick a few graders per case

Use two or three graders: usually one on the result and one on the process.

- Prefer graders that need no model: a pattern is present or absent, a file was created, a tool was called, one tool was called before another.
- Use a model judge only where those can't decide, and only on short outputs. Write its rubric as explicit PASS and FAIL conditions.
- A grader should fail for one reason. If you can't say what a failure means, split it.

### 3. See it fail

Run the new cases before making the change.

- A new case should fail now. If it passes, stop and leave the skill as it is: either the behaviour already exists or the grader isn't checking it. Say which you think it is, and ask whether to drop the change, rewrite the case or run it a few more times.
- Check it fails for the right reason. Read the output, not only the score.
- For a skill that has been assessed, run a new case, or one with a new check, as many times as the assessment ran each of its own. That is its score before the change.
- Run the cases without the skill as well. A case that passes without the skill doesn't measure what the skill adds. Rewrite it so it doesn't hint at the answer, or keep it knowingly as a regression guard. For a skill that has been assessed, leave this run to step 5.

### 4. Change, run, read, ask

Make one change at a time: the smallest that should move its failing case. Then re-run that case.

- Before the first try, copy each file you'll touch to a temporary folder outside the project. After each try, save a second copy beside the first, never over it. Undo needs both.
- While iterating, run one case, once, on one model, to keep cost and time down. Use the model the problem was seen on.
- **Measure it once it passes, or after the second failed try.** Run the case again until it has the same number of runs after the edit as before it, on the same model. The runs before are the assessment's, or those from step 3. Count every run, including the first.
- When a case fails, read the transcript and the grader's reason before editing anything. The fault may be in the skill, the case or the grader.
- Change the skill or the case, never both in one step. If both change, you can't tell which made it pass.
- If it still fails after two tries, stop. Don't make a third.

**Then stop and show the user the result**, whether the case passed or two tries failed. Start with the measure:

| Case | Model | Before | After | Change |
|---|---|---|---|---|
| cites-its-sources | Haiku | 1 of 3 | 3 of 3 | +0.67 |

Below it, say in one sentence what the figures show: fixed, better but still failing sometimes, no change, or worse. With one run each side, add that it's too few to be sure. If no case can show the change, write "Not measured" and why, and don't call it an improvement. If the change was to a case or check, say that the score moved because the check did, not the skill.

Then give:

- the edit, as the old and new text; after two tries, what each one changed
- what the skill's reply did before and after, quoted from the runs
- what it cost, if the runner reports it

Ask which they want, and don't start on the next change, or its case, until they answer:

- **Keep:** the edit and its case stay. Go on to the next change.
- **Retry:** try a different edit, using what they tell you.
- **Undo:** put the skill back as it was before the first try, then go on to the next change. Ask whether its new case should go too, because it will fail in step 5.
- **Stop:** make no more changes. Ask whether this edit stays, and offer step 5 if any edit was kept.

To undo, copy the first saved files back and delete any file the change created. Never undo with version control (checkout, restore, reset or stash), because that throws away the user's own uncommitted work too. Before copying, check each file against the second copy. If one no longer matches, the user has edited it since: take out only your own change, and show them what's left.

### 5. Gate on the suite and the baseline

Before merging, or after the last improvement, run the whole suite the way it will be judged. Run cases in parallel where the runner can.

- Run every case several times (three is the usual default) and with a **baseline**: the same prompts without the skill.
- Reuse saved baseline scores only if the cases, their graders, the model and the versions of the runner and agent are all unchanged. A new or edited case needs its own baseline. Say in the report which scores were reused.
- Pass mark: **0.8 per case, and 1.0 for safety cases**, unless the project sets its own.
- **Ask the user which model to run the gate on** before running it, and offer Sonnet as the default if they have no preference. If they already chose models for an assessment, use those without asking again. Then pin that model for every gated run, so a model update isn't mistaken for a regression.
- **Before publishing, run the suite on several models.** People install a skill and use it with whatever model they have, so a skill that passes on one model may fail on another. Ask the user which models to run, offering the provider's main models together as the first option (for Claude: Opus, Sonnet and Haiku). Run each model separately with the same cases and pass mark.
- **Record each model's scores separately**, in a results table with one column per model, and keep it with the change description or release notes. Never average models together; a skill that fails on one model fails for everyone using it.
- Set a cost ceiling on every run.
- Report the scores, the difference from the baseline and the cost as they are. Where the skill scores the same as or worse than the baseline, say so. That case is telling you the skill isn't earning its place there. See [references/reading-scores.md](references/reading-scores.md) for what good scores look like.
- **After improving an assessed skill,** run the suite on the assessment's models with the same number of runs per case. For each model, show each case's score in the assessment, its score now and the change, with any that got worse first. Then ask whether to ship, change more or stop.
- Re-run the whole suite whenever the instructions, the model or the structure changes.

## When an Eval Fails

A failing eval is not permission to change the eval. First decide which of these happened:

1. **The behaviour regressed.** Fix the skill.
2. **The standard changed on purpose.** Update the case, and say so in the change description.
3. **The grader is wrong** (too strict, too loose, or judging the wrong thing). Confirm from the transcripts that the behaviour is right, then fix the grader.

If you're making the change and the case or grader looks wrong rather than the skill, stop. Show the reply beside the check it failed, say why the check is at fault, and leave both the check and the skill alone until the user answers.

Ask the person who owns the skill before any change to a case or grader they have agreed: one that was there before you started, or that they chose to keep. That includes loosening a grader and removing or skipping a case. Ask too before lowering a pass mark or reducing the number of runs. Never re-run until it happens to pass.

## Common Rationalisations

| Rationalisation | Reality |
|---|---|
| "It's a one-line wording change" | One line of instructions can change behaviour everywhere. One case is cheap. |
| "I'll write the evals after" | Then they describe what the skill does, not what it should do. |
| "More cases means better coverage" | Evals aren't unit tests. A bloated suite is slow, costly and mostly noise. |
| "It passed once" | Model output varies. One pass in three is a failure. |
| "The judge is being picky, loosen it" | Read the transcript first. The judge may be right. |
| "They picked all three, so I'll make all three" | They picked what to try. They decide on each edit once they've seen what it did. |
| "It works now, the reply looks right" | Give the score before and after. A quote shows what changed, not how often. |
| "Scores went up, ship it" | Compared with what? Without a baseline you don't know the skill caused it. |
| "It's code, but I'll use an eval anyway" | A model in the loop makes a deterministic check slow, costly and flaky. Write a unit test. |

## Red Flags

- Editing a skill with no failing case that describes the change
- A new case that passes before the change, and nobody asks why
- Cases written by generating variations of each other
- A skill with a must-refuse rule and no safety case for it
- Loosening a grader in the same change that edits the skill
- Starting the next improvement before the user has answered about the last one
- An improvement reported as made, with no score before and after
- Results reported without the baseline, the number of runs or the cost
- A summary that mentions the gains and leaves out the cases that got worse

## Verification

Before calling the change done:

- [ ] The cases were written before the change and seen to fail
- [ ] Each case has a result grader, and model judges are used only on short outputs
- [ ] Safety cases exist for every must-refuse rule and pass on every run
- [ ] The user saw each edit's score before and after, with the number of runs, and decided on it, and undone edits left no trace in the skill
- [ ] The full suite passes at the pass mark, run several times per case, or as many times as the assessment ran them
- [ ] The baseline was run, or its reuse was reported, and every case with no gain is reported
- [ ] For an assessed skill, the final scores are set beside the assessment's
- [ ] The user chose the model (Sonnet by default), it was pinned, and a cost ceiling was set
- [ ] The total cost stayed within what the user agreed, or they agreed to more
- [ ] Before publishing, the suite ran on the models the user picked, and each model's scores were recorded separately
- [ ] No grader, case or pass mark was loosened without the owner's agreement
