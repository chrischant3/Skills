"""Behaviour tests for scripts/findings.py (the findings contract)."""

import json

import pytest

import findings as fc
from conftest import SESSION_ID


def _found(issues, rule, path=None):
    """True if an issue with this rule (and JSON path, when given) was reported."""
    return any(i.rule == rule and (path is None or i.path == path) for i in issues)


# --- Session findings: a valid file ---------------------------------------


def test_valid_session_has_no_issues(session):
    assert fc.validate_session(session, SESSION_ID) == []


def test_session_with_no_findings_is_valid(session):
    session["findings"] = []
    assert fc.validate_session(session, SESSION_ID) == []


def test_unknown_fields_are_ignored_so_fields_can_be_added_later(session):
    session["future_field"] = {"anything": 1}
    session["findings"][0]["future_field"] = "x"
    assert fc.validate_session(session, SESSION_ID) == []


def test_requirement_issue_can_describe_a_gap_instead_of_a_quote(session):
    issue = session["findings"][2]
    del issue["quote"], issue["locator"]
    issue.update({"gap": True, "missing": "What happens at the address limit"})
    assert fc.validate_session(session, SESSION_ID) == []


# --- Session findings: required fields (FC-1) -----------------------------


@pytest.mark.parametrize("field", ["session", "findings"])
def test_missing_top_level_field_is_reported(session, field):
    del session[field]
    assert _found(fc.validate_session(session, SESSION_ID), "FC-1", field)


@pytest.mark.parametrize("field", ["id", "stopped_because"])
def test_missing_session_field_is_reported(session, field):
    del session["session"][field]
    assert _found(fc.validate_session(session, SESSION_ID), "FC-1", f"session.{field}")


@pytest.mark.parametrize(
    "index, field",
    [(0, f) for f in ["id", "kind", "title", "where", "steps", "expected", "actual", "evidence"]]
    + [(1, f) for f in ["id", "kind", "title", "experienced", "persona_impact"]]
    + [(2, f) for f in ["id", "kind", "title", "issue_type"]],
)
def test_missing_finding_field_is_reported(session, index, field):
    del session["findings"][index][field]
    assert _found(fc.validate_session(session, SESSION_ID), "FC-1", f"findings[{index}].{field}")


def test_blank_required_text_counts_as_missing(session):
    session["findings"][0]["title"] = "   "
    assert _found(fc.validate_session(session, SESSION_ID), "FC-1", "findings[0].title")


def test_requirement_issue_with_quote_needs_a_locator(session):
    del session["findings"][2]["locator"]
    assert _found(fc.validate_session(session, SESSION_ID), "FC-1", "findings[2].locator")


def test_requirement_issue_needs_a_quote_or_a_gap(session):
    del session["findings"][2]["quote"], session["findings"][2]["locator"]
    assert _found(fc.validate_session(session, SESSION_ID), "FC-1", "findings[2]")


def test_gap_needs_a_description_of_what_is_missing(session):
    issue = session["findings"][2]
    del issue["quote"], issue["locator"]
    issue["gap"] = True
    assert _found(fc.validate_session(session, SESSION_ID), "FC-1", "findings[2].missing")


# --- Session findings: allowed values (FC-1) ------------------------------


@pytest.mark.parametrize(
    "path, mutate",
    [
        ("session.stopped_because", lambda s: s["session"].update(stopped_because="bored")),
        ("findings[0].kind", lambda s: s["findings"][0].update(kind="bug")),
        ("findings[2].issue_type", lambda s: s["findings"][2].update(issue_type="typo")),
        ("findings[0].evidence[0].type", lambda s: s["findings"][0]["evidence"][0].update(type="video")),
    ],
)
def test_value_outside_the_allowed_list_is_reported(session, path, mutate):
    mutate(session)
    assert _found(fc.validate_session(session, SESSION_ID), "FC-1", path)


# --- Session findings: types (FC-0) ---------------------------------------


@pytest.mark.parametrize("data", [[], "text", None, 3])
def test_session_file_that_is_not_an_object_is_reported(data):
    assert _found(fc.validate_session(data, SESSION_ID), "FC-0")


@pytest.mark.parametrize(
    "path, mutate",
    [
        ("findings", lambda s: s.update(findings={"a": 1})),
        ("session", lambda s: s.update(session="buyer")),
        ("findings[1]", lambda s: s["findings"].__setitem__(1, "a finding")),
        ("findings[0].steps", lambda s: s["findings"][0].update(steps="Open checkout")),
        ("findings[0].steps[1]", lambda s: s["findings"][0]["steps"].__setitem__(1, 7)),
        ("findings[0].title", lambda s: s["findings"][0].update(title=42)),
        ("findings[0].evidence", lambda s: s["findings"][0].update(evidence="F1.png")),
        ("coverage", lambda s: s.update(coverage="checkout")),
        ("notes", lambda s: s.update(notes=["a"])),
    ],
)
def test_wrong_type_is_reported_not_raised(session, path, mutate):
    mutate(session)
    assert _found(fc.validate_session(session, SESSION_ID), "FC-0", path)


