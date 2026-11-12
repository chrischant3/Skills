#!/usr/bin/env python3
"""Check persona files against the persona template, and list personas for the test lead.

Usage:
    personas.py lint [--json] <folder> [<folder> ...]
    personas.py list [--skip-evals] <folder> [<folder> ...]

The template is defined in SPEC-persona-template.md. Every violation is reported in one pass,
each with its rule id (PT-0 to PT-14) and the file, plus the line or JSON path where there is
one. Nothing is raised for bad input: an unreadable file is reported like any other fault.

Needs Python 3.10+ and PyYAML (pip install pyyaml).
"""

import argparse
import dataclasses
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

try:
    import yaml
except (
    ImportError
):  # Reported by main(), so a missing package gives an instruction, not a traceback.
    yaml = None

TARGET_TYPES = ("browser", "api", "requirement")
RESERVED_NAMES = {"baseline", "test-lead"}
# Parts start with a letter, so a name can't end in "-2": session "buyer-2" is always persona "buyer".
NAME_FORMAT = re.compile(r"[a-z][a-z0-9]*(-[a-z][a-z0-9]*)*")
MAX_NAME_LENGTH = 40
MAX_DESCRIPTION_LENGTH = 500
# Real frontmatter is two or three levels deep; host fields such as tools may nest a little more.
MAX_FRONTMATTER_DEPTH = 10
# A full frontmatter is under 1,000 characters; the cap bounds how long parsing can take.
MAX_FRONTMATTER_CHARACTERS = 10_000
MAX_INTEGER_DIGITS = 4300  # Python 3.11's default, enforced so 3.10 behaves the same.
SECTIONS = ("Approach", "What you care about", "Output Format", "Rules", "Composition")
MAX_BODY_LINES = 150
HEADING = re.compile(r"(#{1,6}) (.*)")
FENCE = re.compile(r"(`{3,}|~{3,})")
# Eval case ids are likely to become folder names in the eval harness.
CASE_ID_FORMAT = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
MAX_CASE_ID_LENGTH = 40
MIN_SELECTED, MIN_SKIPPED, MIN_BEHAVIOUR = 2, 2, 1


@dataclass(frozen=True)
class Issue:
    """One template violation: the rule broken, where, and whether it blocks."""

    rule: str  # "PT-2"
    path: str  # "/abs/agents/buyer.md:2", or "/abs/agents/evals/buyer.json#selection[0].id"
    message: str
    level: str = "error"  # "error" or "warning"


@dataclass(frozen=True)
class Persona:
    """The frontmatter fields the orchestrator uses. A field that failed its rule is None."""

    name: str  # The file name without .md, which is the persona's identity
    description: str | None
    targets: tuple[str, ...] | None
    model: str | None
    tools: object | None


@dataclass(frozen=True)
class _Frontmatter:
    """The parsed frontmatter, the file line of each top-level key, and where the body starts."""

    fields: dict | None  # None when PT-1 failed
    key_lines: dict[str, int]
    body_start: (
        int | None
    )  # Index into the file's lines; None when there is no closing ---


def lint_persona_text(text: str, path: Path) -> list[Issue]:
    """Check a persona file's text against rules PT-1 to PT-5.

    path is used for the expected name and in each issue. Returns every violation found.
    """
    return _parse_persona(text, path)[1]


def _parse_persona(text: str, path: Path) -> tuple[Persona, list[Issue]]:
    """Check a persona file and return what could be read from it, with its issues."""
    lines = text.replace("\r\n", "\n").split("\n")
    frontmatter, issues = _read_frontmatter(lines, path)
    fields = frontmatter.fields or {}
    if frontmatter.fields is not None:
        field_issues = _check_fields(frontmatter, path)
        issues += field_issues
        failed = {issue.rule for issue in field_issues}
    else:
        failed = {"PT-2", "PT-3", "PT-4"}
    if (
        frontmatter.body_start is not None
    ):  # Without a closing --- the body's start is unknown.
        issues += _check_body(lines, frontmatter.body_start, path)

    def text_or_none(key):
        return fields.get(key) if isinstance(fields.get(key), str) else None

    persona = Persona(
        name=path.stem,
        description=text_or_none("description") if "PT-4" not in failed else None,
        targets=tuple(fields["targets"]) if "PT-3" not in failed else None,
        model=text_or_none("model"),
        tools=fields.get("tools"),
    )
    return persona, issues


