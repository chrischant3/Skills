"""Checks for the single-skill eval cases and the script that builds their plugins.

These need no model and no network. The cases show how a skill behaves when it is
installed without its partner skill. claude plugin eval can't hide one skill of a plugin,
so build.py makes a plugin per skill that holds only that skill, as a real copy: the eval
runner leaves symlinked skills out of the skill list.
"""

import importlib.util
import json
import re
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
SPEC = importlib.util.spec_from_file_location("build", HERE / "build.py")
build = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build)

SKILLS = build.skills()
CASES = sorted(
    c for s in SKILLS for c in (HERE / s).iterdir() if (c / "case.yaml").is_file()
)


def test_there_is_a_case_for_each_skill_alone():
    folders = sorted(p.name for p in HERE.iterdir() if p.is_dir() and p.name[0] != ".")
    assert SKILLS == ["definition-of-ready", "refine-to-ready"]
    assert set(folders) - set(SKILLS) <= {"tests", "__pycache__"}, (
        "every folder of cases must be named after a skill in the repo"
    )
    for skill in SKILLS:
        assert (ROOT / skill / "SKILL.md").is_file(), (
            f"{skill} is not a skill in this repo"
        )
        assert any(c.parent.name == skill for c in CASES), f"no case for {skill} alone"


def test_each_built_plugin_holds_only_its_skill(tmp_path):
    build.build(tmp_path)
    for skill in SKILLS:
        plugin = tmp_path / f"{skill}-only"
        manifest = json.loads((plugin / ".claude-plugin/plugin.json").read_text())
        assert manifest["name"] == f"{skill}-only"
        assert manifest["skills"] == [f"./{skill}"]
        contents = {p.name for p in plugin.iterdir()}
        assert contents == {".claude-plugin", "evals", skill}


def test_the_skill_is_a_real_copy_of_the_source(tmp_path):
    build.build(tmp_path)
    for skill in SKILLS:
        copy = tmp_path / f"{skill}-only" / skill
        assert not copy.is_symlink(), "the eval runner drops symlinked skills"
        source_files = sorted(
            p.relative_to(ROOT / skill)
            for p in (ROOT / skill).rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        )
        copied_files = sorted(
            p.relative_to(copy) for p in copy.rglob("*") if p.is_file()
        )
        assert copied_files == source_files
        for rel in source_files:
            assert (copy / rel).read_bytes() == (ROOT / skill / rel).read_bytes(), rel


def test_the_cases_are_copied_into_the_plugins_eval_folder(tmp_path):
    build.build(tmp_path)
    for case in CASES:
        copied = tmp_path / f"{case.parent.name}-only" / "evals" / case.name
        assert (copied / "case.yaml").read_text() == (case / "case.yaml").read_text()


def test_a_rebuild_replaces_the_previous_build(tmp_path):
    stale = tmp_path / "definition-of-ready-only" / "definition-of-ready" / "stale.md"
    stale.parent.mkdir(parents=True)
    stale.write_text("left over from an older build")
    build.build(tmp_path)
    assert not stale.exists()


def test_a_rebuild_leaves_other_files_in_the_output_folder_alone(tmp_path):
    keep = tmp_path / "notes.md"
    keep.write_text("not made by the build")
    build.build(tmp_path)
    assert keep.read_text() == "not made by the build"


def test_the_default_build_folder_is_outside_the_repo():
    # `claude plugin eval .` also loads plugins nested in the repo, so a build inside it
    # would put a second copy of each skill into every full-suite run.
    assert not build.DEFAULT_OUT.resolve().is_relative_to(ROOT)


def test_it_refuses_to_build_inside_the_repo():
    with pytest.raises(ValueError, match="outside the repo"):
        build.build(HERE / "build")
    assert not (HERE / "build").exists()


@pytest.mark.parametrize("case", CASES, ids=lambda p: p.name)
def test_each_case_is_named_for_its_skill_and_checks_it_fired(case):
    skill = case.parent.name
    spec = (case / "case.yaml").read_text(encoding="utf-8")
    assert case.name.startswith(f"{skill}--without-")
    assert re.search(rf"^name: {re.escape(case.name)}$", spec, re.M)
    fired = re.search(
        r"name: skill-fired\n\s+tool: Skill\n\s+input_match: '([^']+)'", spec
    )
    assert fired and fired[1] == skill, "skill-fired must check the skill under test"


@pytest.mark.parametrize("case", CASES, ids=lambda p: p.name)
def test_fixtures_an_agent_would_load_are_renamed(case):
    loaded = {"CLAUDE.md", "AGENTS.md", "settings.json"}
    assert not [f for f in case.rglob("*") if f.name in loaded]


@pytest.mark.parametrize(
    "path",
    [p for c in CASES for p in c.rglob("*") if p.is_file()],
    ids=lambda p: str(p.relative_to(HERE)),
)
def test_nothing_private_is_in_the_cases(path):
    text = path.read_text(encoding="utf-8")
    assert not re.search(r"/Users/|/home/\w", text), "no personal paths"
    for address in re.findall(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", text):
        assert address.endswith(("example.com", "example.org", "example.net"))
