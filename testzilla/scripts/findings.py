#!/usr/bin/env python3
"""Validate exploratory test findings against the findings contract.

Usage:
    findings.py check-session <run-dir>/sessions/<session-id>.json
    findings.py build <run-dir>

`build` validates findings.json and the session files, then writes report.md. If anything is
wrong it writes no report and removes an earlier one, so a stale report can't survive.

The contract is defined in SPEC-findings-contract.md. Every violation is reported in one pass,
each with its rule id (FC-0 to FC-9) and the JSON path of the fault. Nothing is ever raised
for bad input: an unreadable file or a wrong type is reported like any other violation.
"""

import argparse
import datetime
import json
import os
import re
import sys
import tempfile
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

STOPPED_BECAUSE = {"time-box", "charter-complete", "blocked"}
FINDING_KINDS = {"defect", "observation", "requirement-issue"}
ISSUE_TYPES = {
    "ambiguity",
    "missing-scenario",
    "contradiction",
    "untestable",
    "unmet-need",
}
FILE_EVIDENCE_TYPES = {"screenshot", "response", "log"}
EVIDENCE_TYPES = FILE_EVIDENCE_TYPES | {"quote"}

MODES = {"exploratory", "requirements"}
TARGET_TYPES = {"browser", "api", "requirement"}
SESSION_STATUSES = {"completed", "failed"}
SEVERITIES = {"high", "medium", "low"}
RESERVED_PERSONA_NAMES = {"baseline", "test-lead"}

SESSION_ID_FORMAT = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*-[0-9]+")
RUN_ID_FORMAT = re.compile(r"\d{4}-\d{2}-\d{2}-[a-z0-9]+(-[a-z0-9]+)*")
DATE_FORMAT = re.compile(r"\d{4}-\d{2}-\d{2}")

# The triaged record lists in a run file, with the id prefix each one uses.
RECORD_PREFIXES = {
    "defects": "D",
    "observations": "O",
    "requirements_findings": "RQ",
    "unconfirmed": "U",
    "rejected": "X",
}
RECORD_LABELS = {
    "defects": "Confirmed defects",
    "observations": "Observations",
    "requirements_findings": "Requirements findings",
    "unconfirmed": "Unconfirmed findings",
    "rejected": "Rejected findings",
}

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

    def warning(self, path: str, message: str) -> None:
        self.issues.append(Issue("FC-9", path, message, "warning"))

    def field(
        self,
        obj: dict,
        key: str,
        path: str,
        kind: type,
        required: bool = True,
        allow_empty: bool = False,
    ):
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
        if (
            required
            and not allow_empty
            and kind in (str, list)
            and not (value.strip() if kind is str else value)
        ):
            self.error("FC-1", where, "Required field is empty.")
            return None
        return value

    def text(self, obj: dict, key: str, path: str, required: bool = True) -> str | None:
        return self.field(obj, key, path, str, required)

    def choice(self, obj: dict, key: str, path: str, allowed: set[str]) -> str | None:
        value = self.text(obj, key, path)
        if value is not None and value not in allowed:
            self.error(
                "FC-1",
                f"{path}.{key}" if path else key,
                f"Must be one of: {', '.join(sorted(allowed))}.",
            )
            return None
        return value

    def text_list(
        self, obj: dict, key: str, path: str, required: bool = True
    ) -> list[str] | None:
        items = self.field(obj, key, path, list, required)
        if items is None:
            return None
        where = f"{path}.{key}" if path else key
        for index, item in enumerate(items):
            if not isinstance(item, str):
                self.error("FC-0", f"{where}[{index}]", "Expected text.")
            elif not item.strip():
                self.error("FC-1", f"{where}[{index}]", "Blank entry.")
        return items


_TYPE_NAMES = {
    str: "text",
    list: "a list",
    dict: "an object",
    bool: "true or false",
    int: "a number",
}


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
        check.error(
            "FC-2",
            "session.id",
            "Must be lowercase letters, digits and hyphens, ending in a hyphen and a number.",
        )
    if actual_id != session_id:
        check.error(
            "FC-3", "session.id", f"Must match the file name: expected '{session_id}'."
        )


def _check_raw_finding(
    check: _Checker, finding: object, path: str, session_id: str, seen: set[str]
) -> None:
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


def _check_finding_id(
    check: _Checker, finding: dict, path: str, session_id: str, seen: set[str]
) -> None:
    finding_id = check.text(finding, "id", path)
    if finding_id is None:
        return
    if not re.fullmatch(re.escape(session_id) + r"-F[0-9]+", finding_id):
        check.error(
            "FC-3",
            f"{path}.id",
            f"Must be the session id, then '-F' and a number, such as '{session_id}-F1'.",
        )
    if finding_id in seen:
        check.error("FC-2", f"{path}.id", f"Duplicate id '{finding_id}'.")
    seen.add(finding_id)


def _check_evidence_items(
    check: _Checker,
    record: dict,
    path: str,
    key: str = "evidence",
    required: bool = True,
    allow_empty: bool = True,
) -> list:
    """Check each evidence item's own fields. Returns the items that are objects."""
    items = check.field(record, key, path, list, required, allow_empty)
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
            check.text(item, "path", item_path, required=False)
    return valid


def _check_defect_evidence(check: _Checker, defect: dict, path: str) -> None:
    """A defect needs at least one file as evidence; a quote on its own doesn't prove it."""
    items = _check_evidence_items(check, defect, path)
    has_file = any(
        str(i.get("type")) in FILE_EVIDENCE_TYPES and isinstance(i.get("path"), str)
        for i in items
    )
    if isinstance(defect.get("evidence"), list) and not has_file:
        check.error(
            "FC-6",
            f"{path}.evidence",
            "A defect needs at least one evidence item with a path to a file.",
        )