def lint_evals(data: object, persona: Persona, path: Path) -> list[Issue]:
    """Check a persona's parsed evals file against rules PT-7, PT-8 and PT-12.

    persona.targets is None when the persona's targets failed PT-3; the rules that compare
    cases with the persona's targets are then skipped. Returns every violation found.
    """
    if not isinstance(data, dict):
        return [Issue("PT-6", str(path), "The evals file must be a JSON object.")]
    issues: list[Issue] = []

    def at(json_path):
        return f"{path}#{json_path}"

    if not isinstance(data.get("persona"), str):
        issues.append(
            Issue(
                "PT-7", at("persona"), "Missing 'persona': the persona's name, as text."
            )
        )
    elif data["persona"] != persona.name:
        issues.append(
            Issue(
                "PT-7",
                at("persona"),
                f"'persona' must be '{persona.name}', the persona's name.",
            )
        )
    seen: set[str] = set()
    selection = _case_list(data, "selection", at, issues)
    behaviour = _case_list(data, "behaviour", at, issues)
    for index, case in selection:
        issues += _check_case(case, f"selection[{index}]", at, seen, persona, "context")
        if "should_select" not in case:
            issues.append(
                Issue(
                    "PT-7",
                    at(f"selection[{index}].should_select"),
                    "Missing 'should_select': true or false.",
                )
            )
        elif not isinstance(case["should_select"], bool):
            issues.append(
                Issue(
                    "PT-7",
                    at(f"selection[{index}].should_select"),
                    "'should_select' must be true or false, not text.",
                )
            )
    for index, case in behaviour:
        issues += _check_case(case, f"behaviour[{index}]", at, seen, persona, "charter")
        issues += _check_expectations(case, f"behaviour[{index}]", at)
    issues += _check_case_counts(
        selection, behaviour, at, "selection" in data and "behaviour" in data
    )
    if persona.targets is not None:
        used = {
            kind
            for kind in (_target_type(case) for _, case in selection)
            if isinstance(kind, str)
        }
        for target in persona.targets:
            if target in TARGET_TYPES and target not in used:
                issues.append(
                    Issue(
                        "PT-12",
                        str(path),
                        f"No selection case uses target type '{target}', which the persona lists.",
                        "warning",
                    )
                )
    return issues


def _case_list(data: dict, key: str, at, issues: list[Issue]) -> list[tuple[int, dict]]:
    cases = data.get(key)
    if not isinstance(cases, list):
        issues.append(Issue("PT-7", at(key), f"Missing '{key}': a list of cases."))
        return []
    valid = []
    for index, case in enumerate(cases):
        if isinstance(case, dict):
            valid.append((index, case))
        else:
            issues.append(
                Issue("PT-7", at(f"{key}[{index}]"), "Each case must be an object.")
            )
    return valid


def _check_case(
    case: dict, where: str, at, seen: set[str], persona: Persona, text_key: str
) -> list[Issue]:
    """Check the fields every case has: id, target and its describing text."""
    issues = []
    case_id = case.get("id")
    if (
        not isinstance(case_id, str)
        or not CASE_ID_FORMAT.fullmatch(case_id)
        or len(case_id) > MAX_CASE_ID_LENGTH
    ):
        issues.append(
            Issue(
                "PT-7",
                at(f"{where}.id"),
                f"'id' must be lowercase letters, digits and single hyphens, at most {MAX_CASE_ID_LENGTH} characters.",
            )
        )
    elif case_id in seen:
        issues.append(
            Issue(
                "PT-7",
                at(f"{where}.id"),
                f"Duplicate id '{case_id}'. Ids are unique across the whole file.",
            )
        )
    else:
        seen.add(case_id)
    target = case.get("target")
    if not isinstance(target, dict):
        issues.append(
            Issue(
                "PT-7",
                at(f"{where}.target"),
                "Missing 'target': an object with 'type' and 'ref'.",
            )
        )
    else:
        kind = target.get("type")
        if kind not in TARGET_TYPES:
            issues.append(
                Issue(
                    "PT-7",
                    at(f"{where}.target.type"),
                    f"'type' must be one of {', '.join(TARGET_TYPES)}.",
                )
            )
        elif persona.targets is not None and kind not in persona.targets:
            issues.append(
                Issue(
                    "PT-8",
                    at(f"{where}.target.type"),
                    f"'{kind}' isn't in the persona's targets: {', '.join(persona.targets)}.",
                )
            )
        if not isinstance(target.get("ref"), str):
            issues.append(
                Issue(
                    "PT-7",
                    at(f"{where}.target.ref"),
                    "Missing 'ref': text naming the target.",
                )
            )
    if not isinstance(case.get(text_key), str) or not case[text_key].strip():
        issues.append(
            Issue(
                "PT-7",
                at(f"{where}.{text_key}"),
                f"'{text_key}' must be non-empty text.",
            )
        )
    return issues


