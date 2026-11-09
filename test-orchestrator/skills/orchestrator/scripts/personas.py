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
import re
import sys
from dataclasses import dataclass
from pathlib import Path

try:
    import yaml
except ImportError:  # Reported by main(), so a missing package gives an instruction, not a traceback.
    yaml = None

TARGET_TYPES = ("browser", "api", "requirement")
RESERVED_NAMES = {"baseline", "test-lead"}
# Parts start with a letter, so a name can't end in "-2": session "buyer-2" is always persona "buyer".
NAME_FORMAT = re.compile(r"[a-z][a-z0-9]*(-[a-z][a-z0-9]*)*")
MAX_NAME_LENGTH = 40
MAX_DESCRIPTION_LENGTH = 500


@dataclass(frozen=True)
class Issue:
    """One template violation: the rule broken, where, and whether it blocks."""

    rule: str  # "PT-2"
    path: str  # "/abs/agents/buyer.md:2", or "/abs/agents/evals/buyer.json#selection[0].id"
    message: str
    level: str = "error"  # "error" or "warning"


@dataclass(frozen=True)
class _Frontmatter:
    """The parsed frontmatter, the file line of each top-level key, and where the body starts."""

    fields: dict | None  # None when PT-1 failed
    key_lines: dict[str, int]
    body_start: int | None  # Index into the file's lines; None when there is no closing ---


def lint_persona_text(text: str, path: Path) -> list[Issue]:
    """Check a persona file's text against rules PT-1 to PT-5.

    path is used for the expected name and in each issue. Returns every violation found.
    """
    lines = text.replace("\r\n", "\n").split("\n")
    frontmatter, issues = _read_frontmatter(lines, path)
    if frontmatter.fields is not None:
        issues += _check_fields(frontmatter, path)
    return issues


def _read_frontmatter(lines: list[str], path: Path) -> tuple[_Frontmatter, list[Issue]]:
    """Find and parse the YAML between the first line, ---, and the next --- line (PT-1)."""
    if not lines or lines[0].rstrip() != "---":
        return _Frontmatter(None, {}, None), [Issue("PT-1", f"{path}:1", "The file must start with a '---' line.")]
    closing = next((i for i, line in enumerate(lines[1:], start=1) if line.rstrip() == "---"), None)
    if closing is None:
        return _Frontmatter(None, {}, None), [Issue("PT-1", f"{path}:1", "The frontmatter has no closing '---' line.")]
    source = "\n".join(lines[1:closing])
    try:
        node = yaml.compose(source, Loader=yaml.SafeLoader)
        fields = yaml.safe_load(source)
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        line = mark.line + 2 if mark else 1  # Frontmatter line 0 is line 2 of the file.
        reason = getattr(error, "problem", None) or "invalid YAML"
        return _Frontmatter(None, {}, closing + 1), [Issue("PT-1", f"{path}:{line}", f"The frontmatter isn't valid YAML: {reason}.")]
    if not isinstance(fields, dict):
        return _Frontmatter(None, {}, closing + 1), [Issue("PT-1", f"{path}:2", "The frontmatter must be a set of 'key: value' lines.")]
    key_lines = {key.value: key.start_mark.line + 2 for key, _ in node.value if isinstance(key.value, str)}
    return _Frontmatter(fields, key_lines, closing + 1), []


def _check_fields(frontmatter: _Frontmatter, path: Path) -> list[Issue]:
    issues: list[Issue] = []
    fields, at = frontmatter.fields, lambda key: f"{path}:{frontmatter.key_lines[key]}"

    def text(key: str, rule: str, required: bool = True) -> str | None:
        if key not in fields:
            if required:
                issues.append(Issue(rule, str(path), f"Missing '{key}'."))
            return None
        if not isinstance(fields[key], str):
            issues.append(Issue(rule, at(key), f"'{key}' must be text. Put the value in quotes."))
            return None
        return fields[key]

    name = text("name", "PT-2")
    if name is not None:
        issues += [Issue("PT-2", at("name"), message) for message in _name_problems(name, path)]
    issues += _check_targets(fields, at, path)
    description = text("description", "PT-4")
    if description is not None and not description.strip():
        issues.append(Issue("PT-4", at("description"), "'description' is blank."))
    elif description is not None and len(description) > MAX_DESCRIPTION_LENGTH:
        issues.append(Issue("PT-4", at("description"), f"'description' is {len(description)} characters; the most is {MAX_DESCRIPTION_LENGTH}."))
    text("model", "PT-4", required=False)
    return issues


def _name_problems(name: str, path: Path) -> list[str]:
    problems = []
    if not NAME_FORMAT.fullmatch(name):
        problems.append("'name' must be lowercase parts joined by single hyphens, each starting with a letter.")
    if len(name) > MAX_NAME_LENGTH:
        problems.append(f"'name' is {len(name)} characters; the most is {MAX_NAME_LENGTH}.")
    if name in RESERVED_NAMES:
        problems.append(f"'{name}' is reserved and can't be a persona name.")
    if name != path.stem:
        problems.append(f"'name' must match the file name, '{path.stem}'.")
    return problems


def _check_targets(fields: dict, at, path: Path) -> list[Issue]:
    if "targets" not in fields:
        return [Issue("PT-3", str(path), f"Missing 'targets': a list of one or more of {', '.join(TARGET_TYPES)}.")]
    targets = fields["targets"]
    if not isinstance(targets, list) or not targets:
        return [Issue("PT-3", at("targets"), f"'targets' must be a list of one or more of {', '.join(TARGET_TYPES)}.")]
    issues = []
    for item in targets:
        if item not in TARGET_TYPES:
            issues.append(Issue("PT-3", at("targets"), f"'{item}' isn't a target type. Use {', '.join(TARGET_TYPES)}."))
    if len(set(map(str, targets))) != len(targets):
        issues.append(Issue("PT-3", at("targets"), "Each target type may be listed once."))
    return issues


def _report(issues: list[Issue]) -> int:
    """Print one line per issue and return the exit code: 1 if any issue is an error."""
    for issue in issues:
        print(f"{issue.level} {issue.rule} {issue.path}: {issue.message}")
    return 1 if any(issue.level == "error" for issue in issues) else 0


def main(argv: list[str] | None = None) -> int:
    """Run the command line interface. Returns 0 if there are no errors, 1 otherwise."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    lint = commands.add_parser("lint", help="check persona folders against the template")
    lint.add_argument("folders", nargs="+", type=Path)
    args = parser.parse_args(argv)
    if yaml is None:
        print("error: PyYAML is needed to read persona frontmatter. Install it with: pip install pyyaml")
        return 1
    issues = []
    for folder in args.folders:
        for file in sorted(folder.glob("*.md")):
            issues += lint_persona_text(file.read_text(encoding="utf-8"), file.resolve())
    return _report(issues)


if __name__ == "__main__":
    sys.exit(main())