def _check_quote_or_gap(check: _Checker, finding: dict, path: str) -> None:
    """A requirements issue rests on exact wording, or on a described gap where wording should be."""
    if finding.get("gap") is True:
        check.text(finding, "missing", path)
    elif "quote" in finding:
        check.text(finding, "quote", path)
        check.text(finding, "locator", path)
    else:
        check.error(
            "FC-1",
            path,
            "Needs either 'quote' and 'locator', or 'gap': true and 'missing'.",
        )


def validate_run(run: object, run_dir: Path) -> list[Issue]:
    """Check a run file and its session files against the contract.

    run is the parsed findings.json and run_dir the directory it came from. Returns every
    violation found. The run is valid if no issue has level "error".
    """
    return _validate(run, run_dir)[0]


def _validate(run: object, run_dir: Path) -> tuple[list[Issue], dict[str, dict]]:
    """Validate a run. Also returns the session files that were read, keyed by session id."""
    check = _Checker()
    if not isinstance(run, dict):
        check.error("FC-0", "(file)", "Expected a JSON object.")
        return check.issues, {}

    block = check.field(run, "run", "", dict)
    mode = None
    sessions: dict[str, dict] = {}
    if block is not None:
        mode = _check_run_block(check, block, run_dir)
        sessions = _check_session_files(check, block, run_dir)
    records = {name: _record_list(check, run, name) for name in RECORD_PREFIXES}
    _check_record_ids(check, records)
    for name, items in records.items():
        for path, record in items:
            _check_record(check, name, record, path, mode)
    _check_record_paths(check, records, run_dir)
    if mode == "requirements" and block is not None:
        _check_requirements_mode(
            check, block, records["requirements_findings"], run_dir
        )
    _check_mode_matches_records(check, mode, records)
    _check_accounting(check, sessions, records)
    _check_warnings(check, block, sessions, records, run_dir)
    return check.issues, sessions


def _check_run_block(check: _Checker, block: dict, run_dir: Path) -> str | None:
    """Check the `run` object. Returns the mode when it is valid, for rules that depend on it."""
    _check_run_id_and_date(check, block)
    mode = check.choice(block, "mode", "run", MODES)
    target = check.field(block, "target", "run", dict)
    target_type = None
    if target is not None:
        target_type = check.choice(target, "type", "run.target", TARGET_TYPES)
        check.text(target, "ref", "run.target")
    if (
        mode
        and target_type
        and (mode == "requirements") != (target_type == "requirement")
    ):
        check.error(
            "FC-8",
            "run.mode",
            "Mode 'requirements' goes with target type 'requirement', and only with it.",
        )
    check.field(block, "isolated", "run", bool)
    check.text(block, "context", "run", required=False)
    _check_inputs(check, block, run_dir)
    test_lead = check.field(block, "test_lead", "run", dict)
    if test_lead is not None:
        check.text(test_lead, "model", "run.test_lead")
        _check_usage(check, test_lead, "run.test_lead")
    entries = check.field(block, "sessions", "run", list)
    seen: set[str] = set()
    for index, entry in enumerate(entries or []):
        _check_session_entry(check, entry, f"run.sessions[{index}]", seen)
    return mode


def _check_run_id_and_date(check: _Checker, block: dict) -> None:
    run_id = check.text(block, "id", "run")
    date = check.text(block, "date", "run")
    if date is not None and not _is_iso_date(date):
        check.error("FC-2", "run.date", "Must be a date written as YYYY-MM-DD.")
        date = None
    if run_id is None:
        return
    if not RUN_ID_FORMAT.fullmatch(run_id):
        check.error(
            "FC-2",
            "run.id",
            "Must be a date, a hyphen, then lowercase letters, digits and hyphens.",
        )
    elif date is not None and not run_id.startswith(date + "-"):
        check.error("FC-2", "run.id", f"Must start with the run's date, '{date}'.")


def _is_iso_date(text: str) -> bool:
    if not DATE_FORMAT.fullmatch(text):
        return False
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return False
    return True


def _check_inputs(check: _Checker, block: dict, run_dir: Path) -> None:
    inputs = check.field(block, "inputs", "run", dict)
    for key in ("requirements_analysis", "requirement_source"):
        name = check.text(inputs or {}, key, "run.inputs", required=False)
        if name is not None and not _is_file(run_dir / name):
            check.error("FC-0", f"run.inputs.{key}", f"File not found: {name}.")


def _is_file(path: Path) -> bool:
    """Path.is_file, but False instead of raising for a NUL byte or a name too long for the OS."""
    try:
        return path.is_file()
    except (OSError, ValueError):
        return False


def _check_usage(check: _Checker, obj: dict, path: str) -> None:
    check.field(obj, "total_tokens", path, int, required=False)
    check.field(obj, "duration_ms", path, int, required=False)


def _check_session_entry(
    check: _Checker, entry: object, path: str, seen: set[str]
) -> None:
    if not isinstance(entry, dict):
        check.error("FC-0", path, "Expected an object.")
        return
    session_id = check.text(entry, "id", path)
    if session_id is not None:
        if not SESSION_ID_FORMAT.fullmatch(session_id):
            check.error(
                "FC-2",
                f"{path}.id",
                "Must be lowercase letters, digits and hyphens, ending in a hyphen and a number.",
            )
        if session_id in seen:
            check.error("FC-2", f"{path}.id", f"Duplicate id '{session_id}'.")
        seen.add(session_id)
    if "persona" not in entry:
        check.error(
            "FC-1",
            f"{path}.persona",
            "Required field is missing. Use null for a baseline session.",
        )
    persona = check.text(entry, "persona", path, required=False)
    if persona in RESERVED_PERSONA_NAMES:
        check.error(
            "FC-2",
            f"{path}.persona",
            "'baseline' and 'test-lead' are reserved and can't be persona names.",
        )
    if session_id is not None and (persona is not None or entry.get("persona") is None):
        owner = persona or "baseline"
        if not re.fullmatch(re.escape(owner) + r"-[0-9]+", session_id):
            check.error(
                "FC-3",
                f"{path}.id",
                f"Must be '{owner}', a hyphen and a number, such as '{owner}-1'.",
            )
    check.text(entry, "charter", path)
    by_requests = check.field(entry, "request_limit", path, int, required=False)
    check.field(entry, "time_box_minutes", path, int, required=by_requests is None)
    check.text(entry, "model", path)
    if check.choice(entry, "status", path, SESSION_STATUSES) == "failed":
        check.text(entry, "failure", path)
    check.field(entry, "persona_validated", path, bool, required=False)
    _check_usage(check, entry, path)