def _check_expectations(case: dict, where: str, at) -> list[Issue]:
    expectations = case.get("expectations")
    if not isinstance(expectations, list) or not expectations:
        return [
            Issue(
                "PT-7",
                at(f"{where}.expectations"),
                "'expectations' must be a list of one or more statements.",
            )
        ]
    return [
        Issue(
            "PT-7",
            at(f"{where}.expectations[{index}]"),
            "Each expectation must be non-empty text.",
        )
        for index, item in enumerate(expectations)
        if not isinstance(item, str) or not item.strip()
    ]


def _check_case_counts(
    selection: list, behaviour: list, at, lists_present: bool
) -> list[Issue]:
    if not lists_present:
        return []  # A missing list is already reported.
    selected = sum(1 for _, case in selection if case.get("should_select") is True)
    skipped = sum(1 for _, case in selection if case.get("should_select") is False)
    issues = []
    if selected < MIN_SELECTED:
        issues.append(
            Issue(
                "PT-7",
                at("selection"),
                f"Needs at least {MIN_SELECTED} cases with should_select true; has {selected}.",
            )
        )
    if skipped < MIN_SKIPPED:
        issues.append(
            Issue(
                "PT-7",
                at("selection"),
                f"Needs at least {MIN_SKIPPED} cases with should_select false; has {skipped}.",
            )
        )
    if len(behaviour) < MIN_BEHAVIOUR:
        issues.append(
            Issue(
                "PT-7",
                at("behaviour"),
                f"Needs at least {MIN_BEHAVIOUR} behaviour case.",
            )
        )
    return issues


def _target_type(case: dict) -> object:
    target = case.get("target")
    return target.get("type") if isinstance(target, dict) else None


def lint_folders(folders: list[Path]) -> list[Issue]:
    """Lint every persona in the folders, with its evals file, and the folders themselves.

    Returns every issue found, in folder order. The folders must hold at least one persona
    between them, because linting nothing would look like a pass.
    """
    issues, personas = _scan_folders(folders)
    if not personas and not any(issue.rule == "PT-0" for issue in issues):
        issues.append(
            Issue(
                "PT-0",
                ", ".join(map(str, folders)),
                "No persona files found. A persona is a .md file whose first line is '---'.",
            )
        )
    for file, text in personas:
        issues += _lint_persona_file(file, text)
    return issues


def _scan_folders(folders: list[Path]) -> tuple[list[Issue], list[tuple[Path, str]]]:
    """Find the persona files in the folders (PT-0, PT-9, PT-13, PT-14).

    Returns the folder-level issues and each readable persona file, by real path, with its text.
    A folder given twice, or once through a symlink, is read once.
    """
    issues: list[Issue] = []
    personas: list[tuple[Path, str]] = []
    seen_folders: set[Path] = set()
    first_seen: dict[str, Path] = {}
    for folder in folders:
        if not folder.is_dir():
            issues.append(
                Issue(
                    "PT-0", str(folder), "This folder doesn't exist, or isn't a folder."
                )
            )
            continue
        real = folder.resolve()
        if real in seen_folders:
            continue
        seen_folders.add(real)
        names: set[str] = set()
        for file in sorted(real.glob("*.md")):
            # A folder or named pipe with a .md name is not a persona, and reading a pipe would hang.
            if file.name.lower() == "readme.md" or not file.is_file():
                continue
            text = _read_text(file, issues)
            if text is None:
                names.add(
                    file.stem
                )  # It may be a persona, so its evals file isn't an orphan.
                continue
            if text.replace("\r\n", "\n").split("\n", 1)[0].rstrip() != "---":
                issues.append(
                    Issue(
                        "PT-14",
                        str(file),
                        "Not a persona: its first line isn't '---'. It is left alone.",
                        "warning",
                    )
                )
                continue
            names.add(file.stem)
            if file.stem in first_seen:
                issues.append(
                    Issue(
                        "PT-9",
                        str(file),
                        f"Another persona has this name: {first_seen[file.stem]}. Rename one of them.",
                    )
                )
                continue
            first_seen[file.stem] = file
            personas.append((file, text))
        for evals in sorted((real / "evals").glob("*.json")):
            if evals.stem not in names:
                issues.append(
                    Issue(
                        "PT-13",
                        str(evals),
                        f"No persona '{evals.stem}.md' for this evals file.",
                        "warning",
                    )
                )
    return issues, personas


