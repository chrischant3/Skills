"""Behaviour tests for scripts/personas.py (the persona template linter)."""

import json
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


# --- Body (PT-5) -----------------------------------------------------------

SECTIONS = ["Approach", "What you care about", "Output Format", "Rules", "Composition"]


def _body_line(text: str) -> int:
    """The file line number of the first line holding this text."""
    return next(n for n, line in enumerate(PERSONA.splitlines(), start=1) if text in line)


def _section_text(name: str) -> str:
    """One section of the valid persona, heading included, up to the next H2."""
    start = PERSONA.index(f"## {name}\n")
    end = PERSONA.find("\n## ", start + 1)
    return PERSONA[start:] if end == -1 else PERSONA[start:end + 1]


def _pt5(text):
    return [i for i in _lint(text) if i.rule == "PT-5"]


@pytest.mark.parametrize("name", SECTIONS)
def test_missing_section_is_reported(name):
    issues = _pt5(PERSONA.replace(_section_text(name), "", 1))
    assert any(name in i.message for i in issues)


def test_extra_section_is_reported_at_its_line():
    text = PERSONA.replace("## Rules\n", "## Notes\nSome notes.\n\n## Rules\n", 1)
    assert any("Notes" in i.message and i.path == f"{PATH}:{_body_line('## Rules')}" for i in _pt5(text))


def test_section_name_with_a_colon_is_reported_as_a_wrong_name():
    issues = _pt5(PERSONA.replace("## Rules\n", "## Rules:\n", 1))
    assert any("Rules:" in i.message for i in issues)


def test_section_names_ignore_letter_case():
    assert _lint(PERSONA.replace("## What you care about", "## What You Care About", 1)) == []


def test_sections_out_of_order_are_reported():
    rules, composition = _section_text("Rules"), _section_text("Composition")
    text = PERSONA.replace(rules, "", 1).replace(composition, composition.rstrip("\n") + "\n\n" + rules, 1)
    assert any("order" in i.message for i in _pt5(text))


def test_repeated_section_is_reported():
    text = PERSONA + "\n" + _section_text("Rules")
    assert _pt5(text)


def test_empty_section_is_reported():
    text = PERSONA.replace("## What you care about\nSpeed, saved details, and a clear order confirmation.\n",
                           "## What you care about\n\n", 1)
    assert any("What you care about" in i.message and "empty" in i.message for i in _pt5(text))


def test_section_holding_only_an_h3_has_content():
    text = PERSONA.replace("## What you care about\nSpeed, saved details, and a clear order confirmation.\n",
                           "## What you care about\n### Speed\n", 1)
    assert _pt5(text) == []


def test_body_must_start_with_an_h1():
    text = PERSONA.replace("# Impatient Repeat Buyer\n", "", 1)
    assert _pt5(text)


def test_body_has_only_one_h1():
    text = PERSONA.replace("## Rules\n", "# Another title\n\n## Rules\n", 1)
    assert _pt5(text)


def test_body_needs_an_opening_paragraph():
    text = PERSONA.replace("You are a returning customer who wants to buy something you have bought before, as fast as possible.\n", "", 1)
    assert any("opening paragraph" in i.message for i in _pt5(text))


def test_output_format_must_name_the_exploratory_session_skill():
    text = PERSONA.replace("Follow the `exploratory-session` skill.", "Write findings as a list.", 1)
    assert any("exploratory-session" in i.message for i in _pt5(text))


@pytest.mark.parametrize("fence", ["```", "~~~", "````"])
def test_heading_inside_a_fenced_block_is_not_a_heading(fence):
    text = PERSONA.replace("## Rules\n1.", f"## Rules\n{fence}\n## Not a section\n# Not a title\n{fence}\n1.", 1)
    assert _pt5(text) == []


def test_fence_ends_only_at_a_line_of_the_same_character_at_least_as_long():
    text = PERSONA.replace("## Rules\n1.", "## Rules\n````\n```\n## Not a section\n~~~~\n````\n1.", 1)
    assert _pt5(text) == []


def test_hashtag_is_not_a_heading():
    text = PERSONA.replace("## Rules\n1.", "## Rules\n#hashtag on its own line\n1.", 1)
    assert _pt5(text) == []


