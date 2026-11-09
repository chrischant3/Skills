#!/usr/bin/env python3
"""Validate exploratory test findings against the findings contract.

Usage:
    findings.py check-session <run-dir>/sessions/<session-id>.json

The contract is defined in SPEC-findings-contract.md. Every violation is reported in one pass,
each with its rule id (FC-0 to FC-9) and the JSON path of the fault. Nothing is ever raised
for bad input: an unreadable file or a wrong type is reported like any other violation.
"""

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

STOPPED_BECAUSE = {"time-box", "charter-complete", "blocked"}
FINDING_KINDS = {"defect", "observation", "requirement-issue"}
ISSUE_TYPES = {"ambiguity", "missing-scenario", "contradiction", "untestable", "unmet-need"}
FILE_EVIDENCE_TYPES = {"screenshot", "response", "log"}
EVIDENCE_TYPES = FILE_EVIDENCE_TYPES | {"quote"}

SESSION_ID_FORMAT = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*-[0-9]+")

# Required text fields for each kind of raw finding, beyond id, kind and title.
FINDING_TEXT_FIELDS = {
    "defect": ["where", "expected", "actual"],
    "observation": ["experienced", "persona_impact"],
    "requirement-issue": [],
}
FINDING_OPTIONAL_TEXT_FIELDS = {
    "defect": ["persona_impact"],
    "observation": ["where"],
    "requirement-issue": ["persona_impact"],
}


@dataclass(frozen=True)
class Issue:
    """One contract violation: the rule broken, where, and whether it blocks the build."""

    rule: str  # "FC-4"
    path: str  # "findings[0].evidence[1].path"
    message: str
    level: str = "error"  # "error" or "warning"


class _Checker:
    """Collects issues while reading fields, so callers never index into unchecked data."""

    def __init__(self) -> None:
        self.issues: list[Issue] = []

    def error(self, rule: str, path: str, message: str) -> None:
        self.issues.append(Issue(rule, path, message))

    def field(self, obj: dict, key: str, path: str, kind: type, required: bool = True, allow_empty: bool = False):
        """Return obj[key] if it is present with the right type, else report and return None.

        Blank text and empty lists count as missing for required fields unless allow_empty is set.
        """
        where = f"{path}.{key}" if path else key
        if key not in obj or obj[key] is None:
            if required:
                self.error("FC-1", where, "Required field is missing.")
            return None
        value = obj[key]
        # bool is a subclass of int in Python, so it is excluded where a number is expected.
        if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):
            self.error("FC-0", where, f"Expected {_TYPE_NAMES[kind]}.")
            return None
        if required and not allow_empty and kind in (str, list) and not (value.strip() if kind is str else value):
            self.error("FC-1", where, "Required field is empty.")
            return None
        return value

    def text(self, obj: dict, key: str, path: str, required: bool = True) -> str | None:
        return self.field(obj, key, path, str, required)

    def choice(self, obj: dict, key: str, path: str, allowed: set[str]) -> str | None:
        value = self.text(obj, key, path)
        if value is not None and value not in allowed:
            self.error("FC-1", f"{path}.{key}" if path else key, f"Must be one of: {', '.join(sorted(allowed))}.")
            return None
        return value

    def text_list(self, obj: dict, key: str, path: str, required: bool = True) -> list[str] | None:
        items = self.field(obj, key, path, list, required)
        if items is None:
            return None
        where = f"{path}.{key}" if path else key
        for index, item in enumerate(items):
            if not isinstance(item, str):
                self.error("FC-0", f"{where}[{index}]", "Expected text.")
        return items


_TYPE_NAMES = {str: "text", list: "a list", dict: "an object", bool: "true or false", int: "a number"}


def validate_session(data: object, session_id: str) -> list[Issue]:
    """Check one session findings file against the session findings contract.

    data is the parsed JSON. session_id is the id the file is expected to carry, taken from
    its file name. Returns every violation found; an empty list means the file is valid.
    """
    check = _Checker()
    if not isinstance(data, dict):
        check.error("FC-0", "(file)", "Expected a JSON object.")
        return check.issues

    _check_session_block(check, data, session_id)
    findings = check.field(data, "findings", "", list, allow_empty=True)
    seen: set[str] = set()
    for index, finding in enumerate(findings or []):
        _check_raw_finding(check, finding, f"findings[{index}]", session_id, seen)
    check.text_list(data, "coverage", "", required=False)
    check.text(data, "notes", "", required=False)
    return check.issues


def _check_session_block(check: _Checker, data: dict, session_id: str) -> None:
    session = check.field(data, "session", "", dict)
    if session is None:
        return
    check.choice(session, "stopped_because", "session", STOPPED_BECAUSE)
    actual_id = check.text(session, "id", "session")
    if actual_id is None:
        return
    if not SESSION_ID_FORMAT.fullmatch(actual_id):
        check.error("FC-2", "session.id", "Must be lowercase letters, digits and hyphens, ending in a hyphen and a number.")
    if actual_id != session_id:
        check.error("FC-3", "session.id", f"Must match the file name: expected '{session_id}'.")