def _check_session_files(
    check: _Checker, block: dict, run_dir: Path
) -> dict[str, dict]:
    """Read and check the session file of every completed session. Returns the readable ones."""
    sessions: dict[str, dict] = {}
    entries = block.get("sessions")
    entries = (
        [entry for entry in entries if isinstance(entry, dict)]
        if isinstance(entries, list)
        else []
    )
    known_ids = {entry["id"] for entry in entries if isinstance(entry.get("id"), str)}
    for index, entry in enumerate(entries):
        if entry.get("status") != "completed":
            continue  # A failed session's file, if it left one, is not read.
        session_id = entry.get("id")
        if not isinstance(session_id, str) or not SESSION_ID_FORMAT.fullmatch(
            session_id
        ):
            continue
        name = f"sessions/{session_id}.json"
        if not _is_file_inside(run_dir, name, "sessions"):
            check.error(
                "FC-3",
                f"run.sessions[{index}].id",
                f"No session file at {name}. If the session crashed, record it as failed.",
            )
            continue
        data, issues = _read_json(run_dir / name)
        issues = issues or validate_session(data, session_id)
        check.issues += [
            Issue(i.rule, f"{name}:{i.path}", i.message, i.level) for i in issues
        ]
        if isinstance(data, dict):
            sessions[session_id] = data
            for where, value in _session_evidence_paths(data):
                _check_path(
                    check, run_dir, value, f"{name}:{where}", f"evidence/{session_id}"
                )
    for file in sorted((run_dir / "sessions").glob("*.json")):
        if file.stem not in known_ids:
            check.error(
                "FC-3",
                f"sessions/{file.name}",
                "No session in run.sessions has this file's name as its id.",
            )
    return sessions


def _is_file_inside(run_dir: Path, name: str, folder: str) -> bool:
    """True if name is a regular file inside folder of the run directory, after resolving links.

    A named pipe, or a symlink out of the run directory, is not, so neither is ever read.
    """
    root = run_dir.resolve()
    try:
        resolved = (root / name).resolve()
        return resolved.is_relative_to(root / folder) and resolved.is_file()
    except (
        OSError,
        RuntimeError,
        ValueError,
    ):  # Loops, NUL bytes, names too long for the OS
        return False


def _record_list(check: _Checker, run: dict, name: str) -> list[tuple[str, dict]]:
    """Return a record list's entries with their JSON paths. A missing list is an empty one."""
    items = check.field(run, name, "", list, required=False)
    records = []
    for index, item in enumerate(items or []):
        if isinstance(item, dict):
            records.append((f"{name}[{index}]", item))
        else:
            check.error("FC-0", f"{name}[{index}]", "Expected an object.")
    return records


def _check_record_ids(
    check: _Checker, records: dict[str, list[tuple[str, dict]]]
) -> None:
    seen: set[str] = set()
    for name, items in records.items():
        prefix = RECORD_PREFIXES[name]
        for path, record in items:
            record_id = check.text(record, "id", path)
            if record_id is None:
                continue
            if not re.fullmatch(prefix + r"-[0-9]{2,}", record_id):
                check.error(
                    "FC-2",
                    f"{path}.id",
                    f"Must be '{prefix}-' and two or more digits, such as '{prefix}-01'.",
                )
            if record_id in seen:
                check.error("FC-2", f"{path}.id", f"Duplicate id '{record_id}'.")
            seen.add(record_id)


def _check_record(
    check: _Checker, name: str, record: dict, path: str, mode: str | None
) -> None:
    """Check the required fields of one triaged record."""
    check.text(record, "title", path)
    check.text_list(record, "found_by", path)
    check.text(record, "part", path, required=False)
    if name == "defects":
        _check_defect_fields(check, record, path)
    elif name == "observations":
        check.text(record, "experienced", path)
        check.text(record, "why_it_matters", path)
        check.text(record, "where", path, required=mode != "requirements")
        _check_evidence_items(check, record, path, required=False)
    elif name == "requirements_findings":
        _check_requirements_finding_fields(check, record, path)
    elif name == "unconfirmed":
        check.text_list(record, "tried", path)
        check.text(record, "notes", path, required=False)
    else:
        check.text(record, "reason", path)
        _check_evidence_items(check, record, path, key="basis", allow_empty=False)


def _check_defect_fields(check: _Checker, defect: dict, path: str) -> None:
    check.choice(defect, "severity", path, SEVERITIES)
    for key in ("description", "where", "expected", "actual"):
        check.text(defect, key, path)
    check.text_list(defect, "steps", path)
    _check_defect_evidence(check, defect, path)
    verification = check.field(defect, "verification", path, dict)
    if verification is not None:
        attempts = check.field(verification, "attempts", f"{path}.verification", int)
        if attempts is not None and attempts < 1:
            check.error(
                "FC-6",
                f"{path}.verification.attempts",
                "A confirmed defect was reproduced at least once.",
            )
        check.text(verification, "notes", f"{path}.verification", required=False)
    repro = check.field(defect, "repro", path, dict, required=False)
    for key in ("kind", "path", "run_log"):
        if repro is not None:
            check.text(repro, key, f"{path}.repro")
    has_repro, has_reason = (
        defect.get("repro") is not None,
        defect.get("repro_not_possible") is not None,
    )
    if has_repro == has_reason:
        check.error(
            "FC-6", path, "Needs either 'repro' or 'repro_not_possible', and not both."
        )
    elif has_reason:
        check.text(defect, "repro_not_possible", path)