def _read_text(file: Path, issues: list[Issue]) -> str | None:
    """Read a file as UTF-8, ignoring a byte order mark, reporting PT-0 instead of raising."""
    try:
        return file.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        issues.append(Issue("PT-0", str(file), "Can't be read as UTF-8 text."))
    except OSError as error:
        issues.append(Issue("PT-0", str(file), f"Can't be read: {error.strerror}."))
    return None


def _lint_persona_file(file: Path, text: str) -> list[Issue]:
    """Lint one persona file and its evals file (PT-1 to PT-8, PT-10 to PT-12)."""
    persona, issues = _parse_persona(text, file)
    evals = _evals_issues(file, persona)
    if evals is None:
        evals = [
            Issue(
                "PT-6",
                str(_evals_path(file)),
                f"No evals file. Add evals/{file.stem}.json beside the persona.",
            )
        ]
    return issues + evals


def _evals_path(file: Path) -> Path:
    return file.parent / "evals" / f"{file.stem}.json"


def _evals_issues(file: Path, persona: Persona) -> list[Issue] | None:
    """Read and check a persona's evals file. Returns None if there is no evals file."""
    path = _evals_path(file)
    if not path.is_file():
        return None
    issues: list[Issue] = []
    text = _read_text(path, issues)
    if text is None:
        return issues
    try:
        data = json.loads(text, parse_int=_parse_int)
    except json.JSONDecodeError as error:
        return [
            Issue("PT-6", f"{path}:{error.lineno}", f"Not valid JSON: {error.msg}.")
        ]
    except (
        ValueError,
        RecursionError,
    ):  # A number too long to read, or nesting too deep
        return [
            Issue(
                "PT-6",
                str(path),
                "Not usable JSON: too deeply nested, or a number too long.",
            )
        ]
    return lint_evals(data, persona, path)


def list_personas(
    folders: list[Path], skip_evals: bool = False
) -> tuple[dict | None, list[Issue]]:
    """Summarise the usable personas in the folders for the test lead, and the skipped ones.

    Returns (summary, []) normally. A missing folder (PT-0) or two personas with the same name
    (PT-9) returns (None, those issues) instead: either would quietly change which personas a
    run uses, so the run has to stop. With skip_evals, evals/ is never read.
    """
    fatal = [
        Issue("PT-0", str(f), "This folder doesn't exist, or isn't a folder.")
        for f in folders
        if not f.is_dir()
    ]
    scan_issues, files = _scan_folders([f for f in folders if f.is_dir()])
    fatal += [issue for issue in scan_issues if issue.rule == "PT-9"]
    if fatal:
        return None, fatal
    summary: dict = {"personas": [], "skipped": []}
    for issue in scan_issues:
        if (
            issue.rule == "PT-0"
        ):  # A file that couldn't be read, so may or may not be a persona.
            summary["skipped"].append(
                {"path": issue.path, "issues": [dataclasses.asdict(issue)]}
            )
    for file, text in files:
        persona, issues = _parse_persona(text, file)
        if any(issue.level == "error" for issue in issues):
            summary["skipped"].append(
                {"path": str(file), "issues": [dataclasses.asdict(i) for i in issues]}
            )
            continue
        summary["personas"].append(
            {
                "name": persona.name,
                "description": persona.description,
                "targets": list(persona.targets),
                "model": persona.model,
                "tools": persona.tools,
                "evals": "not-checked" if skip_evals else _evals_status(file, persona),
                "path": str(file),
            }
        )
    return summary, []


def _evals_status(file: Path, persona: Persona) -> str:
    issues = _evals_issues(file, persona)
    if issues is None:
        return "missing"
    return "invalid" if any(issue.level == "error" for issue in issues) else "ok"


@dataclass(frozen=True)
class _Line:
    number: int  # Line number in the file
    text: str
    heading: tuple[int, str] | None  # (level, title) for a heading outside fenced code
    in_fence: bool


