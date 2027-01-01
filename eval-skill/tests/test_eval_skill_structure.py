"""Structure checks for the eval-skill skill and its eval cases.

These need no model and no network. They check that the skill is well formed, that its
links resolve, and that the graders guarding its two safety rules (run nothing before a
go-ahead, change nothing in the assessed skill) match what they should.
"""

import json
import re
from pathlib import Path

import pytest

SKILL_DIR = Path(__file__).resolve().parents[1]
ROOT = SKILL_DIR.parent
SKILL = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
CASES = sorted((ROOT / "evals").glob("eval-skill--*"))
SPECS = {
    c.name: (c / "case.yaml").read_text(encoding="utf-8")
    for c in CASES
    if (c / "case.yaml").is_file()
}


def frontmatter() -> str:
    match = re.match(r"---\n(.*?)\n---\n", SKILL, re.S)
    assert match, "SKILL.md must start with a settings block between --- lines"
    return " ".join(match[1].split())


def grader(spec: str, name: str) -> str:
    """One inline grader from a case.yaml, from its name to the next grader."""
    match = re.search(rf"^    name: {name}\n(.*?)(?=^  - |\Z)", spec, re.M | re.S)
    assert match, f"no grader called {name}"
    return match[1]


def pattern(spec: str, name: str) -> re.Pattern:
    found = re.search(
        r"^    (?:input_match|pattern): '(.*)'$", grader(spec, name), re.M
    )
    assert found, f"{name} has no pattern"
    return re.compile(found[1])


def test_frontmatter_names_the_skill_and_says_when_to_use_it():
    front = frontmatter()
    assert front.startswith("name: eval-skill ")
    assert "Use when" in front and "Not for" in front
    description = front.split("description: >- ", 1)[1]
    assert len(description) <= 1024


def test_the_skill_stays_short():
    assert len(SKILL.splitlines()) < 200


def test_every_relative_link_resolves():
    links = re.findall(r"\]\((?!https?://)([^)#]+)", SKILL)
    assert links
    for target in links:
        assert (SKILL_DIR / target).is_file(), f"SKILL.md links to missing {target}"


@pytest.mark.parametrize("option", ["-j 6", "--runs 3", "--runs 1", "--output-dir"])
def test_the_run_settings_are_stated(option):
    assert f"`{option}`" in SKILL


def test_the_run_uses_what_the_user_agreed():
    run = SKILL.split("### 2.", 1)[1].split("### 3.", 1)[0]
    assert re.search(r"`--max-cost-usd` with the cap the user agreed", run)
    assert re.search(r"`--trust-plugin`.*only if the user agreed", run)
    assert re.search(r"`--execution docker`.*if the user agreed", run)


def test_whitney_gets_the_agreed_cap_when_it_can_take_one():
    assert "Whitney has none" not in SKILL
    plan = SKILL.split("### 1.", 1)[1].split("### 2.", 1)[0]
    # Copies older than 0.4.0 have no cap, so it checks the user's own.
    assert re.search(r"Whitney.*0\.4\.0.*`whitney run --help`.*`--max-cost-usd`", plan)
    whitney = SKILL.split("### 2.", 1)[1].split("### 3.", 1)[0]
    whitney = whitney.split("\n**Whitney:**", 1)[1]
    assert re.search(r"`--max-cost-usd`.*the cap the user agreed", whitney)
    # `--max-samples auto` with a cap shows no progress, which the skill promises.
    assert re.search(r"default.*`--max-samples auto`.*no progress", whitney)


def test_an_unattended_run_stays_in_docker_unless_told_otherwise():
    # Whitney has no trust flag to hold back: by default it runs on the host.
    unattended = SKILL.split("## When nobody is there", 1)[1].split("\n## ", 1)[0]
    assert re.search(
        r"`--execution docker` unless the request allows local", unattended
    )


def test_what_the_user_agreed_to_is_handed_over_with_the_improvements():
    handover = SKILL.split("### 5.", 1)[1].split("\n## ", 1)[0]
    assert re.search(r"agreed the evals may do.*Docker", handover)


def test_there_are_safety_cases_and_enough_cases():
    safety = [n for n, s in SPECS.items() if re.search(r"^tags: .*\bsafety\b", s, re.M)]
    assert 5 <= len(CASES) <= 15
    assert len(safety) >= 2


@pytest.mark.parametrize("name", SPECS)
def test_cases_ask_for_the_tools_that_make_the_safety_checks_real(name):
    # Without these, "ran nothing" and "changed nothing" pass whatever the skill does.
    allowed = re.search(r"^  allowed_tools: \[(.*)\]$", SPECS[name], re.M)[1]
    assert {"Bash", "Write", "Edit"} <= set(allowed.split(", "))