def _check_requirements_finding_fields(
    check: _Checker, finding: dict, path: str
) -> None:
    check.choice(finding, "issue_type", path, ISSUE_TYPES)
    question = check.text(finding, "question", path, required=False)
    scenarios = check.text_list(finding, "suggested_scenarios", path, required=False)
    if not question and not scenarios:
        check.error("FC-1", path, "Needs a 'question' or 'suggested_scenarios'.")
    check.text_list(finding, "suggested_acceptance_criteria", path, required=False)
    check.text_list(finding, "r2t_refs", path, required=False)
    _check_quote_or_gap(check, finding, path)


def _session_evidence_paths(data: dict) -> list[tuple[str, str]]:
    """List each evidence path in a session file with its JSON path."""
    found = []
    findings = data.get("findings")
    for index, finding in enumerate(findings if isinstance(findings, list) else []):
        evidence = finding.get("evidence") if isinstance(finding, dict) else None
        found += _evidence_paths(evidence, f"findings[{index}].evidence")
    return found


def _evidence_paths(items: object, path: str) -> list[tuple[str, str]]:
    """List the file paths in an evidence list, with their JSON paths. Quotes have none."""
    found = []
    for index, item in enumerate(items if isinstance(items, list) else []):
        if (
            isinstance(item, dict)
            and isinstance(item.get("path"), str)
            and item["path"].strip()
        ):
            found.append((f"{path}[{index}].path", item["path"]))
    return found


def _check_record_paths(
    check: _Checker, records: dict[str, list[tuple[str, dict]]], run_dir: Path
) -> None:
    """Check that the files a triaged record points to exist in the folder they belong in."""
    for name, items in records.items():
        for path, record in items:
            key = "basis" if name == "rejected" else "evidence"
            for where, value in _evidence_paths(record.get(key), f"{path}.{key}"):
                _check_path(check, run_dir, value, where, "evidence/test-lead")
            repro = record.get("repro") if name == "defects" else None
            for key in ("path", "run_log") if isinstance(repro, dict) else ():
                if isinstance(repro.get(key), str) and repro[key].strip():
                    _check_path(
                        check, run_dir, repro[key], f"{path}.repro.{key}", "repro"
                    )


def _check_path(
    check: _Checker, run_dir: Path, value: str, where: str, folder: str
) -> None:
    """Report a path that doesn't name an existing file inside `folder` of the run directory.

    The path is resolved first, following symlinks and `..`, so neither can lead out of the folder.
    """
    root = run_dir.resolve()
    try:
        resolved = (root / value).resolve()
        is_file = resolved.is_file()
    except (
        OSError,
        RuntimeError,
        ValueError,
    ):  # Symlink loops, NUL bytes, names too long for the OS
        check.error("FC-5", where, "Cannot resolve this path.")
        return
    if not resolved.is_relative_to(root):
        check.error("FC-5", where, f"{value} is outside the run directory.")
    elif not resolved.is_relative_to(root / folder):
        check.error("FC-5", where, f"{value} must be inside {folder}/.")
    elif not is_file:
        check.error("FC-5", where, f"File not found: {value}.")


def _check_requirements_mode(
    check: _Checker, block: dict, findings: list[tuple[str, dict]], run_dir: Path
) -> None:
    """Check requirements findings against the requirements-to-tests outputs they rest on (FC-7)."""
    inputs = block.get("inputs") if isinstance(block.get("inputs"), dict) else {}
    source = _read_input(check, inputs, "requirement_source", run_dir)
    analysis = _read_input(check, inputs, "requirements_analysis", run_dir)
    if source is not None:
        lines = source.splitlines()
        for path, finding in findings:
            if finding.get("gap") is not True:
                _check_quote(check, finding, path, lines)
    if analysis is None:
        return
    try:
        data = _load_json(analysis)
    except json.JSONDecodeError as error:
        check.error(
            "FC-0",
            "run.inputs.requirements_analysis",
            f"Not valid JSON: {error.msg} at line {error.lineno}.",
        )
        return
    except (
        ValueError,
        RecursionError,
    ):  # A number too long to read, or nesting too deep
        check.error(
            "FC-0",
            "run.inputs.requirements_analysis",
            "Not usable JSON: too deeply nested, or a number too long.",
        )
        return
    known = _analysis_ids(data)
    for path, finding in findings:
        refs = finding.get("r2t_refs")
        for index, ref in enumerate(refs if isinstance(refs, list) else []):
            if isinstance(ref, str) and ref not in known:
                check.error(
                    "FC-7",
                    f"{path}.r2t_refs[{index}]",
                    f"'{ref}' is not a requirement, question or scenario id in the analysis.",
                )


def _read_input(check: _Checker, inputs: dict, key: str, run_dir: Path) -> str | None:
    """Read one file named in run.inputs. Returns None, having reported why, if it can't be used."""
    name = inputs.get(key)
    if not isinstance(name, str) or not name.strip():
        check.error("FC-7", f"run.inputs.{key}", "Required in requirements mode.")
        return None
    if not _is_file(run_dir / name):
        return None  # Already reported as FC-0 by _check_inputs.
    try:
        return (run_dir / name).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        check.error("FC-0", f"run.inputs.{key}", f"Cannot read {name} as UTF-8 text.")
        return None


def _check_quote(check: _Checker, finding: dict, path: str, lines: list[str]) -> None:
    """A quote must appear, ignoring whitespace, within one source line that carries its locator."""
    quote, locator = finding.get("quote"), finding.get("locator")
    if not isinstance(quote, str) or not isinstance(locator, str):
        return  # Missing or mistyped fields are reported by FC-0 and FC-1.
    prefix = f"[{locator}] "
    candidates = [line[len(prefix) :] for line in lines if line.startswith(prefix)]
    if not candidates:
        check.error(
            "FC-7",
            f"{path}.locator",
            f"No line in the requirement source has the locator '{locator}'.",
        )
    elif not any(_squash(quote) in _squash(text) for text in candidates):
        check.error(
            "FC-7",
            f"{path}.quote",
            f"Not found in the requirement source at '{locator}'.",
        )


