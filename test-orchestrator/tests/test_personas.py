"""Behaviour tests for scripts/personas.py (the persona template linter)."""

from pathlib import Path

import pytest

import personas as pt

PERSONA = """---
name: impatient-repeat-buyer
description: Repeat customer who knows what they want and buys fast. Use for sites with a purchase or sign-up flow. Not for content-only sites or back-office tools.
targets: [browser]
model: sonnet
---

# Impatient Repeat Buyer

You are a returning customer who wants to buy something you have bought before, as fast as possible.

## Approach

### 1. Take the shortest path
Skim, skip help text, and use search, the back button and browser autofill.

## What you care about
Speed, saved details, and a clear order confirmation.

## Output Format
Follow the `exploratory-session` skill. It sets the safety limits and the format for recording findings.

## Rules
1. Give up after two failed attempts at the same step, and record where you gave up, because that is where real customers leave.

## Composition
- **Invoke via:** the orchestrator command, as one session in a fan-out.
- **Invoke directly when:** you want one session from this persona's point of view.
- **Do not invoke from another persona.**
"""

PATH = Path("/agents/impatient-repeat-buyer.md")


def _lint(text, path=PATH):
    return pt.lint_persona_text(text, path)


def _with_frontmatter_line(old: str, new: str) -> str:
    """The valid persona with one frontmatter line replaced."""
    assert old in PERSONA
    return PERSONA.replace(old, new, 1)


def _found(issues, rule, path=None):
    return any(i.rule == rule and (path is None or i.path == path) for i in issues)


def _rules(issues):
    return {i.rule for i in issues}


# --- A valid persona -------------------------------------------------------


def test_valid_persona_has_no_issues():
    assert _lint(PERSONA) == []


def test_windows_line_endings_are_accepted():
    assert _lint(PERSONA.replace("\n", "\r\n")) == []


@pytest.mark.parametrize(
    "description",
    [
        'description: "Use for these sites: shops and booking sites. Not for docs."',
        "description: >\n  Repeat customer who buys fast.\n  Not for content-only sites.",
    ],
)
def test_quoted_and_multi_line_descriptions_pass(description):
    text = PERSONA.replace(PERSONA.splitlines()[2], description, 1)
    assert _lint(text) == []


def test_host_fields_pass_through_unchecked():
    text = _with_frontmatter_line("model: sonnet\n", "model: sonnet\ntools: [Read, Bash]\ncolor: blue\n")
    assert _lint(text) == []


# --- Frontmatter (PT-1) ----------------------------------------------------


def test_frontmatter_with_no_closing_line_is_reported():
    text = PERSONA.replace("model: sonnet\n---\n", "model: sonnet\n", 1)
    assert _found(_lint(text), "PT-1", f"{PATH}:1")


def test_file_that_does_not_start_with_frontmatter_is_reported():
    assert _found(_lint("# Just a heading\n"), "PT-1", f"{PATH}:1")


def test_yaml_error_is_reported_with_its_line_in_the_file():
    text = PERSONA.replace(PERSONA.splitlines()[2], "description: Use for these sites: shops", 1)
    assert _found(_lint(text), "PT-1", f"{PATH}:3")


@pytest.mark.parametrize("frontmatter", ["", "- a list\n- not a mapping\n", "just text\n"])
def test_frontmatter_that_is_not_a_mapping_is_reported(frontmatter):
    assert _found(_lint(f"---\n{frontmatter}---\n\n# Title\n"), "PT-1")


def test_when_frontmatter_fails_no_field_rules_are_reported():
    text = PERSONA.replace("model: sonnet\n---\n", "model: sonnet\n", 1)
    assert _rules(_lint(text)) & {"PT-2", "PT-3", "PT-4"} == set()


# --- Names (PT-2) ----------------------------------------------------------


