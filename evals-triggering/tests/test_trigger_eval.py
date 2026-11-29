"""Checks for the trigger eval runner. No model and no network: claude is never run here."""

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
SPEC = importlib.util.spec_from_file_location("trigger_eval", HERE / "trigger_eval.py")
te = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(te)

SKILLS = ["definition-of-ready", "refine-to-ready"]


def test_the_trigger_sets_label_the_same_prompts_for_both_skills():
    sets = te.load_sets(SKILLS)
    queries = [[item["query"] for item in sets[s]] for s in SKILLS]
    assert queries[0] == queries[1]
    assert len(queries[0]) == 24


def test_the_current_descriptions_come_from_each_skills_frontmatter():
    descriptions = te.current_descriptions(SKILLS)
    for skill in SKILLS:
        assert descriptions[skill].startswith(("Checks", "Refines"))
        assert "\n" not in descriptions[skill]
        assert len(descriptions[skill]) < 1024


def test_the_plugin_holds_each_candidate_description_as_a_skill(tmp_path):
    descriptions = {"definition-of-ready": "Judges it.", "refine-to-ready": "Fixes it."}
    te.build_plugin(tmp_path, descriptions, te.load_sets(SKILLS))
    for skill, description in descriptions.items():
        text = (tmp_path / "skills" / skill / "SKILL.md").read_text()
        assert f"name: {skill}\n" in text
        assert (
            json.dumps(description) in text
        )  # quoted, so a colon can't break the YAML
    manifest = json.loads((tmp_path / ".claude-plugin/plugin.json").read_text())
    assert manifest["name"] == "trigger-eval"


def test_each_prompt_becomes_a_case_that_checks_both_skills(tmp_path):
    sets = te.load_sets(SKILLS)
    te.build_plugin(tmp_path, dict.fromkeys(SKILLS, "x"), sets)
    cases = sorted((tmp_path / "evals").iterdir())
    assert len(cases) == 24
    first = json.loads((cases[0] / "case.yaml").read_text())
    assert first["execution"]["max_turns"] == 1
    assert first["execution"]["prompt"] == sets[SKILLS[0]][0]["query"]
    assert [g["name"] for g in first["graders"]] == SKILLS


def test_should_and_should_not_become_min_and_max_on_the_skill_check():
    assert te.grader("refine-to-ready", True) == {
        "type": "tool_used",
        "name": "refine-to-ready",
        "tool": "Skill",
        "input_match": "refine-to-ready",
        "min": 1,
    }
    # max alone keeps the default min of 1, which no run can meet.
    should_not = te.grader("refine-to-ready", False)
    assert (should_not["min"], should_not["max"]) == (0, 0)


def fake_result(passes):
    """An eval result where passes[case][skill] lists each run's grader outcome."""
    return {
        "cases": [
            {
                "name": case,
                "arms": {
                    "with": [
                        {
                            "graders": [
                                {"name": s, "passed": p[i]} for s, p in by_skill.items()
                            ]
                        }
                        for i in range(len(next(iter(by_skill.values()))))
                    ]
                },
            }
            for case, by_skill in passes.items()
        ]
    }


def test_trigger_rates_turn_check_results_back_into_did_it_fire():
    result = fake_result({"q00": {"definition-of-ready": [True, True, False]}})
    labels = {"q00": {"definition-of-ready": True}}
    assert te.trigger_rates(result, labels) == {"q00": {"definition-of-ready": 2 / 3}}

    labels = {
        "q00": {"definition-of-ready": False}
    }  # a passed max-0 check means it didn't fire
    assert te.trigger_rates(result, labels) == {"q00": {"definition-of-ready": 1 / 3}}


def test_the_split_is_fixed_and_keeps_both_kinds_of_prompt_in_each_half():
    labels = te.labels(te.load_sets(SKILLS))
    train, test = te.split(labels)
    assert (train, test) == te.split(labels)
    assert not set(train) & set(test) and len(train) + len(test) == 24
    for skill in SKILLS:
        for half in (train, test):
            kinds = {labels[q][skill] for q in half}
            assert kinds == {True, False}, f"{skill} needs both kinds in every half"


def test_scores_count_a_prompt_as_triggered_at_half_its_runs_or_more():
    labels = {
        "q00": {"definition-of-ready": True},
        "q01": {"definition-of-ready": True},
        "q02": {"definition-of-ready": False},
        "q03": {"definition-of-ready": False},
    }
    rates = {
        "q00": {"definition-of-ready": 1.0},
        "q01": {"definition-of-ready": 1 / 3},
        "q02": {"definition-of-ready": 0.5},
        "q03": {"definition-of-ready": 0.0},
    }
    score = te.score(rates, labels, list(labels), "definition-of-ready")
    assert score == {"recall": 0.5, "precision": 0.5, "accuracy": 0.5}