def _body_lines(lines: list[str], start: int) -> list[_Line]:
    """Classify each body line, so headings inside fenced code blocks aren't counted."""
    result, fence = [], None
    for index in range(start, len(lines)):
        text = lines[index].rstrip()
        marker = FENCE.match(text)
        if fence is None and marker:
            fence = marker.group(1)
            result.append(_Line(index + 1, text, None, True))
        elif fence is not None:
            # A fence closes at a line of the same character, at least as long, and nothing else.
            if (
                marker
                and marker.group(1)[0] == fence[0]
                and len(marker.group(1)) >= len(fence)
                and text == marker.group(1)
            ):
                fence = None
            result.append(_Line(index + 1, text, None, True))
        else:
            heading = HEADING.fullmatch(text)
            result.append(
                _Line(
                    index + 1,
                    text,
                    (len(heading.group(1)), heading.group(2).strip())
                    if heading
                    else None,
                    False,
                )
            )
    return result


def _check_body(lines: list[str], start: int, path: Path) -> list[Issue]:
    """Check the body's structure (PT-5) and its two warnings (PT-10, PT-11)."""
    body = _body_lines(lines, start)
    content = [line for line in body if line.text.strip()]

    def at(line):
        return f"{path}:{line.number}"

    issues: list[Issue] = []
    if not content:
        return [Issue("PT-5", f"{path}:{start + 1}", "The body is empty.")]
    if content[0].heading is None or content[0].heading[0] != 1:
        issues.append(
            Issue(
                "PT-5", at(content[0]), "The body must start with a '# Title' heading."
            )
        )
    for line in content[1:]:
        if line.heading and line.heading[0] == 1:
            issues.append(
                Issue("PT-5", at(line), "Only the first line of the body may be an H1.")
            )
    h2s = [line for line in content if line.heading and line.heading[0] == 2]
    opening = content[1 : content.index(h2s[0])] if h2s else content[1:]
    if not any(line.heading is None for line in opening):
        issues.append(
            Issue(
                "PT-5",
                at(content[0]),
                "Add an opening paragraph after the title, saying who the persona is.",
            )
        )
    issues += _check_sections(h2s, content, path)
    if content[-1].number - start > MAX_BODY_LINES:  # Trailing blank lines don't count.
        issues.append(
            Issue(
                "PT-10",
                str(path),
                f"The body is over {MAX_BODY_LINES} lines; a persona is loaded in full into its session.",
                "warning",
            )
        )
    return issues


def _check_sections(h2s: list[_Line], content: list[_Line], path: Path) -> list[Issue]:
    issues: list[Issue] = []
    known = {name.lower(): name for name in SECTIONS}
    found = []
    for line in h2s:
        title = line.heading[1]
        name = known.get(title.lower())
        if name is None:
            # A near miss such as "Rules:" is reported as a wrong name and then treated as that
            # section, so the one fault isn't also reported as a missing section.
            name = known.get(re.sub(r"[^a-z ]", "", title.lower()).strip())
            if name is None:
                issues.append(
                    Issue(
                        "PT-5",
                        f"{path}:{line.number}",
                        f"Unexpected section '{title}'. The sections are: {', '.join(SECTIONS)}.",
                    )
                )
                continue
            issues.append(
                Issue(
                    "PT-5",
                    f"{path}:{line.number}",
                    f"Section '{title}' should be named '{name}'.",
                )
            )
        if name in found:
            issues.append(
                Issue(
                    "PT-5",
                    f"{path}:{line.number}",
                    f"Section '{name}' appears more than once.",
                )
            )
            continue
        found.append(name)
        section = _section_content(line, h2s, content)
        if not section:
            issues.append(
                Issue("PT-5", f"{path}:{line.number}", f"Section '{name}' is empty.")
            )
        if name == "Output Format":
            if not any("exploratory-session" in part.text for part in section):
                issues.append(
                    Issue(
                        "PT-5",
                        f"{path}:{line.number}",
                        "Output Format must name the `exploratory-session` skill, which holds the shared format and safety limits.",
                    )
                )
            if any(part.in_fence for part in section):
                issues.append(
                    Issue(
                        "PT-11",
                        f"{path}:{line.number}",
                        "Output Format holds a code block. Point to the shared format instead of defining one.",
                        "warning",
                    )
                )
    for name in SECTIONS:
        if name not in found:
            issues.append(Issue("PT-5", str(path), f"Missing section: {name}."))
    present = [name for name in SECTIONS if name in found]
    if found != present:
        issues.append(
            Issue(
                "PT-5",
                str(path),
                f"Sections must be in this order: {', '.join(SECTIONS)}.",
            )
        )
    return issues


