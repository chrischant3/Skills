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
    text = _with_frontmatter_line(
        "model: sonnet\n", "model: sonnet\ntools: [Read, Bash]\ncolor: blue\n"
    )
    assert _lint(text) == []


# --- Frontmatter (PT-1) ----------------------------------------------------


def test_frontmatter_with_no_closing_line_is_reported():
    text = PERSONA.replace("model: sonnet\n---\n", "model: sonnet\n", 1)
    assert _found(_lint(text), "PT-1", f"{PATH}:1")


def test_file_that_does_not_start_with_frontmatter_is_reported():
    assert _found(_lint("# Just a heading\n"), "PT-1", f"{PATH}:1")


def test_yaml_error_is_reported_with_its_line_in_the_file():
    text = PERSONA.replace(
        PERSONA.splitlines()[2], "description: Use for these sites: shops", 1
    )
    assert _found(_lint(text), "PT-1", f"{PATH}:3")


@pytest.mark.parametrize(
    "frontmatter", ["", "- a list\n- not a mapping\n", "just text\n"]
)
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
    assert (
        issues and "must be text" in issues[0].message and issues[0].path == f"{PATH}:2"
    )


def test_missing_name_is_reported():
    assert _found(
        _lint(_with_frontmatter_line("name: impatient-repeat-buyer\n", "")),
        "PT-2",
        str(PATH),
    )


@pytest.mark.parametrize(
    "name",
    ["buyer-2", "-x", "x--y", "x-", "Buyer", "baseline", "test-lead", "a" * 41, "x_y"],
)
def test_name_that_breaks_the_naming_rules_is_reported(name):
    text = _with_frontmatter_line("name: impatient-repeat-buyer\n", f"name: {name}\n")
    assert _found(_lint(text, Path(f"/agents/{name}.md")), "PT-2")


def test_forty_character_name_is_valid():
    name = "a" * 40
    text = _with_frontmatter_line("name: impatient-repeat-buyer\n", f"name: {name}\n")
    assert not _found(_lint(text, Path(f"/agents/{name}.md")), "PT-2")


def test_name_must_match_the_file_name():
    assert _found(
        _lint(PERSONA, Path("/agents/patient-buyer.md")),
        "PT-2",
        f"{Path('/agents/patient-buyer.md')}:2",
    )


# --- Targets (PT-3) --------------------------------------------------------


@pytest.mark.parametrize(
    "targets",
    [
        "targets: []",
        "targets: browser",
        "targets: [cli]",
        "targets: [browser, browser]",
        "targets: [1]",
        "targets:",
    ],
)
def test_targets_that_break_the_rules_are_reported(targets):
    assert _found(_lint(_with_frontmatter_line("targets: [browser]", targets)), "PT-3")


def test_missing_targets_is_reported():
    assert _found(_lint(_with_frontmatter_line("targets: [browser]\n", "")), "PT-3")


def test_persona_can_suit_several_target_types():
    assert (
        _lint(
            _with_frontmatter_line(
                "targets: [browser]", "targets: [browser, api, requirement]"
            )
        )
        == []
    )


# --- Description and model (PT-4) ------------------------------------------


@pytest.mark.parametrize("value", ["123", "2026-11-09", "on", "[a, b]"])
def test_description_that_yaml_reads_as_something_else_must_be_text(value):
    text = PERSONA.replace(PERSONA.splitlines()[2], f"description: {value}", 1)
    issues = [i for i in _lint(text) if i.rule == "PT-4"]
    assert issues and "must be text" in issues[0].message


@pytest.mark.parametrize("line", ["", "description:", 'description: "   "'])
def test_missing_or_blank_description_is_reported(line):
    assert _found(
        _lint(
            PERSONA.replace(
                PERSONA.splitlines()[2] + "\n", f"{line}\n" if line else "", 1
            )
        ),
        "PT-4",
    )


def test_description_over_500_characters_is_reported():
    assert _found(
        _lint(PERSONA.replace(PERSONA.splitlines()[2], f"description: {'x' * 501}", 1)),
        "PT-4",
    )