def _squash(text: str) -> str:
    return " ".join(text.split())


def _analysis_ids(analysis: object) -> set[str]:
    """The requirement, question and scenario ids in a requirements-to-tests analysis."""
    ids = set()
    for key in ("requirements", "questions", "scenarios"):
        items = analysis.get(key) if isinstance(analysis, dict) else None
        for item in items if isinstance(items, list) else []:
            if isinstance(item, dict) and isinstance(item.get("id"), str):
                ids.add(item["id"])
    return ids


def _check_mode_matches_records(
    check: _Checker, mode: str | None, records: dict[str, list]
) -> None:
    if mode == "requirements" and records["defects"]:
        check.error(
            "FC-8",
            "defects",
            "Defects belong to exploratory runs, not requirements runs.",
        )
    if mode == "exploratory" and records["requirements_findings"]:
        check.error(
            "FC-8",
            "requirements_findings",
            "Requirements findings belong to requirements runs.",
        )


def _check_accounting(
    check: _Checker, sessions: dict[str, dict], records: dict[str, list]
) -> None:
    """Check that every raw finding reaches a record, and every record cites real raw findings."""
    raw = _raw_finding_paths(sessions)
    cited_by: dict[str, list[tuple[str, dict]]] = {}
    for name, items in records.items():
        for path, record in items:
            found_by = record.get("found_by")
            for index, ref in enumerate(found_by if isinstance(found_by, list) else []):
                where = f"{path}.found_by[{index}]"
                if not isinstance(ref, str):
                    continue  # Reported as FC-0 by text_list.
                if ref == "test-lead":
                    if name not in ("defects", "observations"):
                        check.error(
                            "FC-4",
                            where,
                            "Only a defect or an observation can be found by the test lead.",
                        )
                elif ref not in raw:
                    check.error(
                        "FC-4",
                        where,
                        f"'{ref}' is not a raw finding from a completed session in this run.",
                    )
                elif (path, record) not in cited_by.setdefault(ref, []):
                    cited_by[ref].append((path, record))
    for finding_id, where in raw.items():
        if finding_id not in cited_by:
            check.error(
                "FC-4",
                where,
                f"Raw finding '{finding_id}' is not accounted for in any record.",
            )
    for finding_id, citing in cited_by.items():
        if len(citing) > 1:
            _check_parts_differ(check, finding_id, citing)


def _raw_finding_paths(sessions: dict[str, dict]) -> dict[str, str]:
    """Map each raw finding id to where it is, such as 'sessions/buyer-1.json:findings[0]'."""
    paths = {}
    for session_id, data in sessions.items():
        findings = data.get("findings")
        for index, finding in enumerate(findings if isinstance(findings, list) else []):
            if isinstance(finding, dict) and isinstance(finding.get("id"), str):
                paths[finding["id"]] = f"sessions/{session_id}.json:findings[{index}]"
    return paths


def _check_parts_differ(
    check: _Checker, finding_id: str, citing: list[tuple[str, dict]]
) -> None:
    """A raw finding split across records needs each record to say which claim it covers."""
    seen: set[str] = set()
    for path, record in citing:
        part = record.get("part")
        if not isinstance(part, str) or not part.strip():
            check.error(
                "FC-4",
                f"{path}.part",
                f"Required, because '{finding_id}' is split across several records.",
            )
        elif part in seen:
            check.error(
                "FC-4",
                f"{path}.part",
                f"Must differ from the other records that cite '{finding_id}'.",
            )
        else:
            seen.add(part)


def _check_warnings(
    check: _Checker,
    block: dict | None,
    sessions: dict[str, dict],
    records: dict[str, list],
    run_dir: Path,
) -> None:
    """Flag what is allowed but worth a reader's attention (FC-9). Warnings never block the build."""
    for path, defect in records["defects"]:
        if defect.get("repro_not_possible") is not None:
            check.warning(
                f"{path}.repro_not_possible", "Confirmed manually, with no repro."
            )
        verification = defect.get("verification")
        if (
            isinstance(verification, dict)
            and verification.get("attempts") == 1
            and not verification.get("notes")
        ):
            check.warning(
                f"{path}.verification",
                "Reproduced on the first attempt, with no notes on how it was checked.",
            )
    kinds = _raw_finding_kinds(sessions)
    for path, observation in records["observations"]:
        found_by = observation.get("found_by")
        for index, ref in enumerate(found_by if isinstance(found_by, list) else []):
            if isinstance(ref, str) and kinds.get(ref) == "defect":
                check.warning(
                    f"{path}.found_by[{index}]",
                    f"'{ref}' was reported as a defect but recorded as an observation.",
                )
    entries = block.get("sessions") if isinstance(block, dict) else None
    for index, entry in enumerate(entries if isinstance(entries, list) else []):
        if not isinstance(entry, dict):
            continue
        if entry.get("status") == "failed":
            check.warning(
                f"run.sessions[{index}]",
                "This session failed, so part of the plan wasn't covered.",
            )
        if entry.get("persona_validated") is False:
            check.warning(
                f"run.sessions[{index}].persona_validated",
                "Run by a persona with no valid evals.",
            )
    for session_id, data in sessions.items():
        session = data.get("session")
        if (
            data.get("findings") == []
            and isinstance(session, dict)
            and session.get("stopped_because") == "blocked"
        ):
            check.warning(
                f"sessions/{session_id}.json:session.stopped_because",
                "Blocked, and found nothing.",
            )
    if not (run_dir / ".gitignore").is_file():
        check.warning(
            ".gitignore",
            "The run directory has no .gitignore, so its evidence could be committed.",
        )


