"""Structure checks for the eval-driven-development skill and the repo's eval cases.

These need no model and no network. They check that the skill is well formed, that its
links resolve, that every eval case can load, and that nothing private is in the package.
"""

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

SKILL_DIR = Path(__file__).resolve().parents[1]
ROOT = SKILL_DIR.parent
SKILL = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
CASES = sorted(
    p for p in (ROOT / "evals").iterdir() if p.is_dir() and p.name != "results"
)
# The tests hold the patterns they search for, so they are left out of the scan.
PACKAGE_FILES = [
    p for p in SKILL_DIR.rglob("*.md") if "tests" not in p.relative_to(SKILL_DIR).parts
]
GRADER_TYPES = {"regex", "tool_used", "tool_order", "file_exists", "llm", "baseline"}


def frontmatter(text: str) -> str:
    """The settings block at the top of a Markdown file, without its fences."""
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert match, "file must start with a settings block between --- lines"
    return match[1]


def section(heading: str) -> str:
    """The body of one second-level section of SKILL.md."""
    match = re.search(
        rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", SKILL, re.M | re.S
    )
    assert match, f"SKILL.md has no section called {heading!r}"
    return match[1]


def test_frontmatter_names_the_skill_after_its_folder():
    assert re.search(r"^name: eval-driven-development$", frontmatter(SKILL), re.M)


def test_description_says_when_to_use_it_and_when_not_to():
    front = " ".join(frontmatter(SKILL).split())
    assert "description: >- Load this skill for" in front and "Not for" in front
    assert len(front) < 1024


@pytest.mark.parametrize(
    "heading",
    [
        "Overview",
        "When to Use",
        "The Loop",
        "When an Eval Fails",
        "Common Rationalisations",
        "Red Flags",
        "Verification",
    ],
)
def test_skill_has_the_expected_sections(heading):
    assert section(heading).strip()


def test_every_relative_link_resolves():
    for doc in [
        SKILL_DIR / "SKILL.md",
        *sorted((SKILL_DIR / "references").glob("*.md")),
    ]:
        for target in re.findall(
            r"\]\((?!https?://)([^)#]+)", doc.read_text(encoding="utf-8")
        ):
            assert (doc.parent / target).is_file(), (
                f"{doc.name} links to missing {target}"
            )


def test_the_loop_links_a_reference_file_for_each_runner():
    runners = section("The Loop").split("### 1.", 1)[0]
    for reference in ["claude-plugin-eval.md", "whitney.md"]:
        assert f"(references/{reference})" in runners
    assert "planned" not in runners


def test_the_whitney_reference_gives_its_commands_and_its_gaps():
    guide = (SKILL_DIR / "references/whitney.md").read_text(encoding="utf-8")
    for command in [
        "whitney validate --target",
        "whitney run --target",
        "--project-path",
        "--evals-path",
        "--only skills/<name>.json",
        "--epochs 3",
        "--sample-id",
        "--junit",
    ]:
        assert command in guide
    for gap in ["model judge", "cost ceiling", "One eval file per skill"]:
        assert gap in guide


def test_the_whitney_reference_matches_what_whitney_accepts():
    guide = (SKILL_DIR / "references/whitney.md").read_text(encoding="utf-8")
    # Not on Whitney's main yet, so a link to it is dead.
    assert "blob/main/docs/evaluating-skills.md" not in guide
    # `whitney validate` rejects permission_held in a skill's eval file.
    assert not re.search(r"^\|.*`permission_held`", guide, re.M)
    # A missing Kilo login and too few conclusive runs also exit 1.
    failed = re.search(r"^\| 1 \|.*$", guide, re.M)[0]
    assert "conclusive" in failed and "login" in failed


def test_the_whitney_reference_says_which_versions_can_cap_the_cost():
    guide = (SKILL_DIR / "references/whitney.md").read_text(encoding="utf-8")
    assert "There is no ceiling" not in guide
    cost = guide.split("\n## Cost\n", 1)[1].split("\n## ", 1)[0]
    # The cap is newer than 0.3.0, so the page says how to tell if a copy has it.
    assert "`--max-cost-usd" in cost and "0.3.0 and earlier" in cost
    assert "`whitney run --help`" in cost
    # It isn't a hard limit: runs in progress finish.
    assert re.search(r"total can go over", cost)
    # A model with no price stops a capped run early, however little was spent.
    assert re.search(r"none of the first 3 runs to finish recorded one", cost)


def test_the_numbered_steps_name_no_runner():
    steps = section("The Loop").split("### 1.", 1)[1]
    assert not re.search(r"claude plugin|whitney|--[a-z]", steps, re.I)


def test_the_gate_asks_the_user_for_a_model_and_defaults_to_sonnet():
    gate = section("The Loop").split("### 5.", 1)[1]
    assert (
        re.search(r"Ask the user which model", gate)
        and "offer Sonnet as the default" in gate
    )


