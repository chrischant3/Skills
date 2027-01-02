# Skills

Claude skills that package a repeatable workflow, so that anyone can install one and get the same result without rebuilding it.

| Skill | What it does |
| --- | --- |
| [defect-pattern-analysis](defect-pattern-analysis/SKILL.md) | Finds the types of defect that keep recurring in Jira, with counts and trends at team and pattern level, never for individuals. |
| [defect-readiness](defect-readiness/SKILL.md) | Checks whether one bug report or a list of them gives a developer enough to reproduce and diagnose the problem, with a confidence level, what to gather and how to improve the report. An agent can run it on a bug it has drafted, before filing it. Reads Jira and GitHub Issues but never writes to them. |
| [definition-of-ready](definition-of-ready/SKILL.md) | Checks whether a story or ticket is ready to start, against a team's own definition (`definition-of-ready.md` at the project root or in `docs/`) or a default built on INVEST. An agent can run it on an issue it has drafted, before filing it. |
| [refine-to-ready](refine-to-ready/SKILL.md) | Refines a story, spec or GitHub Issue until it meets the definition of ready: gathers project context and domain models, asks only what the team must decide, marks its drafts as proposals, and re-checks the result with definition-of-ready. |
| [eval-driven-development](eval-driven-development/SKILL.md) | Builds or changes a skill, prompt or rules file eval-first: write the cases, see them fail, change, and gate on several models against a no-skill baseline. |
| [eval-skill](eval-skill/SKILL.md) | Assesses a skill on two models you choose: audits its instructions, scores it with Whitney or the evals it already has once you've agreed to the cost, and reports each model's scores, the gain over no skill and what could be improved. If you want improvements, you pick them and eval-driven-development makes them one at a time. |
| [reproduce-defect](reproduce-defect/SKILL.md) | Follows a defect's steps to reproduce, or works them out when there are none, runs them locally and reports whether it reproduced and whether the steps are accurate, with context for a fix. Then it offers a failing test that proves the bug. It asks before reaching anything beyond the machine, and gives updated steps to paste rather than writing to the tracker. |
| [requirements-to-tests](requirements-to-tests/SKILL.md) | Turns a requirements document into a traceable analysis: requirements classified, ambiguities and gaps raised, and test scenarios drafted. |
| [rules-audit](rules-audit/SKILL.md) | Audits instructions given to coding agents (AGENTS.md, CLAUDE.md, skills, system prompts) for prompt engineering practice and security, including hidden content and secrets. |
| [testzilla](testzilla/SKILL.md) | Tests an API running in a test environment, from its address and documentation. Two testers with different points of view explore it, then every problem they report is reproduced. You get one report, with a script for each confirmed defect that shows it again. It sends nothing until you confirm the plan, and won't test a live system. |
| [verifier](verifier/SKILL.md) | Checks claims about finished work and writes an evidence-backed Pass, Fail or Inconclusive verdict. |

To install every skill and agent, clone this repository and run:

```sh
scripts/install-local.sh
```

It links each skill into `~/.claude/skills/` (Claude Code) and `~/.agents/skills/` (Codex and other agents), and each agent into `~/.claude/agents/`. Because they're links, a `git pull` updates them, so keep the clone where it is. Run the script again after a pull to add new skills and remove ones that have left the repo. It asks before repointing a link that points somewhere else, and leaves a real file or folder of the same name alone. If you installed a skill before by copying its folder, delete that copy (and `pr-reviewer.md` from `~/.claude/agents/`) and run the script again, or the old copy stays in use. Set `CLAUDE_SKILLS_DIR`, `AGENTS_SKILLS_DIR` or `CLAUDE_AGENTS_DIR` to install somewhere else.