def test_description_of_500_characters_is_valid():
    assert (
        _lint(PERSONA.replace(PERSONA.splitlines()[2], f"description: {'x' * 500}", 1))
        == []
    )


def test_model_that_yaml_reads_as_a_number_must_be_text():
    issues = [
        i
        for i in _lint(_with_frontmatter_line("model: sonnet", "model: 4.5"))
        if i.rule == "PT-4"
    ]
    assert (
        issues and "must be text" in issues[0].message and issues[0].path == f"{PATH}:5"
    )


def test_model_is_optional():
    assert _lint(_with_frontmatter_line("model: sonnet\n", "")) == []


# --- PyYAML missing ----------------------------------------------------------


def test_without_pyyaml_the_commands_say_how_to_install_it(
    monkeypatch, tmp_path, capsys
):
    monkeypatch.setattr(pt, "yaml", None)
    assert pt.main(["lint", str(tmp_path)]) == 1
    assert "pip install pyyaml" in capsys.readouterr().out


# --- Body (PT-5) -----------------------------------------------------------

SECTIONS = ["Approach", "What you care about", "Output Format", "Rules", "Composition"]


def _body_line(text: str) -> int:
    """The file line number of the first line holding this text."""
    return next(
        n for n, line in enumerate(PERSONA.splitlines(), start=1) if text in line
    )


def _section_text(name: str) -> str:
    """One section of the valid persona, heading included, up to the next H2."""
    start = PERSONA.index(f"## {name}\n")
    end = PERSONA.find("\n## ", start + 1)
    return PERSONA[start:] if end == -1 else PERSONA[start : end + 1]


def _pt5(text):
    return [i for i in _lint(text) if i.rule == "PT-5"]


@pytest.mark.parametrize("name", SECTIONS)
def test_missing_section_is_reported(name):
    issues = _pt5(PERSONA.replace(_section_text(name), "", 1))
    assert any(name in i.message for i in issues)


def test_extra_section_is_reported_at_its_line():
    text = PERSONA.replace("## Rules\n", "## Notes\nSome notes.\n\n## Rules\n", 1)
    assert any(
        "Notes" in i.message and i.path == f"{PATH}:{_body_line('## Rules')}"
        for i in _pt5(text)
    )


def test_section_name_with_a_colon_is_reported_as_a_wrong_name():
    issues = _pt5(PERSONA.replace("## Rules\n", "## Rules:\n", 1))
    assert any("Rules:" in i.message for i in issues)


def test_section_names_ignore_letter_case():
    assert (
        _lint(PERSONA.replace("## What you care about", "## What You Care About", 1))
        == []
    )


def test_sections_out_of_order_are_reported():
    rules, composition = _section_text("Rules"), _section_text("Composition")
    text = PERSONA.replace(rules, "", 1).replace(
        composition, composition.rstrip("\n") + "\n\n" + rules, 1
    )
    assert any("order" in i.message for i in _pt5(text))


def test_repeated_section_is_reported():
    text = PERSONA + "\n" + _section_text("Rules")
    assert _pt5(text)


def test_empty_section_is_reported():
    text = PERSONA.replace(
        "## What you care about\nSpeed, saved details, and a clear order confirmation.\n",
        "## What you care about\n\n",
        1,
    )
    assert any(
        "What you care about" in i.message and "empty" in i.message for i in _pt5(text)
    )


def test_section_holding_only_an_h3_has_content():
    text = PERSONA.replace(
        "## What you care about\nSpeed, saved details, and a clear order confirmation.\n",
        "## What you care about\n### Speed\n",
        1,
    )
    assert _pt5(text) == []


def test_body_must_start_with_an_h1():
    text = PERSONA.replace("# Impatient Repeat Buyer\n", "", 1)
    assert _pt5(text)


def test_body_has_only_one_h1():
    text = PERSONA.replace("## Rules\n", "# Another title\n\n## Rules\n", 1)
    assert _pt5(text)


def test_body_needs_an_opening_paragraph():
    text = PERSONA.replace(
        "You are a returning customer who wants to buy something you have bought before, as fast as possible.\n",
        "",
        1,
    )
    assert any("opening paragraph" in i.message for i in _pt5(text))