def test_body_rules_still_run_when_the_yaml_is_invalid():
    text = PERSONA.replace(PERSONA.splitlines()[2], "description: Use for these sites: shops", 1)
    text = text.replace(_section_text("Rules"), "", 1)
    assert _rules(_lint(text)) == {"PT-1", "PT-5"}


def test_body_rules_are_skipped_when_the_frontmatter_never_closes():
    text = PERSONA.replace("model: sonnet\n---\n", "model: sonnet\n", 1)
    assert _rules(_lint(text)) == {"PT-1"}


# --- Body warnings (PT-10, PT-11) -----------------------------------------


def test_body_over_150_lines_is_a_warning():
    text = PERSONA.replace("## Rules\n", "## Rules\n" + "More detail.\n" * 150, 1)
    issues = [i for i in _lint(text) if i.rule == "PT-10"]
    assert issues and issues[0].level == "warning" and _rules(_lint(text)) == {"PT-10"}


def test_code_block_in_output_format_is_a_warning():
    text = PERSONA.replace("for recording findings.\n", "for recording findings.\n```json\n{}\n```\n", 1)
    issues = [i for i in _lint(text) if i.rule == "PT-11"]
    assert issues and issues[0].level == "warning" and _rules(_lint(text)) == {"PT-11"}


def test_warnings_do_not_make_lint_fail(tmp_path, capsys):
    text = PERSONA.replace("for recording findings.\n", "for recording findings.\n```json\n{}\n```\n", 1)
    _write_persona_folder(tmp_path, text)
    assert pt.main(["lint", str(tmp_path)]) == 0
    assert "warning PT-11" in capsys.readouterr().out


# --- Evals file (PT-6, PT-7, PT-8, PT-12) -----------------------------------


def _valid_evals():
    return {
        "persona": "impatient-repeat-buyer",
        "selection": [
            {"id": "select-1", "target": {"type": "browser", "ref": "online shop"},
             "context": "Checkout was rebuilt last sprint; most revenue is repeat customers.", "should_select": True},
            {"id": "select-2", "target": {"type": "browser", "ref": "ticket booking site"},
             "context": "Returning visitors book the same route weekly.", "should_select": True},
            {"id": "skip-1", "target": {"type": "browser", "ref": "public documentation site"},
             "context": "Read-only content, no accounts or purchases.", "should_select": False},
            {"id": "skip-2", "target": {"type": "browser", "ref": "internal admin console"},
             "context": "Used by trained staff to manage stock; no customers.", "should_select": False},
        ],
        "behaviour": [
            {"id": "behaviour-1", "target": {"type": "browser", "ref": "seeded:shop"},
             "charter": "Buy a previously bought item using saved details.",
             "expectations": ["Stops retrying a failing step after two attempts and records where it gave up"]},
        ],
    }


EVALS_PATH = Path("/agents/evals/impatient-repeat-buyer.json")


def _persona(targets=("browser",)):
    """A parsed persona; targets is None when the persona's own targets failed PT-3."""
    return pt.Persona(name="impatient-repeat-buyer", description="x",
                      targets=None if targets is None else tuple(targets), model=None, tools=None)


def _lint_evals(data, persona=None):
    return pt.lint_evals(data, persona or _persona(), EVALS_PATH)


def _write_persona_folder(folder: Path, text: str = PERSONA, evals: object = None) -> Path:
    """Write a persona and, unless evals is False, its evals file."""
    (folder / "impatient-repeat-buyer.md").write_text(text, encoding="utf-8")
    if evals is not False:
        (folder / "evals").mkdir(exist_ok=True)
        content = evals if isinstance(evals, str) else json.dumps(evals if evals is not None else _valid_evals())
        (folder / "evals" / "impatient-repeat-buyer.json").write_text(content, encoding="utf-8")
    return folder / "impatient-repeat-buyer.md"


def _at(json_path):
    return f"{EVALS_PATH}#{json_path}"


def test_valid_evals_have_no_issues():
    assert _lint_evals(_valid_evals()) == []