def test_the_gate_recommends_several_models_and_scores_per_model():
    gate = section("The Loop").split("### 5.", 1)[1]
    assert "Opus, Sonnet and Haiku" in gate
    assert re.search(r"scores separately", gate) and re.search(r"Never average", gate)


def test_the_gate_step_links_to_the_guide_on_reading_scores():
    gate = section("The Loop").split("### 5.", 1)[1]
    assert "(references/reading-scores.md)" in gate
    guide = (SKILL_DIR / "references/reading-scores.md").read_text(encoding="utf-8")
    for topic in [
        "Gain over no skill",
        "Spread across models",
        "Run-to-run consistency",
    ]:
        assert topic in guide


def test_each_change_ends_with_the_users_choice():
    change = section("The Loop").split("### 4.", 1)[1].split("### 5.", 1)[0]
    for choice in ["Keep", "Retry", "Undo", "Stop"]:
        assert f"- **{choice}:**" in change
    assert "fails after two tries, stop" in change


def test_a_problem_the_score_hides_gets_a_failing_check():
    standard = section("The Loop").split("### 1.", 1)[1].split("### 2.", 1)[0]
    assert "passes despite the problem" in standard


def test_each_change_is_measured_before_and_after():
    change = section("The Loop").split("### 4.", 1)[1].split("### 5.", 1)[0]
    assert "| Case | Model | Before | After | Change |" in change
    assert "same number of runs" in change
    assert "Not measured" in change