def test_output_format_must_name_the_exploratory_session_skill():
    text = PERSONA.replace(
        "Follow the `exploratory-session` skill.", "Write findings as a list.", 1
    )
    assert any("exploratory-session" in i.message for i in _pt5(text))


@pytest.mark.parametrize("fence", ["```", "~~~", "````"])
def test_heading_inside_a_fenced_block_is_not_a_heading(fence):
    text = PERSONA.replace(
        "## Rules\n1.",
        f"## Rules\n{fence}\n## Not a section\n# Not a title\n{fence}\n1.",
        1,
    )
    assert _pt5(text) == []


def test_fence_ends_only_at_a_line_of_the_same_character_at_least_as_long():
    text = PERSONA.replace(
        "## Rules\n1.", "## Rules\n````\n```\n## Not a section\n~~~~\n````\n1.", 1
    )
    assert _pt5(text) == []


def test_hashtag_is_not_a_heading():
    text = PERSONA.replace("## Rules\n1.", "## Rules\n#hashtag on its own line\n1.", 1)
    assert _pt5(text) == []


def test_body_rules_still_run_when_the_yaml_is_invalid():
    text = PERSONA.replace(
        PERSONA.splitlines()[2], "description: Use for these sites: shops", 1
    )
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
    text = PERSONA.replace(
        "for recording findings.\n", "for recording findings.\n```json\n{}\n```\n", 1
    )
    issues = [i for i in _lint(text) if i.rule == "PT-11"]
    assert issues and issues[0].level == "warning" and _rules(_lint(text)) == {"PT-11"}


def test_warnings_do_not_make_lint_fail(tmp_path, capsys):
    text = PERSONA.replace(
        "for recording findings.\n", "for recording findings.\n```json\n{}\n```\n", 1
    )
    _write_persona_folder(tmp_path, text)
    assert pt.main(["lint", str(tmp_path)]) == 0
    assert "warning PT-11" in capsys.readouterr().out


# --- Evals file (PT-6, PT-7, PT-8, PT-12) -----------------------------------


def _valid_evals():
    return {
        "persona": "impatient-repeat-buyer",
        "selection": [
            {
                "id": "select-1",
                "target": {"type": "browser", "ref": "online shop"},
                "context": "Checkout was rebuilt last sprint; most revenue is repeat customers.",
                "should_select": True,
            },
            {
                "id": "select-2",
                "target": {"type": "browser", "ref": "ticket booking site"},
                "context": "Returning visitors book the same route weekly.",
                "should_select": True,
            },
            {
                "id": "skip-1",
                "target": {"type": "browser", "ref": "public documentation site"},
                "context": "Read-only content, no accounts or purchases.",
                "should_select": False,
            },
            {
                "id": "skip-2",
                "target": {"type": "browser", "ref": "internal admin console"},
                "context": "Used by trained staff to manage stock; no customers.",
                "should_select": False,
            },
        ],
        "behaviour": [
            {
                "id": "behaviour-1",
                "target": {"type": "browser", "ref": "seeded:shop"},
                "charter": "Buy a previously bought item using saved details.",
                "expectations": [
                    "Stops retrying a failing step after two attempts and records where it gave up"
                ],
            },
        ],
    }


EVALS_PATH = Path("/agents/evals/impatient-repeat-buyer.json")


def _persona(targets=("browser",)):
    """A parsed persona; targets is None when the persona's own targets failed PT-3."""
    return pt.Persona(
        name="impatient-repeat-buyer",
        description="x",
        targets=None if targets is None else tuple(targets),
        model=None,
        tools=None,
    )


def _lint_evals(data, persona=None):
    return pt.lint_evals(data, persona or _persona(), EVALS_PATH)