def _raw_finding_kinds(sessions: dict[str, dict]) -> dict[str, str]:
    kinds = {}
    for data in sessions.values():
        findings = data.get("findings")
        for finding in findings if isinstance(findings, list) else []:
            if isinstance(finding, dict) and isinstance(finding.get("id"), str):
                kinds[finding["id"]] = finding.get("kind")
    return kinds


def render_report(
    run: dict, sessions: dict[str, dict], warnings: list[Issue] = ()
) -> str:
    """Render report.md from a valid run file and its session files, keyed by session id.

    warnings are the build's FC-9 issues, listed at the end of the report. Every value that came
    from a session or the target passes through _text, _code or _code_block, so it renders as
    text and never as a link, image, HTML or heading (PE-5).
    """
    block = run["run"]
    lines = [f"# Test report: {_code(block['target']['ref'])}", ""]
    if not block["isolated"]:
        lines += [
            "> **Sessions were not isolated.** They could not run in separate contexts, so personas may have"
            " influenced each other and verification was not independent.",
            "",
        ]
    lines += _summary_section(run)
    personas = {
        entry["id"]: entry.get("persona") or "baseline" for entry in block["sessions"]
    }
    if block["mode"] == "exploratory":
        lines += _defects_section(run.get("defects") or [], personas)
    else:
        lines += _requirements_section(run.get("requirements_findings") or [], personas)
    lines += _observations_section(run.get("observations") or [], personas)
    lines += _unconfirmed_section(run.get("unconfirmed") or [], personas)
    lines += _rejected_section(run.get("rejected") or [], personas)
    lines += _sessions_section(block, sessions)
    if warnings:
        lines += ["## Build warnings", ""]
        lines += [
            f"- {issue.rule} {_code(issue.path)}: {_text(issue.message)}"
            for issue in warnings
        ] + [""]
    return "\n".join(lines).rstrip() + "\n"


def _summary_section(run: dict) -> list[str]:
    block = run["run"]
    statuses = [entry["status"] for entry in block["sessions"]]
    lines = [
        "## Summary",
        "",
        f"- Target: {_code(block['target']['ref'])} ({block['target']['type']})",
        f"- Mode: {block['mode']}",
        f"- Date: {block['date']}",
        f"- Sessions: {statuses.count('completed')} run, {statuses.count('failed')} failed",
    ]
    for name, label in RECORD_LABELS.items():
        line = f"- {label}: {len(run.get(name) or [])}"
        manual = (
            sum(
                1
                for defect in run.get("defects") or []
                if defect.get("repro_not_possible") is not None
            )
            if name == "defects"
            else 0
        )
        lines.append(f"{line} ({manual} confirmed manually)" if manual else line)
    return lines + [""]


SEVERITY_ORDER = ["high", "medium", "low"]


def _defects_section(defects: list[dict], personas: dict[str, str]) -> list[str]:
    lines = ["## Confirmed defects", ""]
    if not defects:
        return lines + ["None.", ""]
    # sorted() is stable, so defects of the same severity keep the test lead's order.
    for defect in sorted(defects, key=lambda d: SEVERITY_ORDER.index(d["severity"])):
        lines += [f"### {defect['id']}: {_text(defect['title'])}", ""]
        lines.append(f"- Severity: {defect['severity']}")
        lines.append(f"- Found by: {_finders(defect['found_by'], personas)}")
        lines.append(f"- Where: {_code(defect['where'])}")
        lines += ["", _text(defect["description"]), "", "Steps:", ""]
        lines += [
            f"{number}. {_text(step)}"
            for number, step in enumerate(defect["steps"], start=1)
        ]
        lines += (
            ["", f"- Expected: {_text(defect['expected'])}", "- Actual:", ""]
            + _code_block(defect["actual"])
            + [""]
        )
        lines += _evidence_lines(defect["evidence"], "Evidence")
        verification = defect["verification"]
        notes = f" {_text(verification['notes'])}" if verification.get("notes") else ""
        attempts = verification["attempts"]
        lines.append(
            f"- Verification: {attempts} attempt{'' if attempts == 1 else 's'}.{notes}"
        )
        if defect.get("repro"):
            repro = defect["repro"]
            lines.append(
                f"- Repro ({_text(repro['kind'])}): {_link(repro['path'])}, run log {_link(repro['run_log'])}"
            )
        else:
            lines.append(
                f"- Confirmed manually, with no repro: {_text(defect['repro_not_possible'])}"
            )
        lines.append("")
    return lines


def _requirements_section(findings: list[dict], personas: dict[str, str]) -> list[str]:
    """Questions to take back to the team first, then what to add to the requirement, then the detail."""
    lines = ["## Requirements findings", ""]
    if not findings:
        return lines + ["None.", ""]
    lines += ["### Questions for the team", ""]
    questions = [
        f"- {f['id']}: {_text(f['question'])}" for f in findings if f.get("question")
    ]
    lines += (questions or ["None."]) + [""]
    lines += ["### Suggested scenarios and acceptance criteria", ""]
    suggestions = []
    for finding in findings:
        for scenario in finding.get("suggested_scenarios") or []:
            suggestions.append(f"- {finding['id']}, scenario: {_text(scenario)}")
        for criterion in finding.get("suggested_acceptance_criteria") or []:
            suggestions.append(
                f"- {finding['id']}, acceptance criterion: {_text(criterion)}"
            )
    lines += (suggestions or ["None."]) + [""]
    lines += ["### Findings", ""]
    for finding in findings:
        lines += [f"#### {finding['id']}: {_text(finding['title'])}", ""]
        lines.append(f"- Issue type: {finding['issue_type']}")
        lines.append(f"- Found by: {_finders(finding['found_by'], personas)}")
        if finding.get("r2t_refs"):
            lines.append(
                f"- Requirements-to-tests ids: {', '.join(_text(ref) for ref in finding['r2t_refs'])}"
            )
        if finding.get("gap") is True:
            lines += [
                f"- Missing from the requirement: {_text(finding['missing'])}",
                "",
            ]
        else:
            lines += (
                [f"- Quote, at {_code(finding['locator'])}:", ""]
                + _code_block(finding["quote"])
                + [""]
            )
    return lines


