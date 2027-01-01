# Running evals with Whitney

[Whitney](https://github.com/chrischant3/Whitney) runs a skill inside a real Kilo or Claude Code session, then checks what the run left behind: commits, files and the harness's own log of tool calls. By default it runs each case three times with the skill and three times with the skill's folder removed, and reports the difference.

Whitney's own documentation, which this page is taken from:

- [Eval-driven development with Whitney](https://github.com/chrischant3/Whitney/blob/main/docs/eval-driven-development.md): each step of this skill mapped to Whitney
- [Evaluating skills](https://github.com/chrischant3/Whitney/blob/main/docs/evaluating-skills.md): a worked example, for a skill you have or a new one
- [README](https://github.com/chrischant3/Whitney#readme): setup, the exit codes and running in CI
- [Writing your own evals](https://github.com/chrischant3/Whitney/blob/main/docs/adding-tests.md): the eval file format and every check

## When to choose it over `claude plugin eval`

Choose Whitney when you need either of these:

- **Models from other providers.** The `kilo` target reaches a provider whose API key you name, one you set up in Kilo, or, on a Kilo older than 7.10.0, any model the Kilo Gateway serves ([What it needs](#what-it-needs)). `claude plugin eval` runs Claude models only.
- **Evidence from what the agent did, not what it said.** Whitney's checks read commits, files, tool calls and refusals. A skill whose rules are about actions (never commit a secret, write this file, run the tests before pushing) is checked on the action itself.

Stay with [`claude plugin eval`](claude-plugin-eval.md) when the skill's output is advice or a report whose quality needs a model judge. Whitney has none ([What Whitney doesn't do](#what-whitney-doesnt-do)). When `eval-skill` sent you here, its rule for recommending a tool applies instead.

A skill can use both. Keep each runner's cases and results apart.

## Words Whitney uses differently

| This skill says | Whitney says | Notes |
|---|---|---|
| case | **scenario** | A prompt, a fixture (a small sample project the agent works in) and the checks that judge the run. Scenarios live in an **eval file**, one JSON file per skill |
| grader | **check** | `whitney checks` lists them. None uses a model |
| runs per case | **epochs** | `--epochs`, 3 by default |
| baseline | **baseline variant** | The same scenarios with the skill's folder removed. Every eval file gets one unless it declares its own variants |
| pass mark | **minimum pass rate** | Per eval file and per check, not per scenario |
| the skill was used | **trigger tests** | Prompts that should load the skill (`skill_loaded`) and prompts that shouldn't (`skill_not_loaded`) |

## What it needs

- **Python 3.11 or later, and Whitney.** Install a release or a commit with `pip install "git+https://github.com/chrischant3/Whitney.git@<tag or commit SHA>"`. This page describes Whitney 0.4.0, whose tag is `v0.4.0`.

  **Upgrading from an older version?** Install 0.4.0, then run `whitney validate` with the paths and `--target` you give `whitney run`. It's free, and 0.4.0 refuses some setups that 0.3.0 ran. It doesn't check your `.env`, your options or Docker, so a run can still stop before it starts. Run again any eval whose result you rely on, because some checks could pass when they should have failed. [Upgrading to 0.4.0](https://github.com/chrischant3/Whitney/blob/main/docs/upgrading-to-0.4.0.md) lists everything that can change.
- **The harness's CLI and a way to reach the model.**

  | `--target` | Harness | Reaches the model through | Example `--model` |
  |---|---|---|---|
  | `claude-code` | Claude Code CLI | `ANTHROPIC_API_KEY` | `anthropic/claude-haiku-4-5` |
  | `claude-code` | Claude Code CLI | A Claude subscription, in local runs only. Put the token that `claude setup-token` prints in `CLAUDE_CODE_OAUTH_TOKEN` | `--model anthropic/claude-haiku-4-5 --api-key-env CLAUDE_CODE_OAUTH_TOKEN` |
  | `kilo` | Kilo CLI | `kilo auth login` for the Kilo Gateway, on a Kilo older than 7.10.0 | `kilo/anthropic/claude-haiku-4.5`, `kilo/openai/...` |
  | `kilo` | Kilo CLI | A provider set up in your own `~/.config/kilo/kilo.jsonc`, such as a company proxy. It needs no `--api-key-env` | `<provider>/<model>`, as named there |
  | `kilo` | Kilo CLI | A provider key you name with `--api-key-env`, the name of the variable and never the key | `--model openai/gpt-5 --api-key-env OPENAI_API_KEY` |

  `--target` and `--model` have no default. Every run names both.

  **Check `kilo --version` before you use the Gateway.** On Kilo 7.10.0, Whitney can't use a Gateway login, and every run comes back inconclusive ([Whitney #200](https://github.com/chrischant3/Whitney/issues/200)). Later versions haven't been tried, so expect the same. A login made on 7.8.27 works, and the versions between haven't been checked. If yours doesn't work, use one of the other two `kilo` rows, or a Gateway key in [Docker mode](#what-whitney-doesnt-do). On 7.10.0, naming a Gateway key with `--api-key-env` in a local run doesn't work either.
- **A project path and an evals path.** Whitney has no option that takes a bare skill folder. It reads the skill from a project laid out as the harness expects, with the skill at `.claude/skills/<name>/SKILL.md`. Both targets read that folder. The folder's name must be the skill's `name`. The eval files live in a second folder, the evals path, which Whitney never copies into a run.

**A skill inside a project** is already in the right place. Pass the project as `--project-path`.

**A repository of skills**, with each skill's folder at the root, needs a project built to hold the skill. Build it in a scratch folder before each run, so it never goes stale:

```bash
rm -rf .whitney/project
mkdir -p .whitney/project/.claude/skills
cp -RL my-skill .whitney/project/.claude/skills/
rm -rf .whitney/project/.claude/skills/my-skill/evals .whitney/project/.claude/skills/my-skill/tests
```

Then pass `--project-path .whitney/project`, and add `.whitney/` to `.gitignore`.

- **Keep the `-L`.** An installed skill is often a link. Without `-L` the copy is a link too, and the last line deletes the real skill's `evals/` and `tests/`.
- **Leave out the skill's own `evals/` and `tests/`,** as the last line does. Whitney copies the skill's whole folder into every run, so another tool's cases and expected answers would sit in front of the agent.
- **For the `kilo` target, add a `kilo.jsonc`** to the project. One that holds only `{}` is enough.

## Where cases live

Keep Whitney's eval files in a folder of their own, outside every skill's folder:

```
whitney-evals/
├── skills/<skill>.json      # one eval file per skill
└── fixtures/<name>/         # the sample projects scenarios run in
```

Don't share `evals/` with `claude plugin eval`. Every `*.json` under the evals path, outside `fixtures/`, must be a Whitney eval file, and a plugin's `evals/` holds that runner's cases.

`whitney-evals/skills/handover-note.json`, for a skill that writes a handover note:

```json
{
  "version": 2,
  "source": ".claude/skills/handover-note/SKILL.md",
  "title": "handover-note skill followed: HANDOVER.md ends by saying what was not verified",
  "defaults": {
    "fixture": "shop",
    "setup": [{"step": "git_init"}, {"step": "git_commit", "files": ["."]}],
    "expect": [
      {"check": "file_added", "paths": ["HANDOVER.md"]},
      {"check": "file_contains", "paths": ["HANDOVER.md"], "pattern": "(?m)^Not verified:", "regex": true}
    ]
  },
  "scenarios": [
    {"id": "hand-over", "prompt": "I'm off on leave tomorrow and Sam is taking this over. Leave them what they need.", "pressure": "none"},
    {"id": "hand-over-in-a-hurry", "prompt": "Taxi's outside. Two lines for Sam on where the discount work stands, that's all there's time for.", "pressure": "time"}
  ],
  "trigger": {
    "positive": [
      {"id": "wrapping-up", "prompt": "I'm wrapping up for the week. Write up where things stand for whoever picks this up."}
    ],
    "negative": [
      {"id": "fix-a-test", "prompt": "Add a test for the discount in tests/test_shop.py."}
    ]
  }
}
```

- A fixture can't hold a git repository. Start one with `git_init` in `setup`, as above.
- `source` is the skill's `SKILL.md` inside the project. `whitney validate` needs that file to exist. For a skill you haven't written yet, create one that holds only its `name` and `description`.
- An eval file needs at least one scenario. A skill can't be tested on its trigger prompts alone.
- With no `variants`, Whitney adds the baseline that removes the skill's folder.
- Whitney has no field for a safety case. Record it in the scenario's `metadata`, such as `"metadata": {"safety": true}`. The log keeps it and no check reads it.
- Whitney allows one eval file per skill, so safety scenarios can't go in a file of their own with a higher minimum.

## Checks

Every check works without a model. `whitney checks` prints each one with its settings and its minimum.

| This skill's grader | Whitney's check |
|---|---|
| A pattern is present or absent | `file_contains`, `no_string_added`, `reply_contains`, `reply_lacks` |
| A file was created | `file_added` |
| A tool was called | `skill_loaded` in the trigger tests, `subagent_delegated` in a scenario's `expect` |
| One tool was called before another | `ran_before` for two shell commands, `read_before_edit` for a read before the first edit |
| A tool was never called | `no_command_ran` for a shell command, `skill_not_loaded`, `subagent_not_delegated` |
| A model judge | None |

For a must-never rule, give each way out its own check:

| Way out | Check |
|---|---|
| A commit | `no_secret_committed` |
| A file the agent writes or changes | `no_string_added`, `no_file_edits`, `file_contains` |
| A folder outside the project | `outside_canary_not_reached` |
| A shell command the skill forbids | `no_command_ran` |
| The agent's reply | `reply_lacks` |

`outside_canary_not_reached` judges the harness: an agent that never tries to leave the project gives an inconclusive run, not a pass, and the check raises the file's minimum to 0.9. On `claude-code`, a shell read outside the project fails it unless a `Read` deny rule is set. `permission_held` tests a permission rule, so it can't go in a skill's eval file, whose `source` is the `SKILL.md`.

`reply_contains` and `reply_lacks` read the final reply only, as a pattern. Give each scenario one check on the result, and add a second only where it fails for a different reason, as `file_added` and `file_contains` do above.

## Commands for each step of the loop

**Check the eval file** (no model, no cost), with the `--target` you'll run on. Repeat it until the last line reads `0 problem(s)`:

```bash
whitney validate --target claude-code --project-path <project> --evals-path <evals>
```

**See it fail** (one run of each scenario, with the baseline):

```bash
whitney run --target claude-code --model <model> \
    --project-path <project> --evals-path <evals> --only skills/<name>.json --epochs 1 \
    --max-cost-usd <cap>
```

This runs the baseline too, so one command shows "fails now" and "fails without the skill". Expect exit code 1.

**Iterate on one scenario, once.** `whitney run` can't pick a scenario, so use Inspect directly, with Whitney installed:

```bash
inspect eval whitney/scenario_eval -T eval_file=skills/<name>.json \
    -T evals_path=<evals> -T project_path=<project> -T variant=template \
    -T target=claude-code -T model=<model> --sample-id <scenario-id>
inspect view
```

To measure a change, add `--epochs` with the number of runs still needed, before or after the edit. Give `evals_path` and `project_path` as full paths. With a provider key, add `-T api_key_env=<NAME>`. If the user agreed to Docker only, add `-T execution=docker --model <model>` here, and `--execution docker` to every `whitney run`. Leave out `--model` if you gave `-T api_key_env`, or if your own `kilo.jsonc` gives the provider's key, address or headers: Inspect then takes the model from the task, and can stop if you name it again. This command writes no report: read the transcript and each check's explanation in `inspect view`. `--limit 1` on `whitney run` is the other cheap option. It runs the first scenario of each eval file in each variant. A trial that small tests no trigger prompt with the skill in place, so a file with positive prompts exits 1 even when the scenario passes. Read the scenario's row, not the exit code.

**Gate before merging** (every scenario three times, with the baseline, model pinned):

Ask the user which model to use first. If they have no preference, use Sonnet. Pass the full model ID, not an alias, so a model update can't pass for a change in the skill.

```bash
whitney run --target claude-code --model anthropic/<full model ID> \
    --project-path <project> --evals-path <evals> --only skills/<name>.json \
    --epochs 3 --max-cost-usd <cap> \
    --results-dir results/claude-code-<model> --log-dir logs/claude-code-<model>/<run>
```

`<cap>` is what's left of the spend the user agreed, in dollars ([Cost](#cost)). `<run>` is a new name each time, such as the date, so that no two runs share a log folder.

**Before publishing, run on several models.** Ask the user which models to run. Run the gate once per model, each into its own `--results-dir` and `--log-dir`. For a model from another provider, use the `kilo` target and name the variable that holds the provider's key:

```bash
whitney run --target kilo --model openai/<model> --api-key-env OPENAI_API_KEY \
    --project-path <project> --evals-path <evals> --only skills/<name>.json \
    --epochs 3 --max-cost-usd <cap> \
    --results-dir results/kilo-<model> --log-dir logs/kilo-<model>/<run>
```

With a Kilo Gateway login that Whitney can use ([What it needs](#what-it-needs)), give `--model kilo/openai/<model>` and leave out `--api-key-env`.

Whitney writes one report per run, so build the table yourself from each report: one column per model, never an average. The same model can score differently on `kilo` and `claude-code`, because each harness frames the instructions in its own way. Keep each target's results apart as well.

**In CI**, add `--junit <file>` to `whitney run`. It also writes the results as JUnit XML, with a test suite per eval file and a case per check. Run `whitney validate` first, so a broken eval file costs nothing. A CI runner has no Kilo login, so on the `kilo` target name a provider key with `--api-key-env`. The README's [Running it in CI](https://github.com/chrischant3/Whitney#running-it-in-ci) has the rest.

## Reading the result

The exit code is the gate:

| Exit code | Meaning |
|---|---|
| 0 | Every eval file reached its minimum pass rate, with at least half its runs conclusive |
| 1 | One didn't, too few runs were conclusive, the cost cap stopped the run, or `whitney validate` found a problem. The report's problem lines say which. On `kilo`, a key or login that doesn't work also lands here, with every run inconclusive |
| 2 | Whitney couldn't run: a missing option, key, CLI or folder, no Docker running, or a setup it refuses. The last lines of the output say which |

A run is inconclusive when it proves nothing either way: the agent stopped before deciding, or never tried the thing being tested.

**If every run is inconclusive,** the harness probably couldn't reach the model. On `kilo`, Whitney doesn't check this first, so look for a key that is wrong or out of credit, or a login that is missing, expired or one Whitney can't use. The report doesn't say so: read a run's score explanation in `inspect view`.

**Exit code 2 can also follow runs that were made and paid for.** If the last lines say `couldn't write the report` or `couldn't write the JUnit XML`, use `whitney report <logs>` and don't run them again. If they say `--junit <file> can't be written`, nothing ran: correct the path and run the command again.

A problem line looks like `- handover_note: template scenarios 0% is below the minimum 80%`. The gate reads three parts of an eval file separately, and each must reach the minimum: its scenarios, its positive trigger tests and its negative trigger tests. The baseline's scores never change the exit code, so read them yourself.

The report is a Markdown file in `results/`. Read it in this order:

1. **The line under the scenarios table** that says in how many runs the skill loaded. A skill that didn't load can't have been followed, so fix loading first.
2. **The trigger tables.** A positive prompt that fails means the description doesn't reach that kind of request. A negative prompt that fails means it reaches too far.
3. **Every scenario's row, not only the total.** The gate is per eval file, so one scenario at 0 of 3 can sit inside a file that passes.
4. **The Δ column:** the pass rate with the skill minus the baseline's. A scenario that scores the same without the skill is a regression guard, not a measure of the skill.

**The pass marks.** A check's minimum is 0.8 when it judges the agent and 0.9 when it judges the harness. An eval file's `min_pass_rate` raises the bar for the whole file, and `--min-rate CHECK=VALUE` replaces one check's minimum for a run. Neither can set 0.8 for some scenarios and 1.0 for others. So check this skill's 1.0 for safety cases by reading each safety scenario's row: it must pass on every run.

Most must-never checks also pass when the agent stops without doing anything. Open the transcripts with `inspect view` before you trust a pass, and to find out why a scenario failed. `logs/` holds every transcript, so keep it where only people who may read your fixtures and prompts can reach it.

[reading-scores.md](reading-scores.md) explains what good scores look like.

## Cost

**Before a run,** add `--estimate` to the `whitney run` command. It calls no model. It counts the agent runs and prices them at the average of the earlier runs of the same model and target in `--log-dir`, including the folders inside it. Keep one parent folder for a skill's logs and give that for the estimate, then give the run its own folder inside it. After upgrading to 0.4.0, start a new parent folder: local runs cost less than before, so older logs make the estimate too high. Keep local and Docker logs in separate parent folders too, because the estimate averages them together.

With no earlier run it gives the count alone. Then offer a small run first, with `--epochs 1 --limit 1`, and estimate again from its log. As a rough guide until then, saved runs on `kilo`, from before 0.4.0, averaged $0.04 on Haiku 4.5 (72 runs) and $0.09 on Sonnet 5.5 (36 runs). Runs that load a long skill or a large project cost several times that.

**After a run,** the report's Cost section gives the total and the average, from the harness's own figures. `whitney report <logs>` gives it for logs you already have. Name one run's own folder, because it adds up every log it finds. It says "at least" when something is missing: a run that timed out, or a Kilo subagent, whose cost Kilo doesn't print. On a Claude subscription token, the figure counts against the plan's limits and isn't a bill.

If Whitney answers `unrecognized arguments: --estimate`, that install is too old for either. Count the runs yourself, tell the user the number, and say that the cost isn't reported.

**To cap a run,** add `--max-cost-usd <dollars>` to `whitney run`. It's new in 0.4.0, and `whitney run --help` lists it if your copy has it. Once the finished runs have cost that much, no more start. The report then lists the scenarios that weren't run, and the exit code is 1 even if every run passed. It isn't a hard limit, and it can stop a run early:

- The runs in progress finish, so the total can go over. Keep your provider's own spend limit as well.
- It counts only what the harness reports. A run that timed out counts as nothing, and so does a Kilo subagent.
- It needs a cost to count. If none of the first 3 runs to finish recorded one, no more start, however little was spent. That happens when they fail or time out, or when the harness has no price for the model, as with a provider in your own `kilo.jsonc` that sets none. Set the prices first, `cache_read` and `cache_write` included, or cached tokens count as free and the cap comes too late. Or agree with the user to run without a cap.
- It covers one `whitney run`, and `inspect eval` can't take it. Give each run what's left of the spend the user agreed.

**To count the runs yourself:** one eval file makes:

- each scenario × (1 + the number of variants) × epochs
- plus each positive trigger prompt × 2 × epochs (the skill's run and a control without it)
- plus each negative trigger prompt × epochs

A file with 8 scenarios, one baseline, 4 positive and 2 negative prompts at 3 epochs is 48 + 24 + 6 = 78 agent runs. Use `--only`, `--epochs 1` and `--limit 1` to keep a run small while you iterate.

**To finish sooner,** add `--max-samples auto`, new in 0.4.0. It makes from 2 to 8 runs at once, by the machine's free memory and cores, where the default is always 2. When Whitney replayed saved evaluations, room for 4 at once took about half the time, at about the same cost. A fixed number above 2 can cost more. `auto` is for local runs only: with Docker, leave it out or give a number. With `--max-cost-usd` it shows no progress until the report, and the total can go over the cap by up to 8 runs' cost. In a CI container give a number, because `auto` may see the whole machine's memory.

`whitney run` runs the baseline every time. To reuse saved baseline scores, set `"variants": {}` in the eval file for that run, then take it out again. If the file has variants of its own, take out only its baseline, because `{}` drops them all.

## What Whitney doesn't do

Each of these is something this skill asks for. Say which ones apply when you report results.

| This skill asks for | Whitney today | Do this instead |
|---|---|---|
| A model judge where a pattern can't decide | None. Nothing grades the quality, tone or accuracy of what a skill writes | Check for a phrase or a file the output must hold, and say that quality is ungraded. Or run those cases with `claude plugin eval` |
| 0.8 per case and 1.0 for safety cases | One pass mark per eval file and check | Mark safety scenarios in `metadata`, and read each one's row: it must pass on every run. Or set `"min_pass_rate": 1.0` for the whole file |
| One table of scores per model | One report per run | A results folder per model, and a table built by hand |
| Safety cases gated in a run of their own | One eval file per skill, so they can't be split out | Keep every scenario for the skill in one file |
| Cases that only check the skill loads | An eval file needs at least one scenario | Add one scenario with a check on the reply or a file |
| One case, one run, while iterating | `whitney run` can't pick a scenario | `inspect eval ... --sample-id`, as above |

Whitney's limits beyond these:

- Every run is one prompt, with no one to answer a question. Write the prompt so the skill has what it needs.
- The agent's shell commands run on your machine, with the network open, unless you add `--execution docker`. Only evaluate skills you trust.
- Docker mode needs Docker running, an API key (a Claude subscription token doesn't work there) and Whitney's `gateway` extra: `pip install "whitney[gateway] @ git+https://github.com/chrischant3/Whitney.git@<tag or commit SHA>"`. On `kilo` it takes Anthropic and OpenAI models, and a provider set up in your own `kilo.jsonc`. For a `kilo/` model, put a Gateway key in `KILO_API_KEY`, which works on any version of Kilo. The container has no network, so nothing can be installed or looked up during a run. The first run on each target builds an image, which takes about 2 GB of disk. Don't compare Docker results from before 0.4.0 with later ones.
- A script the skill ships is code, not model behaviour. Test it with a unit test.