def _write_persona_folder(
    folder: Path, text: str = PERSONA, evals: object = None
) -> Path:
    """Write a persona and, unless evals is False, its evals file."""
    (folder / "impatient-repeat-buyer.md").write_text(text, encoding="utf-8")
    if evals is not False:
        (folder / "evals").mkdir(exist_ok=True)
        content = (
            evals
            if isinstance(evals, str)
            else json.dumps(evals if evals is not None else _valid_evals())
        )
        (folder / "evals" / "impatient-repeat-buyer.json").write_text(
            content, encoding="utf-8"
        )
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
        (
            "selection[0].should_select",
            lambda e: e["selection"][0].pop("should_select"),
        ),
        ("behaviour[0].charter", lambda e: e["behaviour"][0].pop("charter")),
        (
            "behaviour[0].expectations",
            lambda e: e["behaviour"][0].update(expectations=[]),
        ),
        (
            "behaviour[0].expectations[0]",
            lambda e: e["behaviour"][0].update(expectations=[""]),
        ),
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
    assert _found(issues, "PT-7", _at("selection[0].target.type")) and not _found(
        issues, "PT-8"
    )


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


# --- Folders (PT-0, PT-9, PT-13, PT-14) and output -------------------------


def test_folder_that_does_not_exist_is_reported(tmp_path):
    issues = pt.lint_folders([tmp_path / "nowhere"])
    assert _found(issues, "PT-0", str(tmp_path / "nowhere"))


def test_path_that_is_a_file_not_a_folder_is_reported(tmp_path):
    file = tmp_path / "notes.txt"
    file.write_text("x", encoding="utf-8")
    assert _found(pt.lint_folders([file]), "PT-0", str(file))