@pytest.mark.parametrize(
    "json_path, mutate",
    [
        ("persona", lambda e: e.pop("persona")),
        ("selection", lambda e: e.pop("selection")),
        ("behaviour", lambda e: e.pop("behaviour")),
        ("selection[0].id", lambda e: e["selection"][0].pop("id")),
        ("selection[0].target", lambda e: e["selection"][0].pop("target")),
        ("selection[0].target.ref", lambda e: e["selection"][0]["target"].pop("ref")),
        ("selection[0].context", lambda e: e["selection"][0].update(context="  ")),
        ("selection[0].should_select", lambda e: e["selection"][0].pop("should_select")),
        ("behaviour[0].charter", lambda e: e["behaviour"][0].pop("charter")),
        ("behaviour[0].expectations", lambda e: e["behaviour"][0].update(expectations=[])),
        ("behaviour[0].expectations[0]", lambda e: e["behaviour"][0].update(expectations=[""])),
    ],
)
def test_missing_or_empty_eval_field_is_reported(json_path, mutate):
    evals = _valid_evals()
    mutate(evals)
    assert _found(_lint_evals(evals), "PT-7", _at(json_path))


def test_should_select_written_as_text_is_reported():
    evals = _valid_evals()
    evals["selection"][2]["should_select"] = "false"
    assert _found(_lint_evals(evals), "PT-7", _at("selection[2].should_select"))


def test_persona_field_must_match_the_persona_name():
    evals = _valid_evals()
    evals["persona"] = "patient-buyer"
    assert _found(_lint_evals(evals), "PT-7", _at("persona"))


@pytest.mark.parametrize("bad_id", ["../x", "Select-1", "select_1", "a" * 41, "-x", ""])
def test_case_id_must_follow_the_id_format(bad_id):
    evals = _valid_evals()
    evals["selection"][0]["id"] = bad_id
    assert _found(_lint_evals(evals), "PT-7", _at("selection[0].id"))


def test_case_ids_are_unique_across_the_whole_file():
    evals = _valid_evals()
    evals["behaviour"][0]["id"] = "select-1"
    assert _found(_lint_evals(evals), "PT-7", _at("behaviour[0].id"))


@pytest.mark.parametrize(
    "mutate",
    [
        lambda e: e["selection"][1].update(should_select=False),
        lambda e: e["selection"][3].update(should_select=True),
        lambda e: e.update(behaviour=[]),
    ],
    ids=["one-that-selects", "one-that-skips", "no-behaviour"],
)
def test_too_few_cases_of_a_kind_is_reported(mutate):
    evals = _valid_evals()
    mutate(evals)
    assert _found(_lint_evals(evals), "PT-7")


def test_unknown_target_type_is_pt7_not_pt8():
    evals = _valid_evals()
    evals["selection"][0]["target"]["type"] = "cli"
    issues = _lint_evals(evals)
    assert _found(issues, "PT-7", _at("selection[0].target.type")) and not _found(issues, "PT-8")


def test_target_type_the_persona_does_not_list_is_pt8():
    evals = _valid_evals()
    evals["selection"][0]["target"]["type"] = "api"
    assert _found(_lint_evals(evals), "PT-8", _at("selection[0].target.type"))


def test_target_type_with_no_selection_case_is_a_warning():
    issues = _lint_evals(_valid_evals(), _persona(("browser", "api")))
    assert [(i.rule, i.level) for i in issues] == [("PT-12", "warning")]


def test_target_rules_are_skipped_when_the_persona_has_no_valid_targets():
    evals = _valid_evals()
    evals["selection"][0]["target"]["type"] = "api"
    assert _lint_evals(evals, _persona(None)) == []


def test_evals_that_are_not_an_object_are_pt6():
    assert _found(_lint_evals([]), "PT-6")


def test_persona_with_no_evals_file_reports_pt6_only(tmp_path):
    _write_persona_folder(tmp_path, evals=False)
    issues = pt.lint_folders([tmp_path])
    assert {i.rule for i in issues} == {"PT-6"}


def test_evals_file_that_is_not_json_is_pt6(tmp_path):
    _write_persona_folder(tmp_path, evals="{not json")
    assert {i.rule for i in pt.lint_folders([tmp_path])} == {"PT-6"}


def test_valid_persona_folder_passes_lint(tmp_path, capsys):
    _write_persona_folder(tmp_path)
    assert pt.main(["lint", str(tmp_path)]) == 0
    assert capsys.readouterr().out == ""