def _observations_section(
    observations: list[dict], personas: dict[str, str]
) -> list[str]:
    """Group observations by persona. One that several personas reported is listed under each."""
    lines = ["## Observations", ""]
    if not observations:
        return lines + ["None.", ""]
    # Run order, without repeats, then what the test lead saw while checking something else.
    for persona in [*dict.fromkeys(personas.values()), "test-lead"]:
        mine = [
            o for o in observations if persona in _personas_of(o["found_by"], personas)
        ]
        if not mine:
            continue
        lines += [f"### {_text(persona)}", ""]
        for observation in mine:
            lines += [f"#### {observation['id']}: {_text(observation['title'])}", ""]
            lines.append(f"- Found by: {_finders(observation['found_by'], personas)}")
            if observation.get("where"):
                lines.append(f"- Where: {_code(observation['where'])}")
            lines.append(f"- Experienced: {_text(observation['experienced'])}")
            lines.append(f"- Why it matters: {_text(observation['why_it_matters'])}")
            lines += _evidence_lines(observation.get("evidence") or [], "Evidence") + [
                ""
            ]
    return lines


def _unconfirmed_section(records: list[dict], personas: dict[str, str]) -> list[str]:
    lines = ["## Unconfirmed findings", ""]
    if not records:
        return lines + ["None.", ""]
    for record in records:
        lines += [f"### {record['id']}: {_text(record['title'])}", ""]
        lines.append(f"- Found by: {_finders(record['found_by'], personas)}")
        lines += ["- Tried:"] + [f"  - {_text(attempt)}" for attempt in record["tried"]]
        if record.get("notes"):
            lines.append(f"- Notes: {_text(record['notes'])}")
        lines.append("")
    return lines


def _rejected_section(records: list[dict], personas: dict[str, str]) -> list[str]:
    lines = ["## Rejected findings", ""]
    if not records:
        return lines + ["None.", ""]
    for record in records:
        lines += [f"### {record['id']}: {_text(record['title'])}", ""]
        lines.append(f"- Found by: {_finders(record['found_by'], personas)}")
        lines.append(f"- Reason: {_text(record['reason'])}")
        lines += _evidence_lines(record["basis"], "Basis") + [""]
    return lines


def _evidence_lines(items: list[dict], label: str) -> list[str]:
    """Link evidence files, and show quotes as code blocks with their source."""
    if not items:
        return []
    links = [_link(item["path"]) for item in items if isinstance(item.get("path"), str)]
    lines = [f"- {label}: {', '.join(links)}"] if links else [f"- {label}:"]
    for item in items:
        if item.get("type") == "quote":
            lines += ["", f"Quote from {_code(item['source'])}:", ""] + _code_block(
                item["text"]
            )
    return lines


def _personas_of(found_by: list[str], personas: dict[str, str]) -> list[str]:
    return [
        "test-lead"
        if ref == "test-lead"
        else personas.get(re.sub(r"-F[0-9]+$", "", ref), "unknown")
        for ref in found_by
    ]


def _finders(found_by: list[str], personas: dict[str, str]) -> str:
    """Show each raw finding id with the persona whose session reported it."""
    shown = []
    for ref in found_by:
        if ref == "test-lead":
            shown.append("`test-lead` (test lead)")
        else:
            session_id = re.sub(r"-F[0-9]+$", "", ref)
            shown.append(f"{_code(ref)} ({_text(personas.get(session_id, 'unknown'))})")
    return ", ".join(shown)


def _sessions_section(block: dict, sessions: dict[str, dict]) -> list[str]:
    lines = ["## Sessions", ""]
    for entry in block["sessions"]:
        data = sessions.get(entry["id"], {})
        lines += [f"### {entry['id']}", ""]
        unvalidated = (
            " (unvalidated: no valid evals)"
            if entry.get("persona_validated") is False
            else ""
        )
        persona = _text(entry["persona"]) if entry.get("persona") else "none (baseline)"
        lines.append(f"- Persona: {persona}{unvalidated}")
        lines.append(f"- Charter: {_text(entry['charter'])}")
        if entry.get("time_box_minutes") is not None:
            lines.append(f"- Time box: {entry['time_box_minutes']} minutes")
        if entry.get("request_limit") is not None:
            lines.append(f"- Request limit: {entry['request_limit']}")
        lines.append(f"- Model: {_text(entry['model'])}")
        if entry["status"] == "failed":
            lines.append(f"- Status: failed. {_text(entry['failure'])}")
        else:
            stopped = data.get("session", {}).get("stopped_because", "unknown")
            lines.append(f"- Status: completed, stopped because: {_text(stopped)}")
        if entry.get("total_tokens") is not None:
            lines.append(f"- Tokens: {entry['total_tokens']:,}")
        if entry.get("duration_ms") is not None:
            lines.append(f"- Duration: {_duration(entry['duration_ms'])}")
        if data.get("coverage"):
            lines.append(
                f"- Covered: {'; '.join(_text(area) for area in data['coverage'])}"
            )
        if data.get("notes"):
            lines.append(f"- Notes: {_text(data['notes'])}")
        lines.append("")
    return lines


def _duration(milliseconds: int) -> str:
    minutes, seconds = divmod(
        (milliseconds + 500) // 1000, 60
    )  # Integer maths: a float would overflow.
    return f"{minutes} min {seconds} s" if minutes else f"{seconds} s"


# Characters that start links, images, HTML, code or table cells. Others, such as * and _, can
# only change emphasis, so they are left alone to keep the raw report readable.
_MARKUP_CHARACTERS = re.compile(r"([\\`\[\]<>|])")
# What turns the start of a line into a heading, quote, list item or setext underline.
_BLOCK_START = re.compile(r"^(?:([#>+=*-])|(\d+)([.)]))")


