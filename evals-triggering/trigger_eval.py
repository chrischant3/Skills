"""Measure how often each skill's description makes Claude load it, for a set of prompts.

skill-creator's run_eval.py puts a temporary copy of the skill next to the installed one.
With the same description, Claude loads the installed copy, so every prompt scores as not
triggered. This runner uses claude plugin eval instead: its sandbox loads only the plugin
under test (plus built-in skills), so nothing installed competes.

It builds a throwaway plugin holding a candidate description for each skill, with one case
per prompt in evals-triggering/trigger-sets/<skill>.json. Each case runs 1 turn and checks, for each
skill, whether Skill was called with its name.

    python evals-triggering/trigger_eval.py --model haiku --runs 3
    python evals-triggering/trigger_eval.py --candidates candidates.json --model sonnet

--candidates is a JSON object of {skill: description}; skills it leaves out keep their
current description. The plugin is built outside the repo, because claude plugin eval .
also loads plugins nested inside it.
"""

import argparse
import json
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SETS = HERE / "trigger-sets"
SKILLS = ["definition-of-ready", "refine-to-ready"]
TEST_SHARE = 0.4


def load_sets(skills: list[str]) -> dict[str, list[dict]]:
    return {s: json.loads((SETS / f"{s}.json").read_text()) for s in skills}


def current_descriptions(skills: list[str]) -> dict[str, str]:
    descriptions = {}
    for skill in skills:
        front = re.match(
            r"---\n(.*?)\n---", (ROOT / skill / "SKILL.md").read_text(), re.S
        )
        folded = front and re.search(
            r"^description: >-\n((?:  .*\n?)+)", front[1] + "\n", re.M
        )
        if not folded:
            raise ValueError(f"{skill}/SKILL.md: expected a `description: >-` block")
        descriptions[skill] = " ".join(folded[1].split())
    return descriptions


def labels(sets: dict[str, list[dict]]) -> dict[str, dict[str, bool]]:
    """{case name: {skill: should it trigger}}, with prompts numbered in file order."""
    if len({tuple(item["query"] for item in v) for v in sets.values()}) > 1:
        raise ValueError(
            "the trigger sets must list the same prompts in the same order"
        )
    skills = list(sets)
    count = len(sets[skills[0]])
    return {
        f"q{i:02}": {s: sets[s][i]["should_trigger"] for s in skills}
        for i in range(count)
    }


def grader(skill: str, should_trigger: bool) -> dict:
    # max alone keeps the default min of 1, so a should-not check needs both.
    limit = {"min": 1} if should_trigger else {"min": 0, "max": 0}
    return {
        "type": "tool_used",
        "name": skill,
        "tool": "Skill",
        "input_match": skill,
        **limit,
    }


def build_plugin(out: Path, descriptions: dict[str, str], sets: dict) -> Path:
    if out.resolve().is_relative_to(ROOT):
        raise ValueError(f"build the plugin outside the repo, not in {out}")
    (out / ".claude-plugin").mkdir(parents=True)
    manifest = {
        "name": "trigger-eval",
        "version": "0.0.0",
        "description": "trigger eval",
    }
    (out / ".claude-plugin/plugin.json").write_text(json.dumps(manifest) + "\n")
    for skill, description in descriptions.items():
        # Only the description matters. The body stops a loaded skill doing any work.
        skill_md = f"---\nname: {skill}\ndescription: {json.dumps(description)}\n---\n\nReply only with: loaded.\n"
        (out / "skills" / skill).mkdir(parents=True)
        (out / "skills" / skill / "SKILL.md").write_text(skill_md)
    queries = next(iter(sets.values()), [])
    for (name, by_skill), item in zip(labels(sets).items(), queries):
        # JSON is valid YAML, so each case file is written as one JSON document.
        case = {
            "schema_version": "1.1",
            "name": name,
            "execution": {
                "prompt": item["query"],
                "max_turns": 1,
                "timeout_seconds": 120,
                "allowed_tools": ["Skill"],
            },
            "graders": [grader(s, should) for s, should in by_skill.items()],
        }
        (out / "evals" / name).mkdir(parents=True)
        (out / "evals" / name / "case.yaml").write_text(
            json.dumps(case, indent=2) + "\n"
        )
    return out