def _check_raw_finding(check: _Checker, finding: object, path: str, session_id: str, seen: set[str]) -> None:
    if not isinstance(finding, dict):
        check.error("FC-0", path, "Expected an object.")
        return
    _check_finding_id(check, finding, path, session_id, seen)
    check.text(finding, "title", path)
    kind = check.choice(finding, "kind", path, FINDING_KINDS)
    if kind is None:
        return  # Without a known kind there is no telling which other fields apply.

    for key in FINDING_TEXT_FIELDS[kind]:
        check.text(finding, key, path)
    for key in FINDING_OPTIONAL_TEXT_FIELDS[kind]:
        check.text(finding, key, path, required=False)
    if kind == "defect":
        check.text_list(finding, "steps", path)
        _check_defect_evidence(check, finding, path)
    elif kind == "observation":
        _check_evidence_items(check, finding, path, required=False)
    else:
        check.choice(finding, "issue_type", path, ISSUE_TYPES)
        _check_quote_or_gap(check, finding, path)


def _check_finding_id(check: _Checker, finding: dict, path: str, session_id: str, seen: set[str]) -> None:
    finding_id = check.text(finding, "id", path)
    if finding_id is None:
        return
    if not re.fullmatch(re.escape(session_id) + r"-F[0-9]+", finding_id):
        check.error("FC-3", f"{path}.id", f"Must be the session id, then '-F' and a number, such as '{session_id}-F1'.")
    if finding_id in seen:
        check.error("FC-2", f"{path}.id", f"Duplicate id '{finding_id}'.")
    seen.add(finding_id)


def _check_evidence_items(check: _Checker, record: dict, path: str, key: str = "evidence", required: bool = True) -> list:
    """Check each evidence item's own fields. Returns the items that are objects."""
    items = check.field(record, key, path, list, required, allow_empty=True)
    valid = []
    for index, item in enumerate(items or []):
        item_path = f"{path}.{key}[{index}]"
        if not isinstance(item, dict):
            check.error("FC-0", item_path, "Expected an object.")
            continue
        valid.append(item)
        kind = check.choice(item, "type", item_path, EVIDENCE_TYPES)
        if kind in FILE_EVIDENCE_TYPES:
            check.text(item, "path", item_path)
        elif kind == "quote":
            check.text(item, "text", item_path)
            check.text(item, "source", item_path)
    return valid


def _check_defect_evidence(check: _Checker, defect: dict, path: str) -> None:
    """A defect needs at least one file as evidence; a quote on its own doesn't prove it."""
    items = _check_evidence_items(check, defect, path)
    if isinstance(defect.get("evidence"), list) and not any(isinstance(i.get("path"), str) for i in items):
        check.error("FC-6", f"{path}.evidence", "A defect needs at least one evidence item with a path to a file.")


def _check_quote_or_gap(check: _Checker, finding: dict, path: str) -> None:
    """A requirements issue rests on exact wording, or on a described gap where wording should be."""
    if finding.get("gap") is True:
        check.text(finding, "missing", path)
    elif "quote" in finding:
        check.text(finding, "quote", path)
        check.text(finding, "locator", path)
    else:
        check.error("FC-1", path, "Needs either 'quote' and 'locator', or 'gap': true and 'missing'.")


def _read_json(path: Path) -> tuple[object, list[Issue]]:
    """Read and parse a JSON file. Any failure is returned as an FC-0 issue, never raised."""
    try:
        return json.loads(path.read_text(encoding="utf-8")), []
    except OSError as error:
        return None, [Issue("FC-0", "(file)", f"Cannot read {path}: {error.strerror}.")]
    except UnicodeDecodeError:
        return None, [Issue("FC-0", "(file)", f"{path} is not UTF-8 text.")]
    except json.JSONDecodeError as error:
        return None, [Issue("FC-0", "(file)", f"{path} is not valid JSON: {error.msg} at line {error.lineno}.")]


def _report(issues: list[Issue]) -> int:
    """Print one line per issue and return the exit code: 1 if any issue is an error."""
    for issue in issues:
        print(f"{issue.level} {issue.rule} {issue.path}: {issue.message}")
    return 1 if any(issue.level == "error" for issue in issues) else 0


def check_session_file(path: Path) -> list[Issue]:
    """Check one session findings file on its own, taking the expected session id from its name."""
    data, issues = _read_json(path)
    return issues or validate_session(data, path.stem)


def main(argv: list[str] | None = None) -> int:
    """Run the command line interface. Returns 0 if there are no errors, 1 otherwise."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check-session", help="check one session findings file")
    check.add_argument("file", type=Path)
    args = parser.parse_args(argv)
    return _report(check_session_file(args.file))


if __name__ == "__main__":
    sys.exit(main())