def _section_content(
    heading: _Line, h2s: list[_Line], content: list[_Line]
) -> list[_Line]:
    """The non-blank lines between an H2 and the next H2, or the end of the file."""
    following = [line for line in h2s if line.number > heading.number]
    end = following[0].number if following else float("inf")
    return [line for line in content if heading.number < line.number < end]


def _read_frontmatter(lines: list[str], path: Path) -> tuple[_Frontmatter, list[Issue]]:
    """Find and parse the YAML between the first line, ---, and the next --- line (PT-1)."""
    if not lines or lines[0].rstrip() != "---":
        return _Frontmatter(None, {}, None), [
            Issue("PT-1", f"{path}:1", "The file must start with a '---' line.")
        ]
    closing = next(
        (i for i, line in enumerate(lines[1:], start=1) if line.rstrip() == "---"), None
    )
    if closing is None:
        return _Frontmatter(None, {}, None), [
            Issue("PT-1", f"{path}:1", "The frontmatter has no closing '---' line.")
        ]
    source = "\n".join(lines[1:closing])
    try:
        problem = _unsafe_yaml(source)
        if problem is not None:
            line, message = problem
            return _Frontmatter(None, {}, closing + 1), [
                Issue("PT-1", f"{path}:{line}", message)
            ]
        node = yaml.compose(source, Loader=yaml.SafeLoader)
        fields = yaml.safe_load(source)
    except (
        ValueError
    ) as error:  # A value YAML can read but Python can't build, such as 2026-02-30
        return _Frontmatter(None, {}, closing + 1), [
            Issue(
                "PT-1",
                f"{path}:2",
                f"The frontmatter has a value that can't be read: {error}.",
            )
        ]
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        line = mark.line + 2 if mark else 1  # Frontmatter line 0 is line 2 of the file.
        reason = getattr(error, "problem", None) or "invalid YAML"
        return _Frontmatter(None, {}, closing + 1), [
            Issue(
                "PT-1", f"{path}:{line}", f"The frontmatter isn't valid YAML: {reason}."
            )
        ]
    if not isinstance(fields, dict):
        return _Frontmatter(None, {}, closing + 1), [
            Issue(
                "PT-1",
                f"{path}:2",
                "The frontmatter must be a set of 'key: value' lines.",
            )
        ]
    key_lines = {
        key.value: key.start_mark.line + 2
        for key, _ in node.value
        if isinstance(key.value, str)
    }
    return _Frontmatter(fields, key_lines, closing + 1), []


def _parse_int(text: str) -> int:
    if len(text.lstrip("-")) > MAX_INTEGER_DIGITS:
        raise ValueError("integer too long")
    return int(text)


def _unsafe_yaml(source: str) -> tuple[int, str] | None:
    """Find YAML that is costly to load: anchors and aliases, or deep nesting.

    Aliases let a few lines expand into a huge value, and PyYAML slows sharply with depth, so
    the events are read one at a time and the first problem stops the read. Returns the file
    line and a message, or None if the frontmatter is safe to load.
    """
    if len(source) > MAX_FRONTMATTER_CHARACTERS:
        return (
            2,
            f"The frontmatter is {len(source)} characters; the most is {MAX_FRONTMATTER_CHARACTERS}.",
        )
    depth = 0
    for event in yaml.parse(source, Loader=yaml.SafeLoader):
        line = event.start_mark.line + 2  # Frontmatter line 0 is line 2 of the file.
        if isinstance(event, yaml.AliasEvent) or getattr(event, "anchor", None):
            return line, "The frontmatter can't use YAML anchors (&) or aliases (*)."
        if isinstance(event, yaml.CollectionStartEvent):
            depth += 1
            if depth > MAX_FRONTMATTER_DEPTH:
                return (
                    line,
                    f"The frontmatter is nested more than {MAX_FRONTMATTER_DEPTH} levels deep.",
                )
        elif isinstance(event, yaml.CollectionEndEvent):
            depth -= 1
    return None