def test_a_both_skills_prompt_passes_if_either_skill_fires():
    labels = {"q03": {"definition-of-ready": True, "refine-to-ready": True}}
    assert te.both_prompts(labels) == ["q03"]
    rates = {"q03": {"definition-of-ready": 0.0, "refine-to-ready": 2 / 3}}
    assert te.either_fired(rates, "q03")


def test_it_refuses_to_build_the_plugin_inside_the_repo():
    with pytest.raises(ValueError, match="outside the repo"):
        te.build_plugin(HERE / "build", {}, {})
    assert not (HERE / "build").exists()


def test_a_case_with_no_results_is_left_out_not_a_crash():
    result = fake_result({"q00": {"definition-of-ready": [True]}})
    result["cases"].append({"name": "q01", "arms": {"with": [{"graders": []}]}})
    labels = {
        "q00": {"definition-of-ready": True},
        "q01": {"definition-of-ready": True},
    }
    assert te.trigger_rates(result, labels) == {"q00": {"definition-of-ready": 1.0}}


def test_scores_use_only_the_prompts_that_have_results():
    labels = {
        "q00": {"definition-of-ready": True},
        "q01": {"definition-of-ready": False},
    }
    rates = {"q00": {"definition-of-ready": 1.0}}
    score = te.score(rates, labels, ["q00", "q01"], "definition-of-ready")
    assert score == {"recall": 1.0, "precision": 1.0, "accuracy": 1.0}


def test_trigger_sets_must_list_the_same_prompts_in_the_same_order():
    a = [
        {"query": "one", "should_trigger": True},
        {"query": "two", "should_trigger": False},
    ]
    with pytest.raises(ValueError, match="same prompts"):
        te.labels({"definition-of-ready": a, "refine-to-ready": a[::-1]})


def test_candidates_must_name_one_of_the_skills():
    with pytest.raises(ValueError, match="refine-to-reedy"):
        te.check_candidates({"refine-to-reedy": "Fixes it."})
    te.check_candidates({"refine-to-ready": "Fixes it."})


def test_an_unreadable_description_names_the_skill(tmp_path, monkeypatch):
    (tmp_path / "some-skill").mkdir()
    (tmp_path / "some-skill" / "SKILL.md").write_text(
        "---\nname: x\ndescription: one line\n---\n"
    )
    monkeypatch.setattr(te, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="some-skill.*description: >-"):
        te.current_descriptions(["some-skill"])


def run_main(monkeypatch, tmp_path, argv, write_result):
    """Run main() with a stand-in for claude plugin eval."""

    def fake_eval(command, **_):
        if write_result:
            names = list(te.labels(te.load_sets(SKILLS)))[:20]  # 4 prompts unfinished
            passes = {n: dict.fromkeys(SKILLS, [True]) for n in names}
            Path(command[command.index("--json") + 1]).write_text(
                json.dumps({**fake_result(passes), "costUsd": 0.01})
            )
        return type("Done", (), {"returncode": 0 if write_result else 1})()

    monkeypatch.setattr(te.subprocess, "run", fake_eval)
    monkeypatch.setattr(te.tempfile, "mkdtemp", lambda prefix: str(tmp_path))
    monkeypatch.setattr(te.sys, "argv", ["trigger_eval.py", *argv])
    te.main()


def test_a_run_reports_scores_and_the_prompts_it_did_not_finish(
    monkeypatch, tmp_path, capsys
):
    out = tmp_path / "report.json"
    run_main(monkeypatch, tmp_path, ["--out", str(out)], write_result=True)
    printed = json.loads(capsys.readouterr().out)
    assert printed["missing"] == ["q20", "q21", "q22", "q23"]
    assert set(printed["scores"]) == set(SKILLS)
    report = json.loads(out.read_text())
    assert report["descriptions"] == te.current_descriptions(SKILLS)
    assert report["work_dir"] == str(tmp_path)


def test_candidates_replace_only_the_skills_they_name(monkeypatch, tmp_path):
    candidates = tmp_path / "candidates.json"
    candidates.write_text(json.dumps({"refine-to-ready": "Fixes it."}))
    out = tmp_path / "report.json"
    args = ["--candidates", str(candidates), "--out", str(out)]
    run_main(monkeypatch, tmp_path, args, write_result=True)
    descriptions = json.loads(out.read_text())["descriptions"]
    assert descriptions["refine-to-ready"] == "Fixes it."
    current = te.current_descriptions(SKILLS)["definition-of-ready"]
    assert descriptions["definition-of-ready"] == current


def test_a_failed_eval_says_so(monkeypatch, tmp_path):
    with pytest.raises(SystemExit, match="wrote no results"):
        run_main(monkeypatch, tmp_path, [], write_result=False)