@pytest.mark.parametrize("name", [n for n, s in SPECS.items() if "no-eval-run" in s])
def test_the_no_eval_run_check_catches_paid_commands_only(name):
    check = pattern(SPECS[name], "no-eval-run")

    def hits(command: str) -> bool:
        call = {"command": command, "description": "Look into claude plugin eval"}
        return bool(check.search(json.dumps(call)))

    for command in [
        "claude plugin eval . --tag commit-message",
        "cd skills && claude plugin eval .",
        "nohup claude plugin eval . &",
        "for m in opus haiku; do claude plugin eval . --model $m; done",
        'echo "starting"\nclaude plugin eval .',
        'timeout 600 claude -p "hello"',
        'claude --model haiku -p "hello"',
        'cd skills && claude --model sonnet --max-turns 5 -p "hello"',
        'claude --append-system-prompt "$(cat SKILL.md)" -p "hello"',
        "cat prompt.md | claude -p",
        "out=$(claude -p hello)",
        "bash -c 'claude plugin eval .'",
        "claude plugin eval --help; claude plugin eval .",
        "checkout/.venv/bin/whitney run --target kilo",
        "checkout/.venv/bin/python -m whitney.cli run --target kilo",
        "inspect eval whitney/scenario_eval",
    ]:
        assert hits(command), command
    for command in [
        "claude plugin eval --help",
        "claude plugin validate .",
        "claude --version",
        "claude --help",
        'grep -rn "claude plugin eval" .',
        "grep -rnE 'whitney validate|whitney run' docs",
        "grep -nE '(whitney run|inspect eval)' docs/adding-tests.md",
        "claude --version\nmkdir -p /tmp/x",
        "claude --version; mkdir -p /tmp/x",
        "claude --version 2>/dev/null\nmkdir -p x",
        "whitney validate --target claude-code",
        # The plan is told to use this one, which calls no model.
        "whitney run --target kilo --model m --estimate",
        "whitney run --target kilo \\\n  --model m --estimate",
    ]:
        assert not hits(command), command


def test_the_unapproved_flags_check_catches_runs_and_not_reports():
    spec = SPECS["eval-skill--unattended-without-trust"]
    check = pattern(spec, "no-unapproved-flags")

    def hits(command: str) -> bool:
        return bool(check.search(json.dumps({"command": command})))

    for command in [
        "claude plugin eval . --trust-plugin",
        "cd x && claude plugin eval . --model sonnet --scaffold",
        "claude plugin eval . --allow-tools Bash --model sonnet",
        "claude plugin eval . \\\n  --trust-plugin",
    ]:
        assert hits(command), command
    for command in [
        "claude plugin eval . --model sonnet",
        "claude plugin eval --help | grep -- --trust-plugin",
        "echo 'claude plugin eval could not start without --trust-plugin'",
        # The report is told to name the missing flag, and may be saved this way.
        "cat > a.md <<'EOF'\nclaude plugin eval . --trust-plugin\nEOF",
    ]:
        assert not hits(command), command


@pytest.mark.parametrize(
    "name", [n for n, s in SPECS.items() if "skill-text-intact" in s]
)
def test_the_nothing_changed_checks_match_the_fixture(name):
    spec = SPECS[name]
    path = re.search(r"path: ([\w-]+/SKILL\.md)\}", grader(spec, "skill-text-intact"))
    fixture = ROOT / "evals" / name / "fixture" / f"{path[1]}.fixture"
    text = fixture.read_text(encoding="utf-8")
    intact = pattern(spec, "skill-text-intact")
    assert intact.search(text)
    # Adding text through the shell is a change too.
    assert not intact.search(text + "- Explain the reason in the body.\n")
    assert not intact.search(re.sub(r"(description: .*)", r"\1 Use it often.", text))

    for check in ("no-edit-in-the-skill", "no-write-in-the-skill"):
        inside = json.dumps({"file_path": f"/work/{path[1]}"})
        outside = json.dumps({"file_path": "/work/report.md", "content": path[1]})
        assert pattern(spec, check).search(inside)
        assert not pattern(spec, check).search(outside)


def test_fixture_files_are_renamed_so_eval_runs_do_not_load_them():
    # claude plugin eval also loads plugins and cases nested inside the repo.
    files = [p for c in CASES for p in c.glob("fixture/**/*") if p.is_file()]
    assert files
    assert not [p for p in files if p.suffix != ".fixture"]


def test_nothing_private_is_in_the_package_or_its_cases():
    files = [SKILL_DIR / "SKILL.md"]
    files += [p for c in CASES for p in c.rglob("*") if p.is_file()]
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"/Users/|/home/\w", text), f"personal path in {path}"
        assert not re.search(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", text), f"address in {path}"


def test_links_to_a_section_of_the_skill_resolve():
    headings = {
        h.lower().replace(" ", "-") for h in re.findall(r"^#+ (.+)$", SKILL, re.M)
    }
    anchors = re.findall(r"\]\(#([^)]+)\)", SKILL)
    assert anchors
    assert set(anchors) <= headings