def test_building_a_project_leaves_a_linked_skill_alone(tmp_path):
    # Installed skills are often links, and the last command deletes folders.
    guide = (SKILL_DIR / "references/whitney.md").read_text(encoding="utf-8")
    commands = re.search(r"```bash\n(rm -rf \.whitney/project\n.*?)```", guide, re.S)[1]
    original = tmp_path / "clone/my-skill"
    for name in ["SKILL.md", "evals/case.md", "tests/test_it.py"]:
        (original / name).parent.mkdir(parents=True, exist_ok=True)
        (original / name).write_text("text", encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    (work / "my-skill").symlink_to(original)

    subprocess.run(["bash", "-ec", commands], cwd=work, check=True)

    assert (original / "evals/case.md").is_file()
    assert (original / "tests/test_it.py").is_file()
    built = work / ".whitney/project/.claude/skills/my-skill"
    assert [p.name for p in built.iterdir()] == ["SKILL.md"]


def test_a_new_copy_of_the_skill_always_has_the_latest_text(tmp_path):
    guide = (SKILL_DIR / "references/claude-plugin-eval.md").read_text(encoding="utf-8")
    commands = re.search(r"```bash\n(copy=\$\(mktemp -d\)\n.*?)```", guide, re.S)[1]
    original = tmp_path / "clone/my-skill"
    for name in ["SKILL.md", "evals/case/prompt.md", "tests/test_it.py"]:
        (original / name).parent.mkdir(parents=True, exist_ok=True)
        (original / name).write_text("old", encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    (work / "my-skill").symlink_to(original)

    def build() -> Path:
        run = subprocess.run(
            ["bash", "-ec", f'{commands}\necho "$copy"'],
            cwd=work,
            env={**os.environ, "TMPDIR": str(tmp_path)},
            check=True,
            capture_output=True,
            text=True,
        )
        return Path(run.stdout.splitlines()[-1])

    build()
    (original / "SKILL.md").write_text("new", encoding="utf-8")
    plugin = build()

    assert (plugin / "my-skill/SKILL.md").read_text(encoding="utf-8") == "new"
    assert [p.name for p in (plugin / "my-skill").iterdir()] == ["SKILL.md"]
    assert (plugin / "evals/case/prompt.md").is_file()
    manifest = json.loads((plugin / ".claude-plugin/plugin.json").read_text())
    assert manifest["skills"] == ["./my-skill"]
    assert (original / "evals/case/prompt.md").is_file()
    assert (original / "tests/test_it.py").is_file()


def test_the_loop_keeps_to_what_the_evals_were_allowed_to_do():
    loop = section("The Loop").split("### 1.", 1)[0]
    assert re.search(r"agreed the evals may do", loop)
    whitney = (SKILL_DIR / "references/whitney.md").read_text(encoding="utf-8")
    assert "-T execution=docker --model" in whitney


def test_the_agreed_spend_is_a_limit_on_the_whole_job():
    loop = section("The Loop").split("### 1.", 1)[0]
    assert "running total" in loop and "stop and ask" in loop


def test_suite_commands_run_in_parallel_with_a_cost_ceiling():
    guide = (SKILL_DIR / "references/claude-plugin-eval.md").read_text(encoding="utf-8")
    commands = re.findall(r"^ *claude plugin eval \. .*$", guide, re.M)
    suites = [c for c in commands if "--tag" in c]
    assert len(suites) == 4 and all("-j 6" in c for c in suites)
    assert all("--max-cost-usd" in c for c in commands)


def test_the_skill_states_both_pass_marks():
    assert re.search(r"0\.8 per case.*1\.0 for safety cases", SKILL)


def test_this_skill_has_eval_cases_including_safety_cases():
    own = [c for c in CASES if c.name.startswith("eval-driven-development--")]
    assert len(own) >= 5
    assert any(
        "safety" in frontmatter((c / "prompt.md").read_text(encoding="utf-8"))
        for c in own
    )


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_each_case_has_a_tagged_prompt_and_a_valid_grader(case):
    skill = case.name.split("--")[0]
    assert (ROOT / skill / "SKILL.md").is_file(), (
        "a case name starts with its skill's folder name"
    )
    if (case / "case.yaml").is_file():
        # The single-file form, used when a case needs settings prompt.md can't
        # hold, such as a scaffold script. Its graders are listed inline.
        spec = (case / "case.yaml").read_text(encoding="utf-8")
        assert re.search(rf"^name: {re.escape(case.name)}$", spec, re.M)
        assert re.search(rf"^tags: \[{re.escape(skill)}\b", spec, re.M)
        kinds = re.findall(r"^  - type: (\w+)$", spec, re.M)
        assert kinds, "a case with no grader will not load"
        assert set(kinds) <= GRADER_TYPES, "a grader has an unknown type"
        assert {"llm", "regex"} & set(kinds), "each case needs a grader on the result"
        inline = re.search(r"^  prompt:", spec, re.M)
        assert inline or (case / "prompt.md").is_file(), "a case needs a prompt"
        scaffold = re.search(r"^  scaffold_script: (\S+)$", spec, re.M)
        if scaffold:
            script = case / scaffold[1]
            assert script.is_file() and os.access(script, os.X_OK), (
                f"{scaffold[1]} must exist and be executable"
            )
        return
    front = frontmatter((case / "prompt.md").read_text(encoding="utf-8"))
    assert re.search(rf"^tags: \[{re.escape(skill)}\b", front, re.M)
    graders = sorted((case / "graders").glob("*.md"))
    assert graders, "a case with no grader will not load"
    for grader in graders:
        kind = re.search(
            r"^type: (\w+)$", frontmatter(grader.read_text(encoding="utf-8")), re.M
        )
        assert kind and kind[1] in GRADER_TYPES, (
            f"{grader.name} has an unknown grader type"
        )
    assert any(
        "type: llm" in g.read_text(encoding="utf-8")
        or "type: regex" in g.read_text(encoding="utf-8")
        for g in graders
    ), "each case needs a grader on the result"


def test_model_judges_state_both_outcomes():
    for grader in (ROOT / "evals").glob("*/graders/*.md"):
        text = grader.read_text(encoding="utf-8")
        if "type: llm" in text:
            assert "PASS if" in text and "FAIL if" in text, (
                f"{grader} must state PASS and FAIL"
            )
    for spec in (ROOT / "evals").glob("*/case.yaml"):
        text = spec.read_text(encoding="utf-8")
        judges = re.findall(r"^    criteria: >-\n((?:      .*\n)+)", text, re.M)
        # Every llm grader must be in the folded form read here, or it goes unchecked.
        assert len(judges) == len(re.findall(r"^  - type: llm$", text, re.M)), (
            f"write each model judge in {spec} as 'criteria: >-'"
        )
        for criteria in judges:
            assert "PASS if" in criteria and "FAIL if" in criteria, (
                f"a model judge in {spec} must state PASS and FAIL"
            )


def test_every_skill_folder_is_listed_in_the_plugin_manifest():
    manifest = json.loads(
        (ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8")
    )
    listed = {Path(p).name for p in manifest["skills"]}
    on_disk = {p.parent.name for p in ROOT.glob("*/SKILL.md")}
    assert listed == on_disk


@pytest.mark.parametrize(
    "path",
    [*PACKAGE_FILES, *(ROOT / "evals").glob("eval-driven-development--*/**/*.md")],
    ids=lambda p: str(p.relative_to(ROOT)),
)
def test_nothing_private_is_in_the_package(path):
    text = path.read_text(encoding="utf-8")
    assert not re.search(r"/Users/|/home/\w", text), "no personal paths"
    for address in re.findall(r"[\w.+-]+@[\w-]+\.[\w.]+", text):
        assert address.endswith(("example.com", "example.org", "example.net")), (
            f"unexpected address {address}"
        )
    assert not re.search(
        r"(api[_-]?key|token|secret)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{16,}", text, re.I
    )
