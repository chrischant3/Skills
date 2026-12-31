# Spec: assess a skill with eval-skill

Agreed with the maintainer on 2026-12-22.

## Objective

Assess an existing skill on two models, report what to improve, and make only the improvements the user picks, talking to the user throughout.

Today `eval-driven-development` reads as a process for the agent to follow alone. It asks the user for a model late in the loop, and the agent can write cases, choose checks and edit the skill without agreeing any of it. It is also slow: the documented commands run one case at a time.

`eval-skill` is a new skill that talks to the user and hands the work to three others:

| Skill | Repository | Does |
|---|---|---|
| `rules-audit` | Skills | Reads the skill and reports findings |
| `eval-driven-development` | Skills | Makes each chosen improvement, eval first |
| `write-evals` | [Whitney](https://github.com/chrischant3/Whitney) | Drafts Whitney evals for a skill that has no Whitney evals |

Users: people who maintain skills and want evidence of how well one works.

## The flow

| Step | What happens | The user decides |
|---|---|---|
| 1. Set up | Find the skill and its evals. Show the number of runs, the expected time, the estimated cost and any cost cap | Whitney or the existing evals, the two models, full or quick, and the go-ahead to spend |
| 2. Assess | Run `rules-audit` and the evals side by side, with progress updates | Nothing |
| 3. Report | Scores per model, the gain over no skill, and the audit findings | Whether to make improvements |
| 4a. If no | Offer to save the report | Whether and where to save it |
| 4b. If yes | List the improvements, each marked "seen in the evals" or "audit only" | Which to make |
| 5. Improve | `eval-driven-development` takes one at a time | After each: keep, retry, undo or stop |
| 6. Final check | Full evals on both models, compared with step 3 | Ship, change more or stop |

## Decisions

1. **The two models are the ones under test.** They use the skill and are scored. They are not judges.
2. **Scores come only from evals.** Audit findings are hypotheses until an eval confirms them, so they are reported separately and never blended into a score. Models are never averaged.
3. **The user can always choose Whitney,** whatever evals the skill already has. (Changed by the maintainer on 2026-12-22, after the first real assessment. It used to run whatever evals existed, with the tool they were written for.) The plan offers Whitney, the `claude plugin eval` cases if there are any, or both, reported separately. Recommend Whitney, unless the user has said they want the quality of the writing judged. A skill that writes something isn't enough: in three Sonnet runs on 2026-12-23, a looser exception led every reply to recommend the existing cases. Choosing Whitney for a skill without Whitney evals means writing them first with `write-evals`, starting from the existing cases and the audit. If a chosen model can't be run by the runner its evals need (`claude plugin eval` runs Claude models only), say so before running, and ask for another model or offer Whitney evals.
4. **An older `evals/evals.json` can't be run by either runner.** Tell the user the cases exist, and offer them as the starting point for new evals.
5. **A skill with no evals gets the audit, marked "not scored",** then an offer to write some with `write-evals`. New evals are Whitney's. Say what Whitney can't judge: the quality of what a skill writes.
6. **Full by default, quick offered.** Full is three runs per case, with and without the skill. Quick is one run per case, and its scores are labelled provisional.
7. **One stop per improvement.** The user approved the improvement by picking it, so the stop comes after the edit. It shows the case's score before and after the edit, each from the same number of runs, then the edit, the agent's behaviour before and after, and the cost if the runner reports it. An edit that no case can measure is reported as "Not measured". (The scores were added at the maintainer's request on 2026-12-23. The extra runs come out of the agreed spend.) It stops early when:
   - the new case passes before any edit;
   - a case or check, not the skill, looks wrong. Any change to a case or check already agreed needs the user's agreement;
   - the edit hasn't worked after two tries.
8. **Ask unless told the run is unattended.** Only an explicit statement in the request or system prompt makes a run unattended. A missing question tool doesn't: it is also missing for a subagent whose user is present. If there is no question tool, ask in the reply and end the turn.
9. **An unattended run does steps 1 to 3 only,** on the models named in the request. It saves the report and changes nothing in the skill. With no models named, it stops and says so before spending anything.
10. **Quick questions still get a direct answer.** The stops apply when someone is assessing, building or changing something, not when they ask what a score means.
11. **Reports are saved outside the skill's folder,** because Whitney copies that whole folder into each run.

12. **The user agrees to what the evals may do on their machine.** `claude plugin eval` runs a plugin's hooks and scaffold scripts as the user, and Whitney's agents run commands with the network open unless Docker is used. So the plan says so, and the flags that allow it are used only if the user agreed. Naming models for an unattended run isn't that agreement, so there Whitney runs in Docker unless the request allows local runs. The agreement is handed on with the improvements. (Added on 2026-12-23, after a security review.)
13. **Cost is estimated before the runs and reported after them,** for each model, whichever tool runs them. What the user agrees to spend is a limit on the whole job, not on each run. Say what an estimate rests on, and say when there is nothing to base one on. Whitney's figures come from `whitney run --estimate` and its report's Cost section ([Whitney #95](https://github.com/chrischant3/Whitney/issues/95)). From 0.4.0 it can also cap a run, with `--max-cost-usd`, so the agreed cap is passed on when the user's copy has it.

## Speed

From 34 saved `claude plugin eval` results, 2026-11-11 and 2026-11-12. Haiku then Sonnet, three runs per case, with and without the skill:

| Suite | One at a time (run times added up) | In parallel (measured) |
|---|---|---|
| `eval-driven-development`, 12 cases | about 35 min | 6 min, 6 at once |
| `rules-audit`, 11 cases | about 74 min | 19 min, 4 at once |

- Run cases in parallel: `-j 6` for `claude plugin eval`. Whitney's default is 2 at once, and eval-skill keeps it. From 0.4.0 `--max-samples auto` makes up to 8, but it doesn't run in Docker, and with a cost cap it shows no progress until the report.
- Run the audit while the evals run.
- Reuse the "without the skill" scores while the cases, the model and the Claude Code version are unchanged.
- While improving, use one case, one run and one model for each check.

## Progress updates

- At the start: what will run, how many runs, and the expected time.
- As each part finishes: one line with its result and what is still running.
- Straight away: a run that errors, or a skill that isn't loading.
- While improving: one line at each move between seeing the case fail, editing and re-running.

If a runner shows nothing partway through a suite, update after each model.

## Slices

1. **Assess and report** (Skills): `eval-skill`, steps 1 to 4a, for a skill that already has evals, and the audit-only report for one that doesn't.
2. **Improve** (Skills): steps 4b to 6, with the stops and the speed settings in `eval-driven-development`.
3. **No evals yet** (Whitney): `write-evals` agrees the purpose, then the cases, before anything runs.
4. **Install** (Whitney): a script that links the four skills, and a README section.

Later, not in this spec: improving a skill directly without an assessment, and writing a new skill from scratch.

## Testing

- Each slice's eval cases are written and committed before the skill text they test, then run to see them fail. They use `claude plugin eval`.
- Headless runs can't call the question tool, so cases check that the reply asks and that nothing was changed. Grant `Write` and `Edit` in those cases, or "nothing was changed" passes for the wrong reason.
- `claude plugin eval` can start from a saved transcript (`context.history_file` in `case.yaml`), which suits the later stops. Whether its graders count tool calls from that transcript is not documented, so check before relying on it.
- Eval cases test the conversation, not a real assessment. Slices 1 and 2 each also need one recorded real run on a small skill.
- **Any run that calls a model needs the maintainer's go-ahead first.**

## Boundaries

- **Always:** ask before spending money; report cases that got worse.
- **Ask first:** changing an agreed case or check; editing the skill under assessment.
- **Never:** write inside the assessed skill's folder during steps 1 to 4a; treat an audit finding as proven; re-run until something passes.