def trigger_rates(result: dict, labels: dict) -> dict[str, dict[str, float]]:
    """Share of runs in which each skill fired, for each prompt."""
    rates = {}
    for case in result["cases"]:
        runs = case["arms"]["with"]
        by_skill = {}
        for skill, should in labels[case["name"]].items():
            passed = [
                g["passed"] for r in runs for g in r["graders"] if g["name"] == skill
            ]
            # A passed min-1 check means it fired; a passed max-0 check means it didn't.
            fired = [p == should for p in passed]
            if fired:
                by_skill[skill] = sum(fired) / len(fired)
        # A case cut short (an error, the cost cap) has no results; leave it out.
        if len(by_skill) == len(labels[case["name"]]):
            rates[case["name"]] = by_skill
    return rates


def split(labels: dict) -> tuple[list[str], list[str]]:
    """A fixed train/test split that keeps the mix of labels in each half."""
    groups = {}
    for name, by_skill in labels.items():
        groups.setdefault(tuple(by_skill.values()), []).append(name)
    train, test = [], []
    rng = random.Random(27)
    for names in groups.values():
        names = sorted(names)
        rng.shuffle(names)
        cut = round(len(names) * TEST_SHARE)
        test += names[:cut]
        train += names[cut:]
    return sorted(train), sorted(test)


def score(rates: dict, labels: dict, names: list[str], skill: str) -> dict[str, float]:
    names = [n for n in names if n in rates]
    fired = {n for n in names if rates[n][skill] >= 0.5}
    wanted = {n for n in names if labels[n][skill]}
    hits = len(fired & wanted)
    correct = sum((n in fired) == (n in wanted) for n in names)
    return {
        "recall": hits / len(wanted) if wanted else 1.0,
        "precision": hits / len(fired) if fired else 1.0,
        "accuracy": correct / len(names),
    }


def both_prompts(labels: dict) -> list[str]:
    return [n for n, by_skill in labels.items() if all(by_skill.values())]


def either_fired(rates: dict, name: str) -> bool:
    return any(rate >= 0.5 for rate in rates.get(name, {}).values())


def check_candidates(candidates: dict) -> None:
    unknown = sorted(set(candidates) - set(SKILLS))
    if unknown:
        raise ValueError(f"candidates name skills that aren't evaluated: {unknown}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--candidates", type=Path, help="JSON of {skill: description}")
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--max-cost-usd", default="3")
    parser.add_argument("--out", type=Path, help="write the full report as JSON")
    args = parser.parse_args()

    descriptions = current_descriptions(SKILLS)
    if args.candidates:
        candidates = json.loads(args.candidates.read_text())
        check_candidates(candidates)
        descriptions |= candidates
    sets = load_sets(SKILLS)
    work = Path(tempfile.mkdtemp(prefix="trigger-eval-"))
    plugin = build_plugin(work / "plugin", descriptions, sets)
    raw = work / "result.json"
    flags = f"--ablation none --runs {args.runs} --model {args.model} --trust-plugin"
    flags += f" --no-publish --max-cost-usd {args.max_cost_usd} -j 4"
    command = ["claude", "plugin", "eval", str(plugin), *flags.split()]
    # stdout is kept for this script's own JSON.
    done = subprocess.run([*command, "--json", str(raw)], stdout=sys.stderr)
    if not raw.is_file():
        sys.exit(
            f"claude plugin eval wrote no results (exit {done.returncode}); see above"
        )
    result = json.loads(raw.read_text())
    marks = labels(sets)
    rates = trigger_rates(result, marks)
    train, test = split(marks)
    report = {
        "model": args.model,
        "runs": args.runs,
        "cost_usd": result.get("costUsd"),
        "descriptions": descriptions,
        "scores": {
            s: {
                "train": score(rates, marks, train, s),
                "test": score(rates, marks, test, s),
            }
            for s in SKILLS
        },
        "both_skills": {n: either_fired(rates, n) for n in both_prompts(marks)},
        "missing": sorted(set(marks) - set(rates)),
        "work_dir": str(work),
        "rates": rates,
        "split": {"train": train, "test": test},
    }
    if args.out:
        args.out.write_text(json.dumps(report, indent=2) + "\n")
    json.dump(
        {k: report[k] for k in ("cost_usd", "scores", "both_skills", "missing")},
        sys.stdout,
        indent=2,
    )
    print()


if __name__ == "__main__":
    main()