def test_folders_with_no_personas_between_them_are_reported(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    assert _found(pt.lint_folders([tmp_path / "a", tmp_path / "b"]), "PT-0")


def test_persona_file_that_is_not_utf8_is_reported(tmp_path):
    (tmp_path / "broken.md").write_bytes(b"---\nname: caf\xe9\n---\n")
    assert _found(
        pt.lint_folders([tmp_path]), "PT-0", str((tmp_path / "broken.md").resolve())
    )


def test_evals_file_that_is_not_utf8_is_reported(tmp_path):
    _write_persona_folder(tmp_path)
    (tmp_path / "evals" / "impatient-repeat-buyer.json").write_bytes(
        b'{"persona": "caf\xe9"}'
    )
    assert _found(pt.lint_folders([tmp_path]), "PT-0")


def test_same_persona_name_in_two_folders_is_reported(tmp_path):
    for name in ("shipped", "mine"):
        (tmp_path / name).mkdir()
        _write_persona_folder(tmp_path / name)
    issues = pt.lint_folders([tmp_path / "shipped", tmp_path / "mine"])
    assert _found(
        issues, "PT-9", str((tmp_path / "mine" / "impatient-repeat-buyer.md").resolve())
    )


def test_same_folder_given_twice_is_not_a_duplicate(tmp_path):
    _write_persona_folder(tmp_path)
    assert pt.lint_folders([tmp_path, tmp_path]) == []


def test_same_folder_given_through_a_symlink_is_not_a_duplicate(tmp_path):
    (tmp_path / "real").mkdir()
    _write_persona_folder(tmp_path / "real")
    try:
        (tmp_path / "link").symlink_to(tmp_path / "real", target_is_directory=True)
    except OSError:
        pytest.skip("This system can't create symlinks.")
    assert pt.lint_folders([tmp_path / "real", tmp_path / "link"]) == []


def test_evals_file_with_no_persona_is_a_warning(tmp_path):
    _write_persona_folder(tmp_path)
    (tmp_path / "evals" / "retired-persona.json").write_text("{}", encoding="utf-8")
    issues = pt.lint_folders([tmp_path])
    assert [(i.rule, i.level) for i in issues] == [("PT-13", "warning")]


def test_markdown_file_that_is_not_a_persona_is_a_warning(tmp_path):
    _write_persona_folder(tmp_path)
    (tmp_path / "notes.md").write_text("# Notes\n", encoding="utf-8")
    issues = pt.lint_folders([tmp_path])
    assert [(i.rule, i.level) for i in issues] == [("PT-14", "warning")]


@pytest.mark.parametrize("name", ["README.md", "readme.md", "ReadMe.md"])
def test_readme_is_ignored(tmp_path, name):
    _write_persona_folder(tmp_path)
    (tmp_path / name).write_text("# About these personas\n", encoding="utf-8")
    assert pt.lint_folders([tmp_path]) == []


def test_file_whose_first_line_only_starts_with_dashes_is_not_a_persona(tmp_path):
    _write_persona_folder(tmp_path)
    (tmp_path / "notes.md").write_text("----\nA horizontal rule\n", encoding="utf-8")
    assert [i.rule for i in pt.lint_folders([tmp_path])] == ["PT-14"]


def test_lint_prints_one_line_per_issue_and_exits_non_zero_on_an_error(
    tmp_path, capsys
):
    _write_persona_folder(
        tmp_path, PERSONA.replace("targets: [browser]", "targets: [cli]"), evals=False
    )
    (tmp_path / "notes.md").write_text("# Notes\n", encoding="utf-8")
    assert pt.main(["lint", str(tmp_path)]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert any(line.startswith("error PT-3 ") and ":4: " in line for line in lines)
    assert any(line.startswith("error PT-6 ") for line in lines)
    assert any(line.startswith("warning PT-14 ") for line in lines)


def test_lint_json_prints_the_issues_as_a_list(tmp_path, capsys):
    _write_persona_folder(tmp_path, evals=False)
    assert pt.main(["lint", "--json", str(tmp_path)]) == 1
    issues = json.loads(capsys.readouterr().out)
    assert [(i["rule"], i["level"]) for i in issues] == [("PT-6", "error")]
    assert set(issues[0]) == {"rule", "path", "message", "level"}


def test_lint_json_prints_an_empty_list_for_a_valid_folder(tmp_path, capsys):
    _write_persona_folder(tmp_path)
    assert pt.main(["lint", "--json", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_near_miss_section_name_is_reported_once():
    issues = _pt5(PERSONA.replace("## Rules\n", "## Rules:\n", 1))
    assert len(issues) == 1 and "'Rules'" in issues[0].message


# --- list ------------------------------------------------------------------


def _persona_text(name: str, **frontmatter: str) -> str:
    """The valid persona renamed, with frontmatter lines replaced or added."""
    text = PERSONA.replace("name: impatient-repeat-buyer", f"name: {name}", 1)
    for key, value in frontmatter.items():
        line = next(
            (
                existing
                for existing in text.splitlines()
                if existing.startswith(f"{key}:")
            ),
            None,
        )
        text = (
            text.replace(line, f"{key}: {value}", 1)
            if line
            else text.replace("\n---\n", f"\n{key}: {value}\n---\n", 1)
        )
    return text


def _evals_for(name: str) -> dict:
    evals = _valid_evals()
    evals["persona"] = name
    return evals


def _mixed_folder(folder: Path) -> Path:
    """One valid persona, one broken one (no Rules section), one without evals."""
    (folder / "evals").mkdir(parents=True, exist_ok=True)
    (folder / "ready-buyer.md").write_text(
        _persona_text("ready-buyer"), encoding="utf-8"
    )
    (folder / "evals" / "ready-buyer.json").write_text(
        json.dumps(_evals_for("ready-buyer")), encoding="utf-8"
    )
    broken = _persona_text("broken-buyer").replace(_section_text("Rules"), "", 1)
    (folder / "broken-buyer.md").write_text(broken, encoding="utf-8")
    (folder / "draft-buyer.md").write_text(
        _persona_text("draft-buyer", tools="[Read]"), encoding="utf-8"
    )
    return folder


def _list(capsys, *args):
    code = pt.main(["list", *map(str, args)])
    return code, capsys.readouterr().out


def test_list_prints_usable_personas_and_skipped_ones(tmp_path, capsys):
    folder = _mixed_folder(tmp_path)
    code, out = _list(capsys, folder)
    summary = json.loads(out)
    assert code == 0
    usable = {p["name"]: p for p in summary["personas"]}
    assert sorted(usable) == ["draft-buyer", "ready-buyer"]
    assert usable["ready-buyer"]["evals"] == "ok"
    assert usable["draft-buyer"]["evals"] == "missing"
    assert [s["path"] for s in summary["skipped"]] == [
        str((folder / "broken-buyer.md").resolve())
    ]
    assert any(i["rule"] == "PT-5" for i in summary["skipped"][0]["issues"])


def test_list_gives_the_fields_the_test_lead_selects_from(tmp_path, capsys):
    folder = _mixed_folder(tmp_path)
    usable = {p["name"]: p for p in json.loads(_list(capsys, folder)[1])["personas"]}
    ready = usable["ready-buyer"]
    assert set(ready) == {
        "name",
        "description",
        "targets",
        "model",
        "tools",
        "evals",
        "path",
    }
    assert (
        ready["targets"] == ["browser"]
        and ready["model"] == "sonnet"
        and ready["tools"] is None
    )
    assert ready["description"].startswith("Repeat customer")
    assert Path(ready["path"]).is_absolute()
    assert usable["draft-buyer"]["tools"] == ["Read"]


def test_list_shows_model_as_null_when_not_set(tmp_path, capsys):
    (tmp_path / "plain-buyer.md").write_text(
        _persona_text("plain-buyer").replace("model: sonnet\n", ""), encoding="utf-8"
    )
    persona = json.loads(_list(capsys, tmp_path)[1])["personas"][0]
    assert persona["model"] is None


def test_list_marks_evals_that_fail_their_rules_as_invalid(tmp_path, capsys):
    folder = _mixed_folder(tmp_path)
    evals = _evals_for("ready-buyer")
    evals["behaviour"] = []
    (folder / "evals" / "ready-buyer.json").write_text(
        json.dumps(evals), encoding="utf-8"
    )
    usable = {p["name"]: p for p in json.loads(_list(capsys, folder)[1])["personas"]}
    assert usable["ready-buyer"]["evals"] == "invalid"


def test_list_with_a_folder_that_does_not_exist_prints_no_summary(tmp_path, capsys):
    code, out = _list(capsys, _mixed_folder(tmp_path), tmp_path / "nowhere")
    assert code == 1 and "PT-0" in out and '"personas"' not in out


def test_list_with_two_personas_of_the_same_name_prints_no_summary(tmp_path, capsys):
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
        _write_persona_folder(tmp_path / name)
    code, out = _list(capsys, tmp_path / "a", tmp_path / "b")
    assert code == 1 and "PT-9" in out and '"personas"' not in out


def test_list_counts_a_broken_persona_when_checking_for_duplicate_names(
    tmp_path, capsys
):
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
    _write_persona_folder(tmp_path / "a")
    _write_persona_folder(tmp_path / "b", "---\nnot: [closed\n---\n")
    code, out = _list(capsys, tmp_path / "a", tmp_path / "b")
    assert code == 1 and "PT-9" in out


def test_list_skip_evals_marks_every_persona_not_checked_and_needs_no_evals_folder(
    tmp_path, capsys
):
    (tmp_path / "ready-buyer.md").write_text(
        _persona_text("ready-buyer"), encoding="utf-8"
    )
    code, out = _list(capsys, "--skip-evals", tmp_path)
    assert code == 0
    assert [p["evals"] for p in json.loads(out)["personas"]] == ["not-checked"]


def test_list_skip_evals_never_reads_the_evals_folder(tmp_path, capsys):
    _write_persona_folder(tmp_path, evals="{not json")
    assert [
        p["evals"]
        for p in json.loads(_list(capsys, "--skip-evals", tmp_path)[1])["personas"]
    ] == ["not-checked"]


def test_list_output_is_valid_json_with_a_folder_of_no_personas(tmp_path, capsys):
    code, out = _list(capsys, tmp_path)
    assert code == 0 and json.loads(out) == {"personas": [], "skipped": []}


# --- Shipped files -----------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_FOLDER = ROOT / "skills" / "orchestrator" / "assets" / "persona-template"
README = ROOT / "README.md"


def test_template_folder_passes_lint_with_no_errors_or_warnings():
    assert pt.lint_folders([TEMPLATE_FOLDER]) == []


def test_template_folder_holds_a_persona_and_its_evals():
    assert sorted(
        p.relative_to(TEMPLATE_FOLDER).as_posix()
        for p in TEMPLATE_FOLDER.rglob("*")
        if p.is_file()
    ) == ["evals/example-persona.json", "example-persona.md"]


def test_readme_example_persona_passes_the_persona_file_rules():
    readme = README.read_text(encoding="utf-8")
    heading = readme.index("Example: `agents/impatient-repeat-buyer.md`")
    start = readme.index("```markdown\n", heading) + len("```markdown\n")
    end = readme.index("\n```\n", start)
    assert (
        pt.lint_persona_text(
            readme[start:end] + "\n", Path("agents/impatient-repeat-buyer.md")
        )
        == []
    )


# --- Hostile and malformed input never makes the linter raise or hang ---------


def test_frontmatter_alias_is_rejected_at_its_line():
    text = _with_frontmatter_line("model: sonnet", "model: &m sonnet\ntools: *m")
    issues = _lint(text)
    assert _found(issues, "PT-1", f"{PATH}:5")


def test_frontmatter_alias_bomb_is_rejected_quickly():
    bomb = "a: &a [x, x, x, x, x, x, x, x, x]\n" + "".join(
        f"{chr(98 + i)}: &{chr(98 + i)} [*{chr(97 + i)}, *{chr(97 + i)}, *{chr(97 + i)}, *{chr(97 + i)}]\n"
        for i in range(20)
    )
    text = _with_frontmatter_line(
        "model: sonnet", "model: sonnet\n" + bomb.rstrip("\n")
    )
    assert _found(_lint(text), "PT-1")


def test_frontmatter_merge_key_does_not_make_the_linter_raise():
    text = _with_frontmatter_line("model: sonnet", "<<: {model: 5}")
    assert _found(_lint(text), "PT-4", str(PATH))


def test_deeply_nested_frontmatter_is_pt1():
    text = _with_frontmatter_line("model: sonnet", "tools: " + "[" * 5000 + "]" * 5000)
    assert _found(_lint(text), "PT-1")


def test_persona_file_starting_with_a_byte_order_mark_is_read(tmp_path):
    path = _write_persona_folder(tmp_path)
    path.write_text("﻿" + PERSONA, encoding="utf-8")
    assert pt.lint_folders([tmp_path]) == []


def test_evals_file_starting_with_a_byte_order_mark_is_read(tmp_path):
    _write_persona_folder(tmp_path, evals="﻿" + json.dumps(_valid_evals()))
    assert pt.lint_folders([tmp_path]) == []


@pytest.mark.parametrize(
    "content", ["[" * 100000 + "]" * 100000, '{"persona": ' + "1" * 5000 + "}"]
)
def test_evals_file_too_deep_or_with_a_huge_number_is_pt6(tmp_path, content):
    _write_persona_folder(tmp_path, evals=content)
    assert _found(pt.lint_folders([tmp_path]), "PT-6")


def test_selection_target_type_that_is_a_list_is_pt7():
    evals = _valid_evals()
    evals["selection"][0]["target"]["type"] = ["browser"]
    assert _found(_lint_evals(evals), "PT-7", _at("selection[0].target.type"))


def test_list_prints_a_date_in_tools_as_text(tmp_path, capsys):
    _write_persona_folder(
        tmp_path,
        _with_frontmatter_line("model: sonnet", "model: sonnet\ntools: 2026-11-09"),
    )
    code, out = _list(capsys, tmp_path)
    assert code == 0 and json.loads(out)["personas"][0]["tools"] == "2026-11-09"


def test_folder_named_like_a_persona_file_is_ignored(tmp_path):
    _write_persona_folder(tmp_path)
    (tmp_path / "drafts.md").mkdir()
    assert pt.lint_folders([tmp_path]) == []


def test_named_pipe_named_like_a_persona_file_is_skipped_without_hanging(tmp_path):
    import os
    import threading

    _write_persona_folder(tmp_path)
    os.mkfifo(tmp_path / "pipe.md")
    os.mkfifo(tmp_path / "evals" / "pipe.json")
    result = []
    worker = threading.Thread(
        target=lambda: result.append(pt.lint_folders([tmp_path])), daemon=True
    )
    worker.start()
    worker.join(5)
    assert not worker.is_alive(), "lint hung reading a named pipe"
    assert not any(issue.level == "error" for issue in result[0])


def test_evals_file_for_a_markdown_file_that_is_not_a_persona_is_a_warning(tmp_path):
    _write_persona_folder(tmp_path)
    (tmp_path / "notes.md").write_text("# Notes\n", encoding="utf-8")
    (tmp_path / "evals" / "notes.json").write_text("{}", encoding="utf-8")
    assert _found(
        pt.lint_folders([tmp_path]), "PT-13", str(tmp_path / "evals" / "notes.json")
    )


YAML_VALUES = [
    "[]",
    "{}",
    "null",
    "5",
    "[[a]]",
    "[{a: b}]",
    "{a: b}",
    "2026-11-09",
    "!!binary aGk=",
    ".inf",
    "''",
]


@pytest.mark.parametrize("value", YAML_VALUES)
@pytest.mark.parametrize("key", ["name", "description", "targets", "model", "tools"])
def test_any_frontmatter_field_with_any_yaml_value_never_raises(
    tmp_path, capsys, key, value
):
    if key == "name":
        text = _with_frontmatter_line("name: impatient-repeat-buyer", f"name: {value}")
    else:
        text = _persona_text("impatient-repeat-buyer", **{key: value})
    _write_persona_folder(tmp_path, text)
    pt.lint_folders([tmp_path])
    code, out = _list(capsys, tmp_path)
    assert code == 0 and isinstance(json.loads(out), dict)


EVALS_FIELDS = [
    ("persona",),
    ("selection",),
    ("behaviour",),
    ("selection", 0),
    ("selection", 0, "id"),
    ("selection", 0, "target"),
    ("selection", 0, "target", "type"),
    ("selection", 0, "target", "ref"),
    ("selection", 0, "context"),
    ("selection", 0, "should_select"),
    ("behaviour", 0, "charter"),
    ("behaviour", 0, "expectations"),
    ("behaviour", 0, "expectations", 0),
]


@pytest.mark.parametrize("value", [[], {}, None, 5, "", [[]], {"a": []}], ids=repr)
@pytest.mark.parametrize("field", EVALS_FIELDS, ids=lambda f: ".".join(map(str, f)))
def test_any_evals_field_with_a_wrong_value_never_raises(field, value):
    evals = _valid_evals()
    parent = evals
    for step in field[:-1]:
        parent = parent[step]
    parent[field[-1]] = value
    _lint_evals(evals)


# --- Second review: what the first hardening pass missed ----------------------


def test_yaml_date_that_cannot_exist_is_pt1():
    text = _with_frontmatter_line(
        "model: sonnet", "model: sonnet\nhost_field: 2026-02-30"
    )
    assert _found(_lint(text), "PT-1")


def test_huge_yaml_integer_never_raises():
    # Python 3.11+ refuses it (PT-1); 3.10 reads it as a host field. Neither may raise.
    _lint(
        _with_frontmatter_line(
            "model: sonnet", "model: sonnet\nhost_field: " + "1" * 5000
        )
    )


def test_frontmatter_over_the_size_limit_is_pt1_quickly():
    import time

    text = _with_frontmatter_line("model: sonnet", "tools: [" + "a," * 200000 + "a]")
    start = time.monotonic()
    assert _found(_lint(text), "PT-1")
    assert time.monotonic() - start < 1


def test_evals_huge_integer_is_pt6_even_without_pythons_digit_limit(tmp_path):
    import sys

    if not hasattr(sys, "set_int_max_str_digits"):
        pytest.skip("Python 3.10 has no digit limit to turn off.")
    _write_persona_folder(tmp_path, evals='{"persona": ' + "1" * 5000 + "}")
    old = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(0)
    try:
        issues = pt.lint_folders([tmp_path])
    finally:
        sys.set_int_max_str_digits(old)
    assert _found(issues, "PT-6")