# --- Session findings: evidence -------------------------------------------


@pytest.mark.parametrize("kind", ["screenshot", "response", "log"])
def test_file_evidence_needs_a_path(session, kind):
    session["findings"][0]["evidence"] = [{"type": kind}]
    assert _found(fc.validate_session(session, SESSION_ID), "FC-1", "findings[0].evidence[0].path")


@pytest.mark.parametrize("field", ["text", "source"])
def test_quote_evidence_needs_its_text_and_where_it_came_from(session, field):
    quote = {"type": "quote", "text": "Out of stock", "source": "/basket"}
    del quote[field]
    session["findings"][0]["evidence"].append(quote)
    assert _found(fc.validate_session(session, SESSION_ID), "FC-1", f"findings[0].evidence[1].{field}")


def test_defect_backed_only_by_a_quote_is_reported(session):
    session["findings"][0]["evidence"] = [{"type": "quote", "text": "It broke", "source": "/checkout"}]
    assert _found(fc.validate_session(session, SESSION_ID), "FC-6", "findings[0].evidence")


def test_defect_with_empty_evidence_is_reported(session):
    session["findings"][0]["evidence"] = []
    assert _found(fc.validate_session(session, SESSION_ID), "FC-6", "findings[0].evidence")


def test_observation_may_be_backed_by_a_quote_alone(session):
    session["findings"][1]["evidence"] = [{"type": "quote", "text": "Thanks!", "source": "/done"}]
    assert fc.validate_session(session, SESSION_ID) == []


# --- Session findings: ids (FC-2, FC-3) -----------------------------------


def test_session_id_must_match_the_expected_id(session):
    issues = fc.validate_session(session, "technical-tester-1")
    assert _found(issues, "FC-3", "session.id")


@pytest.mark.parametrize("bad_id", ["Buyer-1", "buyer_1", "buyer", "buyer-", "buyer-1-"])
def test_session_id_must_follow_the_id_format(session, bad_id):
    session["session"]["id"] = bad_id
    assert _found(fc.validate_session(session, bad_id), "FC-2", "session.id")


@pytest.mark.parametrize(
    "finding_id",
    ["technical-tester-1-F1", "impatient-repeat-buyer-10-F1", f"{SESSION_ID}-1", f"{SESSION_ID}-Fx", f"{SESSION_ID}-F"],
)
def test_finding_id_must_be_its_session_id_then_f_and_a_number(session, finding_id):
    session["findings"][0]["id"] = finding_id
    assert _found(fc.validate_session(session, SESSION_ID), "FC-3", "findings[0].id")


def test_duplicate_finding_ids_are_reported(session):
    session["findings"][1]["id"] = session["findings"][0]["id"]
    assert _found(fc.validate_session(session, SESSION_ID), "FC-2", "findings[1].id")


def test_every_fault_is_reported_in_one_pass(session):
    del session["findings"][0]["title"]
    session["findings"][1]["kind"] = "bug"
    session["session"]["stopped_because"] = "bored"
    issues = fc.validate_session(session, SESSION_ID)
    assert {i.path for i in issues} >= {"findings[0].title", "findings[1].kind", "session.stopped_because"}


# --- check-session command -------------------------------------------------


def _write_session(tmp_path, data, name=SESSION_ID):
    path = tmp_path / "sessions" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return path


def test_check_session_exits_zero_for_a_valid_file(tmp_path, session, capsys):
    path = _write_session(tmp_path, session)
    assert fc.main(["check-session", str(path)]) == 0
    assert "FC-" not in capsys.readouterr().out


def test_check_session_lists_every_fault_and_exits_non_zero(tmp_path, session, capsys):
    del session["findings"][0]["title"]
    session["findings"][1]["kind"] = "bug"
    path = _write_session(tmp_path, session)

    assert fc.main(["check-session", str(path)]) == 1

    out = capsys.readouterr().out
    assert "error FC-1 findings[0].title:" in out
    assert "error FC-1 findings[1].kind:" in out


def test_check_session_uses_the_file_name_as_the_expected_session_id(tmp_path, session, capsys):
    path = _write_session(tmp_path, session, name="technical-tester-1")
    assert fc.main(["check-session", str(path)]) == 1
    assert "FC-3 session.id" in capsys.readouterr().out


def test_check_session_reports_a_file_that_is_not_json(tmp_path, capsys):
    path = _write_session(tmp_path, '{"session": ')
    assert fc.main(["check-session", str(path)]) == 1
    assert "error FC-0" in capsys.readouterr().out


def test_check_session_reports_a_file_that_does_not_exist(tmp_path, capsys):
    assert fc.main(["check-session", str(tmp_path / "sessions" / "nobody-1.json")]) == 1
    assert "error FC-0" in capsys.readouterr().out


def test_check_session_reports_a_file_that_is_not_utf8(tmp_path, capsys):
    path = tmp_path / f"{SESSION_ID}.json"
    path.write_bytes(b"\xff\xfe\x00{")
    assert fc.main(["check-session", str(path)]) == 1
    assert "error FC-0" in capsys.readouterr().out