def _check_fields(frontmatter: _Frontmatter, path: Path) -> list[Issue]:
    issues: list[Issue] = []
    fields = frontmatter.fields

    def at(key):
        return (
            f"{path}:{frontmatter.key_lines[key]}"
            if key in frontmatter.key_lines
            else str(path)
        )

    def text(key: str, rule: str, required: bool = True) -> str | None:
        if key not in fields:
            if required:
                issues.append(Issue(rule, str(path), f"Missing '{key}'."))
            return None
        if not isinstance(fields[key], str):
            issues.append(
                Issue(rule, at(key), f"'{key}' must be text. Put the value in quotes.")
            )
            return None
        return fields[key]

    name = text("name", "PT-2")
    if name is not None:
        issues += [
            Issue("PT-2", at("name"), message) for message in _name_problems(name, path)
        ]
    issues += _check_targets(fields, at, path)
    description = text("description", "PT-4")
    if description is not None and not description.strip():
        issues.append(Issue("PT-4", at("description"), "'description' is blank."))
    elif description is not None and len(description) > MAX_DESCRIPTION_LENGTH:
        issues.append(
            Issue(
                "PT-4",
                at("description"),
                f"'description' is {len(description)} characters; the most is {MAX_DESCRIPTION_LENGTH}.",
            )
        )
    text("model", "PT-4", required=False)
    return issues


def _name_problems(name: str, path: Path) -> list[str]:
    problems = []
    if not NAME_FORMAT.fullmatch(name):
        problems.append(
            "'name' must be lowercase parts joined by single hyphens, each starting with a letter."
        )
    if len(name) > MAX_NAME_LENGTH:
        problems.append(
            f"'name' is {len(name)} characters; the most is {MAX_NAME_LENGTH}."
        )
    if name in RESERVED_NAMES:
        problems.append(f"'{name}' is reserved and can't be a persona name.")
    if name != path.stem:
        problems.append(f"'name' must match the file name, '{path.stem}'.")
    return problems


def _check_targets(fields: dict, at, path: Path) -> list[Issue]:
    if "targets" not in fields:
        return [
            Issue(
                "PT-3",
                str(path),
                f"Missing 'targets': a list of one or more of {', '.join(TARGET_TYPES)}.",
            )
        ]
    targets = fields["targets"]
    if not isinstance(targets, list) or not targets:
        return [
            Issue(
                "PT-3",
                at("targets"),
                f"'targets' must be a list of one or more of {', '.join(TARGET_TYPES)}.",
            )
        ]
    issues = []
    for item in targets:
        if item not in TARGET_TYPES:
            issues.append(
                Issue(
                    "PT-3",
                    at("targets"),
                    f"'{item}' isn't a target type. Use {', '.join(TARGET_TYPES)}.",
                )
            )
    if len(set(map(str, targets))) != len(targets):
        issues.append(
            Issue("PT-3", at("targets"), "Each target type may be listed once.")
        )
    return issues


def _report(issues: list[Issue]) -> int:
    """Print one line per issue and return the exit code: 1 if any issue is an error."""
    for issue in issues:
        print(f"{issue.level} {issue.rule} {issue.path}: {issue.message}")
    return 1 if any(issue.level == "error" for issue in issues) else 0


def main(argv: list[str] | None = None) -> int:
    """Run the command line interface. Returns 0 if there are no errors, 1 otherwise."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    lint = commands.add_parser(
        "lint", help="check persona folders against the template"
    )
    lint.add_argument(
        "--json", action="store_true", help="print the issues as a JSON list"
    )
    lint.add_argument("folders", nargs="+", type=Path)
    list_command = commands.add_parser(
        "list", help="print the usable personas as JSON, for the test lead"
    )
    list_command.add_argument(
        "--skip-evals",
        action="store_true",
        help="don't read evals/; mark every persona not-checked",
    )
    list_command.add_argument("folders", nargs="+", type=Path)
    args = parser.parse_args(argv)
    if yaml is None:
        print(
            "error: PyYAML is needed to read persona frontmatter. Install it with: pip install pyyaml"
        )
        return 1
    if args.command == "list":
        summary, fatal = list_personas(args.folders, args.skip_evals)
        if summary is None:
            return _report(fatal)
        print(json.dumps(summary, indent=2, default=str))
        return 0
    issues = lint_folders(args.folders)
    if args.json:
        print(
            json.dumps(
                [dataclasses.asdict(issue) for issue in issues], indent=2, default=str
            )
        )
        return 1 if any(issue.level == "error" for issue in issues) else 0
    return _report(issues)


if __name__ == "__main__":
    sys.exit(main())