@pytest.mark.parametrize("value", ["on", "null", "123", "2026-11-09"])
def test_name_that_yaml_reads_as_something_else_must_be_text(value):
    text = _with_frontmatter_line("name: impatient-repeat-buyer\n", f"name: {value}\n")
    issues = [i for i in _lint(text) if i.rule == "PT-2"]
    assert issues and "must be text" in issues[0].message and issues[0].path == f"{PATH}:2"


def test_missing_name_is_reported():
    assert _found(_lint(_with_frontmatter_line("name: impatient-repeat-buyer\n", "")), "PT-2", str(PATH))


@pytest.mark.parametrize("name", ["buyer-2", "-x", "x--y", "x-", "Buyer", "baseline", "test-lead", "a" * 41, "x_y"])
def test_name_that_breaks_the_naming_rules_is_reported(name):
    text = _with_frontmatter_line("name: impatient-repeat-buyer\n", f"name: {name}\n")
    assert _found(_lint(text, Path(f"/agents/{name}.md")), "PT-2")


def test_forty_character_name_is_valid():
    name = "a" * 40
    text = _with_frontmatter_line("name: impatient-repeat-buyer\n", f"name: {name}\n")
    assert not _found(_lint(text, Path(f"/agents/{name}.md")), "PT-2")


def test_name_must_match_the_file_name():
    assert _found(_lint(PERSONA, Path("/agents/patient-buyer.md")), "PT-2", f"{Path('/agents/patient-buyer.md')}:2")


# --- Targets (PT-3) --------------------------------------------------------


@pytest.mark.parametrize(
    "targets",
    ["targets: []", "targets: browser", "targets: [cli]", "targets: [browser, browser]", "targets: [1]", "targets:"],
)
def test_targets_that_break_the_rules_are_reported(targets):
    assert _found(_lint(_with_frontmatter_line("targets: [browser]", targets)), "PT-3")


def test_missing_targets_is_reported():
    assert _found(_lint(_with_frontmatter_line("targets: [browser]\n", "")), "PT-3")


def test_persona_can_suit_several_target_types():
    assert _lint(_with_frontmatter_line("targets: [browser]", "targets: [browser, api, requirement]")) == []


# --- Description and model (PT-4) ------------------------------------------


@pytest.mark.parametrize("value", ["123", "2026-11-09", "on", "[a, b]"])
def test_description_that_yaml_reads_as_something_else_must_be_text(value):
    text = PERSONA.replace(PERSONA.splitlines()[2], f"description: {value}", 1)
    issues = [i for i in _lint(text) if i.rule == "PT-4"]
    assert issues and "must be text" in issues[0].message


@pytest.mark.parametrize("line", ["", "description:", 'description: "   "'])
def test_missing_or_blank_description_is_reported(line):
    assert _found(_lint(PERSONA.replace(PERSONA.splitlines()[2] + "\n", f"{line}\n" if line else "", 1)), "PT-4")


def test_description_over_500_characters_is_reported():
    assert _found(_lint(PERSONA.replace(PERSONA.splitlines()[2], f"description: {'x' * 501}", 1)), "PT-4")


def test_description_of_500_characters_is_valid():
    assert _lint(PERSONA.replace(PERSONA.splitlines()[2], f"description: {'x' * 500}", 1)) == []


def test_model_that_yaml_reads_as_a_number_must_be_text():
    issues = [i for i in _lint(_with_frontmatter_line("model: sonnet", "model: 4.5")) if i.rule == "PT-4"]
    assert issues and "must be text" in issues[0].message and issues[0].path == f"{PATH}:5"


def test_model_is_optional():
    assert _lint(_with_frontmatter_line("model: sonnet\n", "")) == []


# --- PyYAML missing ----------------------------------------------------------


def test_without_pyyaml_the_commands_say_how_to_install_it(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(pt, "yaml", None)
    assert pt.main(["lint", str(tmp_path)]) == 1
    assert "pip install pyyaml" in capsys.readouterr().out