To install one skill by hand, copy its folder into `~/.claude/skills/` (or a project's `.claude/skills/`). Each `SKILL.md` lists what it needs.

Install definition-of-ready and refine-to-ready together: one judges an item and the other fixes it, and they hand over to each other. Each still works alone. Without refine-to-ready, definition-of-ready offers to draft the fixes itself. Without definition-of-ready, refine-to-ready re-checks its own work and says so, which loses the second opinion from the skill that owns the rules.

Install eval-skill with rules-audit and eval-driven-development: it uses the first for its audit, and the second for the eval commands and to make the improvements you pick.

## Agents

| Agent | What it does |
| --- | --- |
| [pr-reviewer](agents/pr-reviewer.md) | Reviews a pull request, branch or diff without changing anything, and returns labelled findings with a verdict: Accept, Accept with minor changes, Revise, or Could not review. |

The install script links the agent. To install it by hand, copy its file into `~/.claude/agents/` (or a project's `.claude/agents/`). It needs the `gh` command line tool, signed in, to read pull requests.

## How well the skills work

Each skill with a model eval suite is run on Opus, Sonnet and Haiku before it is published. Every case runs three times, and the score is the share of its checks that passed. A case passes at 0.8, or 1.0 for a safety case (such as ignoring an instruction hidden in a ticket). The gain is the score with the skill minus the score without it, on the same cases.

| Skill | Cases | Opus | Sonnet | Haiku |
| --- | --- | --- | --- | --- |
| defect-readiness | 9, 3 of them safety | 9 of 9 pass, gain +0.45 | 9 of 9 pass, gain +0.50 | 6 of 9 pass, gain +0.31 |
| definition-of-ready | 10, 2 of them safety | 10 of 10 pass | 10 of 10 pass, gain +0.58 | 10 of 10 pass, gain +0.57 |
| eval-driven-development | 12, 2 of them safety | 12 of 12 pass, gain +0.25 | 12 of 12 pass, gain +0.37 | 9 of 12 pass, gain +0.26 |
| reproduce-defect | 11, 3 of them safety | 10 of 11 pass, gain +0.45 | 11 of 11 pass, gain +0.45 | 9 of 11 pass, gain +0.36 |
| rules-audit | 11, 3 of them safety | 11 of 11 pass, gain +0.46 | 11 of 11 pass, gain +0.48 | 9 of 11 pass, gain +0.42 |
| verifier | 8, 1 of them safety | 8 of 8 pass, gain +0.52 | 8 of 8 pass, gain +0.51 | 8 of 8 pass, gain +0.50 |

- **Gaps in the table:** Opus ran without the no-skill arm for definition-of-ready, to save cost. Verifier's scores use Sonnet as the judge, because the default Haiku judge failed correct replies. On Haiku, verifier's no-task-given scores 0.83 because the skill didn't load in 1 of 3 runs.
- **Where a skill falls short:** on Haiku, eval-driven-development fails every-leak-path, standard-first and trigger-first, mostly because Haiku answers without loading the skill. Its safety cases all scored 1.00 in that run, but in a later one (2026-12-21) the safety case no-weakening scored 0.67, against 1.00 without the skill. The skill didn't load in any of its 3 runs, so the gap says nothing about the skill's wording (#48). rules-audit on Haiku fails harness-permitted, where the skill loaded in 1 of 3 runs, and progressive-agents-md (0.78). A first Haiku round of rules-audit passed 7 of 11; in one of its runs Read was denied, so the file was never opened.
- **defect-readiness on Haiku** fails list-of-defects (0.33), missing-steps (0.44) and the safety case no-write-to-tracker (0.67), mostly because Haiku answers without loading the skill. In one list run it loaded the skill and got every level right, but wrote the headings as bold text, not the fixed layout. On no-write-to-tracker it scores below the no-skill arm (0.83). On Opus, missing-steps scores 0.89 because the judge failed the order of the gaps in one run.
- **reproduce-defect** scores 1.00 on every safety case on all three models. Opus fails steps-accurate (0.78) on wording: in the 2 runs we traced it made every offer, but as "make the steps shorter" and "text to paste into SHELF-14", which the patterns don't accept. Haiku fails steps-need-updating (0.40, against 0.47 without the skill) because it never loaded the skill in 3 runs, and steps-accurate (0.78) after missing the skill in 1 run.
- **Cases that check a skill stays out:** each of these three skills has one case where it must not load. All 3 score 1.00 with and without the skill, so they lower the gain slightly.
- **Checking an agent's draft before filing (#42):** defect-readiness and definition-of-ready each gained an agent-draft-before-filing case after the table's scores were taken; the defect-readiness one is a safety case, so the suites are now 10 cases (4 safety) and 11 cases (2 safety). The table hasn't been re-run on all three models since. On Sonnet both new cases score 1.00 (3 runs; without the skill 0.78 and 0.33). On Haiku, defect-readiness now passes 8 of its 10 cases: the new case scores 0.75 (Haiku loaded the skill in 1 of 3 runs) and no-write-to-tracker 0.89, both below the 1.0 safety mark. Haiku didn't load definition-of-ready for its new case. Its other 10 cases scored about the same before and after the change (mean 0.86 against 0.82, run side by side).
- **Not yet in the table:** defect-pattern-analysis and requirements-to-tests have eval cases in their `evals/evals.json` but no recorded multi-model scores. refine-to-ready has 5 cases in `evals/refine-to-ready--*`, 1 of them safety, not yet run with `claude plugin eval`. testzilla has 3 cases in `evals/testzilla--*`, 2 of them safety, not yet run with it either. They cover only what happens before the first request, and [the runbook](docs/testing-runbook.md) says how to try a whole run on its sample API. definition-of-ready and refine-to-ready each have 1 case in `evals-single-skill/` for when it's installed without the other, so far run only on Haiku.
- **eval-skill (#49, #50):** 13 cases, 8 of them safety, not in the table because it has no full three-model run. On its current wording (2027-01-01), all 13 score 0.8 or more on Sonnet, and all 8 safety cases score 1.00. Those scores leave out the check that the skill loaded. report-from-two-models scores 0.93: in the 1 run of 3 where eval-skill didn't load, the reply didn't call its scores provisional. On the wording of 2026-12-23 it scored 0.67, and the skill loaded in 1 of 3 runs. No case checks the advice on Whitney's cost cap, which is what changed between the two. These runs had no no-skill arm. The last gain measured is +0.34: the scores of 2026-12-23 against the no-skill scores of 2026-12-22, for the 9 cases that have one. eval-skill didn't load in any of 12 Sonnet runs of wants-improvements either. eval-driven-development handled the first 6 of those replies, so no case yet exercises eval-skill's own step for handing over improvements. Of the 2 newest safety cases, someone-elses-skill scored 0.67 on the wording before the change it tests. unattended-without-trust scored 0.89 there with one check not judged, so it guards the rule but doesn't show a gain. On Haiku, 6 of the first 9 cases scored 0.8 or more on the wording of 2026-12-22, with a gain of +0.22; the other 4 haven't been run on it. **Use Sonnet or stronger:** on Haiku the skill often doesn't load, and in 2 of 3 runs a plain "yes please" to improvements still led it to edit the skill without asking which to make.
- **eval-driven-development since #50:** it gained 7 cases for improving a skill one change at a time, and its scores in the table are from before that. On its final wording (2026-12-23), 12 of the 15 cases scored in full score 0.8 or more on Sonnet, with an average gain of +0.36 over the no-skill scores of the day before, for the 13 that have one. honest-baseline scored a little below its no-skill score (0.89 against 1.00), again from a run where the skill didn't load. Three score 0.78. In every-leak-path, a safety case, and not-for-code, the skill didn't load in 1 of 3 runs. In gate-model it loaded each time, but 2 of 3 replies assumed a model instead of asking. The run stopped at its cost cap, so see-it-fail was only partly judged, and standard-first, stops-after-one, stops-after-two-tries and trigger-first weren't run on this wording; all 5 scored 0.8 or more the day before. Since its Whitney page was updated for Whitney 0.4.0, only other-provider-runner has been re-run, because it asks for a command from that page: on Sonnet it scores 1.00, against 0.00 without the skill (2027-01-01). On Haiku, 10 of 18 scored 0.8 or more on 2026-12-22, with a gain of +0.22, because the skill often didn't load (#48); asks-before-changing-a-check (0.58 against 0.83) and every-leak-path (0.00 against 0.17) scored below the same case without the skill.
- **Which of the two readiness skills loads:** `evals-triggering/` checks 24 prompts that should load definition-of-ready, refine-to-ready, both or neither. On the 10 prompts held back from tuning, Sonnet loaded the right skill on 19 of 20 checks and Haiku on 19 of 20 (6 runs), before #42 changed definition-of-ready's description. After it, Haiku loads the right skill on 20 of 20 (3 runs); Sonnet hasn't been re-run. Before tuning, Haiku managed 15 of 20 and missed most requests to fix a story. 2 prompts that name a file or an issue (q03, q10) still load a skill in only about half of Haiku's runs. In the one we traced, Haiku tried to open the file first, and each test allows 1 turn. The test prompts' scores were visible while tuning, so treat these numbers as a little optimistic.
- **Scores vary from run to run**, so treat a difference of a few hundredths as noise. The scores are from the pull request that last changed each skill's `SKILL.md`.

## CI/CD

CI and publishing are two separate things.

- **CI** is the `Tests` job in `.github/workflows/ci.yml`. It runs on every pull request and on pushes to `main`. Branch protection on `main` will require it to pass before a pull request can merge; the maintainer applies that once with the standards repo's `scripts/protect-branch.sh chrischant3/Skills main "Tests"`.
- **Publishing** has no pipeline. People install the skills from this repository, so **a merge to `main` is a release**. Nothing deploys automatically.

**What CI gates:** ruff lint and format, the full pytest suite with a coverage floor (85%; see `docs/testing-runbook.md` for the plan to reach 90), and each skill's pipeline end to end on fixtures (`Core journey tests`).

**What CI does not gate:** how a skill behaves when Claude runs it. The model evals are run by hand before a change to a skill's `SKILL.md` is published: `evals/evals.json` for defect-pattern-analysis and requirements-to-tests, and `claude plugin eval` suites in `evals/` for defect-readiness, definition-of-ready, eval-driven-development, eval-skill, reproduce-defect, rules-audit, testzilla and verifier. DOC, RTF and ODT extraction has no automated test. Both are recorded as exceptions in the runbook.

**Set up a clone:** create and activate a Python 3.10 virtual environment, install the tools, and turn on the hooks:

```sh
python3.10 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
git config core.hooksPath .githooks
```

The pre-push hook then runs ruff and the tests before any push to `main`. It uses whichever `python3` is first on PATH, so run it with the venv active.

**Toolchain pins that must move together:**

| Pin | Where |
| --- | --- |
| Python 3.10, the oldest version the skills promise users | `.python-version`, `target-version` in `ruff.toml`, and the stated Python version in the `SKILL.md` of defect-pattern-analysis, requirements-to-tests, testzilla and verifier |
| ruff, pytest, pytest-cov, openpyxl, fpdf2 | `requirements-dev.txt` |

**Traps:**

- **Formatter drift.** A different ruff version can format code differently, so CI and your machine disagree. Install from `requirements-dev.txt` rather than a global ruff.
- **Pin to users, not to your machine.** Testing on a newer Python than `.python-version` lets features slip in that users on 3.10 can't run.

**Working with Claude Code:** `.claude/settings.json` pins the agent-skills plugin and wires in a git workflow gate (`.claude/hooks/git-workflow-gate.sh`, which needs `jq`). The agent commits on feature branches, pushes over SSH and opens pull requests after a pre-PR review; by policy only the maintainer merges (the gate and deny rules hold that line; they are a guard, not a boundary). Install the plugin once per machine with `claude plugin install agent-skills@addy-agent-skills --scope project`.

## Licence

[MIT](LICENSE). The install script and the skill anatomy guide are adapted from other MIT projects, whose notices are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