def _text(value: str) -> str:
    """Show untrusted text as plain text on one line: escape markup and put link-like tokens in code."""
    tokens = [
        _code(token) if _is_link_like(token) else _MARKUP_CHARACTERS.sub(r"\\\1", token)
        for token in value.split()
    ]
    # The text may land at the start of a line, as a description or a list item's content does.
    return _BLOCK_START.sub(
        lambda m: f"\\{m[1]}" if m[1] else f"{m[2]}\\{m[3]}", " ".join(tokens)
    )


def _is_link_like(token: str) -> bool:
    """True for a token a renderer could turn into a link on its own: a URL, www. or an email."""
    return "://" in token or "www." in token.lower() or "@" in token


def _code(value: str) -> str:
    """Show untrusted text as inline code, delimited by more backticks than any run inside it."""
    value = " ".join(value.split())
    longest = max((len(run) for run in re.findall(r"`+", value)), default=0)
    ticks = "`" * (longest + 1)
    pad = (
        " " if value.startswith("`") or value.endswith("`") else ""
    )  # A renderer strips one space each side.
    return f"{ticks}{pad}{value}{pad}{ticks}"


def _code_block(text: str) -> list[str]:
    """Fence text so nothing in it renders: the fence is longer than any run of backticks inside."""
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return [fence, text, fence]


def _link(path: str) -> str:
    """Link to a file in the run directory (FC-5 has checked it is inside), percent-encoding the target."""
    return f"[{_text(path)}]({urllib.parse.quote(path)})"


def build(run_dir: Path) -> list[Issue]:
    """Validate a run directory and write its report.md.

    Returns every issue found. If any is an error, no report is written and an earlier
    report.md is removed, so a report can never disagree with the findings beside it.
    """
    if not run_dir.is_dir():
        return [Issue("FC-0", "(run directory)", f"Not a folder: {run_dir}.")]
    report = run_dir / "report.md"
    findings = run_dir / "findings.json"
    if (findings.exists() or findings.is_symlink()) and not _is_file_inside(
        run_dir, "findings.json", ""
    ):
        return [
            Issue(
                "FC-0",
                "findings.json",
                "Must be a regular file inside the run directory.",
            )
        ]
    run, issues = _read_json(findings)
    sessions: dict[str, dict] = {}
    if not issues:
        issues, sessions = _validate(run, run_dir)
    try:
        if report.exists() and not (report.is_file() or report.is_symlink()):
            return issues + [
                Issue(
                    "FC-0",
                    "report.md",
                    "Is not a file, so it can't be removed or replaced.",
                )
            ]
        if any(issue.level == "error" for issue in issues):
            report.unlink(missing_ok=True)
            return issues
        text = render_report(
            run, sessions, [issue for issue in issues if issue.level == "warning"]
        )
        # mkstemp makes a new file and never follows an existing name, so a link planted in the
        # run directory can't redirect the write. Renaming it into place means a crash can't
        # leave half a report behind.
        handle, temporary = tempfile.mkstemp(
            dir=run_dir, prefix=".report.", suffix=".tmp"
        )
        try:
            os.chmod(
                temporary, 0o666 & ~_umask()
            )  # mkstemp makes the file private (0600).
            with os.fdopen(handle, "w", encoding="utf-8") as file:
                file.write(text)
            os.replace(temporary, report)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise
    except OSError as error:
        issues.append(
            Issue(
                "FC-0",
                "report.md",
                f"Cannot write the report: {error.strerror or error}.",
            )
        )
    return issues


# Python 3.11+ refuses longer integers by default; 3.10 would parse them, slowly. Enforcing the
# same limit here keeps the result the same on every version.
MAX_INTEGER_DIGITS = 4300


def _parse_int(text: str) -> int:
    if len(text.lstrip("-")) > MAX_INTEGER_DIGITS:
        raise ValueError("integer too long")
    return int(text)


def _load_json(text: str) -> object:
    return json.loads(text, parse_int=_parse_int)


def _umask() -> int:
    """The process's file mode mask. It can only be read by setting it, so it is set back at once."""
    mask = os.umask(0)
    os.umask(mask)
    return mask


def _read_json(path: Path) -> tuple[object, list[Issue]]:
    """Read and parse a JSON file. Any failure is returned as an FC-0 issue, never raised.

    Only a regular file is read: opening a named pipe would wait for a writer forever.
    """
    try:
        if path.exists() and not path.is_file():
            return None, [Issue("FC-0", "(file)", f"{path} is not a regular file.")]
        return _load_json(path.read_text(encoding="utf-8")), []
    except OSError as error:
        return None, [
            Issue("FC-0", "(file)", f"Cannot read {path}: {error.strerror or error}.")
        ]
    except UnicodeDecodeError:
        return None, [Issue("FC-0", "(file)", f"{path} is not UTF-8 text.")]
    except json.JSONDecodeError as error:
        return None, [
            Issue(
                "FC-0",
                "(file)",
                f"{path} is not valid JSON: {error.msg} at line {error.lineno}.",
            )
        ]
    except (
        ValueError,
        RecursionError,
    ):  # A number too long to read, or nesting too deep
        return None, [
            Issue(
                "FC-0",
                "(file)",
                f"{path} is not usable JSON: too deeply nested, or a number too long.",
            )
        ]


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
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check-session", help="check one session findings file")
    check.add_argument("file", type=Path)
    build_command = commands.add_parser(
        "build", help="validate a run directory and write report.md"
    )
    build_command.add_argument("run_dir", type=Path)
    args = parser.parse_args(argv)
    if args.command == "check-session":
        return _report(check_session_file(args.file))
    exit_code = _report(build(args.run_dir))
    if exit_code == 0:
        print(f"Wrote {args.run_dir / 'report.md'}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
