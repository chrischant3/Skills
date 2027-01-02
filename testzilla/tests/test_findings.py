"""Behaviour tests for scripts/findings.py (the findings contract)."""

import json
from pathlib import Path

import pytest

import findings as fc
from .conftest import BUYER, SESSION_ID, TESTER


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
    [
        (0, f)
        for f in [
            "id",
            "kind",
            "title",
            "where",
            "steps",
            "expected",
            "actual",
            "evidence",
        ]
    ]
    + [(1, f) for f in ["id", "kind", "title", "experienced", "persona_impact"]]
    + [(2, f) for f in ["id", "kind", "title", "issue_type"]],
)
def test_missing_finding_field_is_reported(session, index, field):
    del session["findings"][index][field]
    assert _found(
        fc.validate_session(session, SESSION_ID), "FC-1", f"findings[{index}].{field}"
    )


def test_blank_required_text_counts_as_missing(session):
    session["findings"][0]["title"] = "   "
    assert _found(fc.validate_session(session, SESSION_ID), "FC-1", "findings[0].title")


def test_requirement_issue_with_quote_needs_a_locator(session):
    del session["findings"][2]["locator"]
    assert _found(
        fc.validate_session(session, SESSION_ID), "FC-1", "findings[2].locator"
    )


def test_requirement_issue_needs_a_quote_or_a_gap(session):
    del session["findings"][2]["quote"], session["findings"][2]["locator"]
    assert _found(fc.validate_session(session, SESSION_ID), "FC-1", "findings[2]")


def test_gap_needs_a_description_of_what_is_missing(session):
    issue = session["findings"][2]
    del issue["quote"], issue["locator"]
    issue["gap"] = True
    assert _found(
        fc.validate_session(session, SESSION_ID), "FC-1", "findings[2].missing"
    )


# --- Session findings: allowed values (FC-1) ------------------------------


@pytest.mark.parametrize(
    "path, mutate",
    [
        (
            "session.stopped_because",
            lambda s: s["session"].update(stopped_because="bored"),
        ),
        ("findings[0].kind", lambda s: s["findings"][0].update(kind="bug")),
        (
            "findings[2].issue_type",
            lambda s: s["findings"][2].update(issue_type="typo"),
        ),
        (
            "findings[0].evidence[0].type",
            lambda s: s["findings"][0]["evidence"][0].update(type="video"),
        ),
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
    assert _found(
        fc.validate_session(session, SESSION_ID), "FC-1", "findings[0].evidence[0].path"
    )


@pytest.mark.parametrize("field", ["text", "source"])
def test_quote_evidence_needs_its_text_and_where_it_came_from(session, field):
    quote = {"type": "quote", "text": "Out of stock", "source": "/basket"}
    del quote[field]
    session["findings"][0]["evidence"].append(quote)
    assert _found(
        fc.validate_session(session, SESSION_ID),
        "FC-1",
        f"findings[0].evidence[1].{field}",
    )


def test_defect_backed_only_by_a_quote_is_reported(session):
    session["findings"][0]["evidence"] = [
        {"type": "quote", "text": "It broke", "source": "/checkout"}
    ]
    assert _found(
        fc.validate_session(session, SESSION_ID), "FC-6", "findings[0].evidence"
    )


def test_defect_with_empty_evidence_is_reported(session):
    session["findings"][0]["evidence"] = []
    assert _found(
        fc.validate_session(session, SESSION_ID), "FC-6", "findings[0].evidence"
    )


def test_observation_may_be_backed_by_a_quote_alone(session):
    session["findings"][1]["evidence"] = [
        {"type": "quote", "text": "Thanks!", "source": "/done"}
    ]
    assert fc.validate_session(session, SESSION_ID) == []


# --- Session findings: ids (FC-2, FC-3) -----------------------------------


def test_session_id_must_match_the_expected_id(session):
    issues = fc.validate_session(session, "technical-tester-1")
    assert _found(issues, "FC-3", "session.id")


@pytest.mark.parametrize(
    "bad_id", ["Buyer-1", "buyer_1", "buyer", "buyer-", "buyer-1-"]
)
def test_session_id_must_follow_the_id_format(session, bad_id):
    session["session"]["id"] = bad_id
    assert _found(fc.validate_session(session, bad_id), "FC-2", "session.id")


@pytest.mark.parametrize(
    "finding_id",
    [
        "technical-tester-1-F1",
        "impatient-repeat-buyer-10-F1",
        f"{SESSION_ID}-1",
        f"{SESSION_ID}-Fx",
        f"{SESSION_ID}-F",
    ],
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
    assert {i.path for i in issues} >= {
        "findings[0].title",
        "findings[1].kind",
        "session.stopped_because",
    }


# --- check-session command -------------------------------------------------


def _write_session(tmp_path, data, name=SESSION_ID):
    path = tmp_path / "sessions" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        data if isinstance(data, str) else json.dumps(data), encoding="utf-8"
    )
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


def test_check_session_uses_the_file_name_as_the_expected_session_id(
    tmp_path, session, capsys
):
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


# === Run file ===============================================================


def _issues(run):
    """Write the fixture to disk and validate it as `build` would."""
    run.write()
    return fc.validate_run(run.run, run.path)


def _errors(run):
    return [i for i in _issues(run) if i.level == "error"]


def test_valid_run_has_no_errors(run):
    assert _errors(run) == []


# --- Run file: required fields and allowed values (FC-1) -------------------


@pytest.mark.parametrize(
    "field",
    ["id", "date", "mode", "target", "isolated", "inputs", "test_lead", "sessions"],
)
def test_missing_run_field_is_reported(run, field):
    del run.run["run"][field]
    assert _found(_issues(run), "FC-1", f"run.{field}")


@pytest.mark.parametrize(
    "field", ["id", "charter", "time_box_minutes", "model", "status"]
)
def test_missing_session_entry_field_is_reported(run, field):
    del run.run["run"]["sessions"][0][field]
    assert _found(_issues(run), "FC-1", f"run.sessions[0].{field}")


def test_a_session_can_have_a_request_limit_instead_of_a_time_box(run):
    entry = run.run["run"]["sessions"][0]
    del entry["time_box_minutes"]
    entry["request_limit"] = 60
    run.write()
    assert fc.main(["build", str(run.path)]) == 0
    report = run.report.read_text(encoding="utf-8")
    first, second = report.split("## Sessions")[1].split(f"### {TESTER}")
    assert "- Request limit: 60\n" in first and "Time box" not in first
    assert "- Time box: 20 minutes\n" in second and "Request limit" not in second


def test_a_request_limit_that_is_not_a_number_is_reported(run):
    run.run["run"]["sessions"][0]["request_limit"] = "60"
    assert _found(_issues(run), "FC-0", "run.sessions[0].request_limit")


@pytest.mark.parametrize(
    "records, field",
    [
        ("defects", f)
        for f in [
            "id",
            "title",
            "severity",
            "description",
            "found_by",
            "where",
            "steps",
            "expected",
            "actual",
            "evidence",
            "verification",
        ]
    ]
    + [
        ("observations", f)
        for f in ["id", "title", "found_by", "experienced", "why_it_matters", "where"]
    ]
    + [("unconfirmed", f) for f in ["id", "title", "found_by", "tried"]]
    + [("rejected", f) for f in ["id", "title", "found_by", "reason", "basis"]],
)
def test_missing_record_field_is_reported(run, records, field):
    del run.run[records][0][field]
    assert _found(_issues(run), "FC-1", f"{records}[0].{field}")


def test_run_file_with_no_record_lists_is_valid(run):
    run.sessions[BUYER]["findings"] = []
    run.sessions[TESTER]["findings"] = []
    for records in [
        "defects",
        "observations",
        "requirements_findings",
        "unconfirmed",
        "rejected",
    ]:
        del run.run[records]
    assert _errors(run) == []


def test_missing_nested_field_is_reported(run):
    del run.run["defects"][0]["verification"]["attempts"]
    del run.run["defects"][0]["repro"]["run_log"]
    del run.run["run"]["target"]["ref"]
    del run.run["run"]["test_lead"]["model"]
    paths = {i.path for i in _issues(run) if i.rule == "FC-1"}
    assert paths >= {
        "defects[0].verification.attempts",
        "defects[0].repro.run_log",
        "run.target.ref",
        "run.test_lead.model",
    }


def test_failed_session_needs_a_reason(run):
    run.run["run"]["sessions"][1]["status"] = "failed"
    assert _found(_issues(run), "FC-1", "run.sessions[1].failure")


def test_baseline_session_may_have_no_persona(run):
    entry = run.run["run"]["sessions"][1]
    entry.update(id="baseline-1", persona=None)
    run.sessions["baseline-1"] = run.sessions.pop(TESTER)
    run.sessions["baseline-1"]["session"]["id"] = "baseline-1"
    for number, finding in enumerate(run.sessions["baseline-1"]["findings"], start=1):
        finding["id"] = f"baseline-1-F{number}"
    run.run["unconfirmed"][0]["found_by"] = ["baseline-1-F1"]
    run.run["rejected"][0]["found_by"] = ["baseline-1-F2"]
    assert not _found(_issues(run), "FC-1", "run.sessions[1].persona")


@pytest.mark.parametrize(
    "path, mutate",
    [
        ("run.mode", lambda r: r["run"].update(mode="smoke")),
        ("run.target.type", lambda r: r["run"]["target"].update(type="cli")),
        (
            "run.sessions[0].status",
            lambda r: r["run"]["sessions"][0].update(status="done"),
        ),
        ("defects[0].severity", lambda r: r["defects"][0].update(severity="critical")),
        (
            "rejected[0].basis[0].type",
            lambda r: r["rejected"][0]["basis"][0].update(type="hunch"),
        ),
    ],
)
def test_run_value_outside_the_allowed_list_is_reported(run, path, mutate):
    mutate(run.run)
    assert _found(_issues(run), "FC-1", path)


# --- Run file: unreadable input and wrong types (FC-0) ----------------------


@pytest.mark.parametrize(
    "path, mutate",
    [
        ("run", lambda r: r.update(run=[])),
        ("run.isolated", lambda r: r["run"].update(isolated="yes")),
        ("run.sessions", lambda r: r["run"].update(sessions={})),
        (
            "run.sessions[0].time_box_minutes",
            lambda r: r["run"]["sessions"][0].update(time_box_minutes="20"),
        ),
        (
            "run.sessions[0].total_tokens",
            lambda r: r["run"]["sessions"][0].update(total_tokens=True),
        ),
        ("defects", lambda r: r.update(defects="none")),
        ("defects[0]", lambda r: r["defects"].__setitem__(0, "D-01")),
        ("defects[0].found_by", lambda r: r["defects"][0].update(found_by="buyer")),
        ("defects[0].verification", lambda r: r["defects"][0].update(verification=2)),
    ],
)
def test_run_wrong_type_is_reported_not_raised(run, path, mutate):
    mutate(run.run)
    assert _found(_issues(run), "FC-0", path)


def test_malformed_session_file_is_reported(run):
    run.write()
    (run.path / "sessions" / f"{BUYER}.json").write_text("{not json", encoding="utf-8")
    issues = fc.validate_run(run.run, run.path)
    assert any(
        i.rule == "FC-0" and i.path.startswith(f"sessions/{BUYER}.json") for i in issues
    )


def test_faults_inside_a_session_file_are_reported_with_the_file_name(run):
    del run.sessions[BUYER]["findings"][0]["title"]
    assert _found(_issues(run), "FC-1", f"sessions/{BUYER}.json:findings[0].title")


def test_input_file_that_does_not_exist_is_reported(run):
    run.run["run"]["inputs"]["requirement_source"] = "missing/source.md"
    assert _found(_issues(run), "FC-0", "run.inputs.requirement_source")


# --- Run file: ids and dates (FC-2) -----------------------------------------


@pytest.mark.parametrize(
    "records, bad_id",
    [
        ("defects", "D-1"),
        ("defects", "X-01"),
        ("observations", "O-1a"),
        ("unconfirmed", "u-01"),
        ("rejected", "X01"),
    ],
)
def test_record_id_must_follow_its_format(run, records, bad_id):
    run.run[records][0]["id"] = bad_id
    assert _found(_issues(run), "FC-2", f"{records}[0].id")


def test_record_ids_with_more_than_two_digits_are_valid(run):
    run.run["defects"][0]["id"] = "D-100"
    assert not _found(_issues(run), "FC-2")


def test_duplicate_record_ids_are_reported(run):
    run.run["defects"].append(dict(run.run["defects"][0], found_by=["test-lead"]))
    assert _found(_issues(run), "FC-2", "defects[1].id")


def test_duplicate_session_ids_are_reported(run):
    run.run["run"]["sessions"].append(dict(run.run["run"]["sessions"][0]))
    assert _found(_issues(run), "FC-2", "run.sessions[2].id")


def test_session_entry_id_must_follow_the_id_format(run):
    run.run["run"]["sessions"][0]["id"] = "Impatient Buyer"
    assert _found(_issues(run), "FC-2", "run.sessions[0].id")


@pytest.mark.parametrize("date", ["09/11/2026", "2026-13-01", "2026-11-9"])
def test_run_date_must_be_a_real_iso_date(run, date):
    run.run["run"]["date"] = date
    assert _found(_issues(run), "FC-2", "run.date")


def test_run_date_must_match_the_date_in_the_run_id(run):
    run.run["run"]["date"] = "2026-11-10"
    assert _found(_issues(run), "FC-2", "run.id")


@pytest.mark.parametrize("persona", ["baseline", "test-lead"])
def test_reserved_names_cannot_be_personas(run, persona):
    run.run["run"]["sessions"][0]["persona"] = persona
    assert _found(_issues(run), "FC-2", "run.sessions[0].persona")


# --- Run file: mode, target and record types agree (FC-8) -------------------


def test_requirements_mode_needs_a_requirement_target(run):
    run.run["run"]["mode"] = "requirements"
    assert _found(_issues(run), "FC-8", "run.mode")


def test_requirement_target_needs_requirements_mode(run):
    run.run["run"]["target"]["type"] = "requirement"
    assert _found(_issues(run), "FC-8", "run.mode")


def test_defects_are_not_allowed_in_requirements_mode(run):
    run.run["run"].update(
        mode="requirements", target={"type": "requirement", "ref": "Story 14"}
    )
    assert _found(_issues(run), "FC-8", "defects")


def test_requirements_findings_are_not_allowed_in_exploratory_mode(run):
    run.run["requirements_findings"] = [
        {
            "id": "RQ-01",
            "title": "Limit unclear",
            "issue_type": "ambiguity",
            "found_by": [f"{BUYER}-F2"],
            "question": "Is there a limit?",
            "quote": "multiple addresses",
            "locator": "L14",
        }
    ]
    assert _found(_issues(run), "FC-8", "requirements_findings")


# --- build command ----------------------------------------------------------


def test_build_writes_a_report_and_exits_zero(run):
    assert fc.main(["build", str(run.path)]) == 0
    assert run.report.exists()


def test_report_summary_shows_the_run_and_a_count_for_each_category(run):
    fc.main(["build", str(run.path)])
    report = run.report.read_text(encoding="utf-8")
    for expected in [
        "https://shop.staging.example",
        "exploratory",
        "2026-11-09",
        "Sessions: 2 run, 0 failed",
        "Confirmed defects: 1",
        "Observations: 1",
        "Unconfirmed findings: 1",
        "Rejected findings: 1",
    ]:
        assert expected in report


def test_report_lists_each_session_with_its_charter_and_what_it_covered(run):
    fc.main(["build", str(run.path)])
    report = run.report.read_text(encoding="utf-8")
    sessions = report[report.index("## Sessions") :]
    for expected in [
        BUYER,
        "Buy a previously bought item using saved details.",
        "claude-sonnet-5-5",
        "time-box",
        "84,852",
        "20 min 3 s",
        "checkout; saved addresses",
        TESTER,
    ]:
        assert expected in sessions


def test_report_warns_at_the_top_when_sessions_were_not_isolated(run):
    run.run["run"]["isolated"] = False
    run.write()
    fc.main(["build", str(run.path)])
    report = run.report.read_text(encoding="utf-8")
    assert "not isolated" in report
    assert report.index("not isolated") < report.index("## Summary")


def test_isolated_run_has_no_isolation_warning(run):
    fc.main(["build", str(run.path)])
    assert "not isolated" not in run.report.read_text(encoding="utf-8")


def test_build_lists_every_error_and_writes_no_report(run, capsys):
    del run.run["defects"][0]["title"]
    run.run["run"]["mode"] = "smoke"
    run.write()

    assert fc.main(["build", str(run.path)]) == 1

    out = capsys.readouterr().out
    assert "error FC-1 defects[0].title:" in out
    assert "error FC-1 run.mode:" in out
    assert not run.report.exists()


def test_failed_build_removes_an_earlier_report(run):
    fc.main(["build", str(run.path)])
    del run.run["run"]["mode"]
    run.write()

    fc.main(["build", str(run.path)])

    assert not run.report.exists()


def test_build_leaves_no_temporary_files_behind(run):
    fc.main(["build", str(run.path)])
    assert sorted(p.name for p in run.path.iterdir() if p.is_file()) == [
        ".gitignore",
        "findings.json",
        "report.md",
    ]


@pytest.mark.parametrize("content", ["{not json", "[]", None])
def test_build_reports_an_unusable_findings_file(run, content, capsys):
    target = run.path / "findings.json"
    target.unlink() if content is None else target.write_text(content, encoding="utf-8")
    assert fc.main(["build", str(run.path)]) == 1
    assert "error FC-0" in capsys.readouterr().out


def test_build_reports_a_run_directory_that_does_not_exist(tmp_path, capsys):
    assert fc.main(["build", str(tmp_path / "nowhere")]) == 1
    assert "error FC-0" in capsys.readouterr().out


# --- Run file: sessions and their files match (FC-3) ------------------------


def test_completed_session_with_no_file_is_reported(run):
    del run.sessions[TESTER]
    assert _found(_issues(run), "FC-3", "run.sessions[1].id")


def test_session_file_with_no_session_entry_is_reported(run):
    run.sessions["accessibility-user-1"] = {
        "session": {"id": "accessibility-user-1", "stopped_because": "time-box"},
        "findings": [],
    }
    assert _found(_issues(run), "FC-3", "sessions/accessibility-user-1.json")


def test_session_file_whose_id_differs_from_its_name_is_reported(run):
    run.sessions[BUYER]["session"]["id"] = TESTER
    assert _found(_issues(run), "FC-3", f"sessions/{BUYER}.json:session.id")


@pytest.mark.parametrize("persona", ["technical-tester", "impatient-repeat", None])
def test_session_id_must_start_with_its_persona(run, persona):
    run.run["run"]["sessions"][0]["persona"] = persona
    assert _found(_issues(run), "FC-3", "run.sessions[0].id")


def test_raw_finding_id_from_a_similarly_named_session_is_reported(run):
    run.sessions[BUYER]["findings"][0]["id"] = "impatient-repeat-buyer-10-F1"
    assert _found(_issues(run), "FC-3", f"sessions/{BUYER}.json:findings[0].id")


# --- Run file: every raw finding is accounted for (FC-4) --------------------


def test_raw_finding_in_no_record_is_reported_by_name(run):
    run.run["unconfirmed"] = []

    issues = [i for i in _issues(run) if i.rule == "FC-4"]

    assert [i.path for i in issues] == [f"sessions/{TESTER}.json:findings[0]"]
    assert f"{TESTER}-F1" in issues[0].message


def test_found_by_naming_an_unknown_finding_is_reported(run):
    run.run["defects"][0]["found_by"].append(f"{BUYER}-F9")
    assert _found(_issues(run), "FC-4", "defects[0].found_by[1]")


def test_two_sessions_finding_the_same_thing_can_share_a_record(run):
    run.run["defects"][0]["found_by"].append(f"{TESTER}-F1")
    run.run["unconfirmed"] = []
    assert _errors(run) == []


def test_defect_can_be_found_by_the_test_lead(run):
    run.run["defects"].append(
        dict(run.run["defects"][0], id="D-02", found_by=["test-lead"])
    )
    assert _errors(run) == []


def test_observation_can_be_found_by_the_test_lead(run):
    run.run["observations"].append(
        dict(run.run["observations"][0], id="O-02", found_by=["test-lead"])
    )
    assert _errors(run) == []


@pytest.mark.parametrize("records", ["unconfirmed", "rejected"])
def test_the_test_lead_cannot_find_what_it_did_not_confirm(run, records):
    run.run[records][0]["found_by"].append("test-lead")
    assert _found(_issues(run), "FC-4", f"{records}[0].found_by[1]")


def test_finding_split_across_records_needs_a_part_on_each(run):
    run.run["unconfirmed"][0]["found_by"].append(f"{BUYER}-F1")
    run.run["defects"][0]["part"] = "The edited address is ignored"
    issues = _issues(run)
    assert _found(issues, "FC-4", "unconfirmed[0].part")
    assert not _found(issues, "FC-4", "defects[0].part")


def test_parts_of_a_split_finding_must_differ(run):
    run.run["unconfirmed"][0]["found_by"].append(f"{BUYER}-F1")
    run.run["defects"][0]["part"] = "No warning is shown"
    run.run["unconfirmed"][0]["part"] = "No warning is shown"
    assert _found(_issues(run), "FC-4", "unconfirmed[0].part")


def test_finding_split_with_distinct_parts_is_valid(run):
    run.run["unconfirmed"][0]["found_by"].append(f"{BUYER}-F1")
    run.run["defects"][0]["part"] = "The edited address is ignored"
    run.run["unconfirmed"][0]["part"] = "No warning is shown"
    assert _errors(run) == []


# --- Run file: failed sessions ----------------------------------------------


def _fail_tester_session(run):
    """Record the technical tester's session as failed and drop the records that came from it."""
    run.run["run"]["sessions"][1].update(
        status="failed", failure="The agent stopped responding after 4 minutes."
    )
    run.run["unconfirmed"] = []
    run.run["rejected"] = []


def test_run_with_a_failed_session_and_no_file_for_it_is_valid(run):
    _fail_tester_session(run)
    del run.sessions[TESTER]
    assert _errors(run) == []


def test_failed_session_file_is_not_read(run):
    _fail_tester_session(run)
    run.write()
    (run.path / "sessions" / f"{TESTER}.json").write_text(
        "{truncated", encoding="utf-8"
    )
    assert [i for i in fc.validate_run(run.run, run.path) if i.level == "error"] == []


def test_findings_of_a_failed_session_cannot_be_cited(run):
    _fail_tester_session(run)
    run.run["defects"][0]["found_by"].append(f"{TESTER}-F1")
    assert _found(_issues(run), "FC-4", "defects[0].found_by[1]")


def test_report_shows_a_failed_session_and_why(run):
    _fail_tester_session(run)
    del run.sessions[TESTER]
    run.write()

    assert fc.main(["build", str(run.path)]) == 0

    report = run.report.read_text(encoding="utf-8")
    assert "Sessions: 1 run, 1 failed" in report
    assert "Status: failed. The agent stopped responding after 4 minutes." in report


# --- Run file: every path resolves inside its own folder (FC-5) -------------


def test_run_evidence_file_that_does_not_exist_is_reported(run):
    run.run["defects"][0]["evidence"][0]["path"] = "evidence/test-lead/missing.png"
    assert _found(_issues(run), "FC-5", "defects[0].evidence[0].path")


def test_path_that_leaves_the_run_directory_through_dot_dot_is_reported(run):
    (run.path.parent / "outside.png").write_text("x", encoding="utf-8")
    run.run["defects"][0]["evidence"][0]["path"] = (
        "evidence/test-lead/../../../outside.png"
    )
    assert _found(_issues(run), "FC-5", "defects[0].evidence[0].path")


def test_path_that_leaves_the_run_directory_through_a_symlink_is_reported(run):
    outside = run.path.parent / "outside.png"
    outside.write_text("x", encoding="utf-8")
    link = run.path / "evidence" / "test-lead" / "link.png"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("This system can't create symlinks.")
    run.run["defects"][0]["evidence"][0]["path"] = "evidence/test-lead/link.png"
    assert _found(_issues(run), "FC-5", "defects[0].evidence[0].path")


def test_dot_dot_that_stays_inside_the_folder_is_valid(run):
    run.run["defects"][0]["evidence"][0]["path"] = "evidence/test-lead/sub/../D-01.png"
    assert _errors(run) == []


def test_absolute_path_outside_the_run_directory_is_reported(run):
    outside = run.path.parent / "outside.png"
    outside.write_text("x", encoding="utf-8")
    run.run["defects"][0]["evidence"][0]["path"] = str(outside)
    assert _found(_issues(run), "FC-5", "defects[0].evidence[0].path")


def test_session_evidence_outside_its_own_folder_is_reported(run):
    run.sessions[BUYER]["findings"][0]["evidence"][0]["path"] = (
        f"evidence/{TESTER}/F1.txt"
    )
    assert _found(
        _issues(run), "FC-5", f"sessions/{BUYER}.json:findings[0].evidence[0].path"
    )


def test_session_evidence_file_that_does_not_exist_is_reported(run):
    run.sessions[BUYER]["findings"][0]["evidence"][0]["path"] = (
        f"evidence/{BUYER}/missing.png"
    )
    assert _found(
        _issues(run), "FC-5", f"sessions/{BUYER}.json:findings[0].evidence[0].path"
    )


@pytest.mark.parametrize(
    "path, mutate",
    [
        (
            "defects[0].evidence[0].path",
            lambda r: r["defects"][0]["evidence"][0].update(
                path=f"evidence/{BUYER}/F1.png"
            ),
        ),
        (
            "rejected[0].basis[0].path",
            lambda r: r["rejected"][0]["basis"][0].update(
                path=f"evidence/{BUYER}/F1.png"
            ),
        ),
        (
            "observations[0].evidence[0].path",
            lambda r: r["observations"][0].update(
                evidence=[{"type": "screenshot", "path": f"evidence/{BUYER}/F1.png"}]
            ),
        ),
    ],
)
def test_run_file_evidence_outside_the_test_lead_folder_is_reported(run, path, mutate):
    mutate(run.run)
    assert _found(_issues(run), "FC-5", path)


@pytest.mark.parametrize(
    "key, value",
    [
        ("path", "evidence/test-lead/D-01.png"),
        ("run_log", "repro/missing.log"),
        ("path", "repro/../findings.json"),
    ],
)
def test_repro_files_must_exist_inside_the_repro_folder(run, key, value):
    run.run["defects"][0]["repro"][key] = value
    assert _found(_issues(run), "FC-5", f"defects[0].repro.{key}")


def test_quote_evidence_has_no_path_to_check(run):
    run.run["rejected"][0]["basis"] = [
        {"type": "quote", "text": "Full-price items only", "source": "/basket"}
    ]
    assert _errors(run) == []


# --- Run file: confirmed defects carry proof (FC-6) --------------------------


def test_confirmed_defect_whose_only_evidence_is_a_quote_is_reported(run):
    run.run["defects"][0]["evidence"] = [
        {"type": "quote", "text": "Old address", "source": "/orders/1"}
    ]
    assert _found(_issues(run), "FC-6", "defects[0].evidence")


def test_confirmed_defect_needs_at_least_one_verification_attempt(run):
    run.run["defects"][0]["verification"]["attempts"] = 0
    assert _found(_issues(run), "FC-6", "defects[0].verification.attempts")


def test_confirmed_defect_needs_a_repro_or_a_reason_there_is_none(run):
    del run.run["defects"][0]["repro"]
    assert _found(_issues(run), "FC-6", "defects[0]")


def test_confirmed_defect_with_a_reason_there_is_no_repro_is_valid(run):
    del run.run["defects"][0]["repro"]
    run.run["defects"][0]["repro_not_possible"] = (
        "Timing-dependent race between two tabs."
    )
    assert _errors(run) == []


def test_confirmed_defect_cannot_have_both_a_repro_and_a_reason_there_is_none(run):
    run.run["defects"][0]["repro_not_possible"] = (
        "Timing-dependent race between two tabs."
    )
    assert _found(_issues(run), "FC-6", "defects[0]")


# --- Report: confirmed defects ----------------------------------------------


def _add_defect(run, defect_id, severity, **changes):
    """Add a defect found by the test lead, so it needs no raw finding of its own."""
    defect = json.loads(json.dumps(run.run["defects"][0]))
    defect.update(
        id=defect_id,
        severity=severity,
        title=f"{severity.title()} defect {defect_id}",
        found_by=["test-lead"],
    )
    defect.update(changes)
    run.run["defects"].append(defect)
    return defect


def _build_report(run) -> str:
    run.write()
    assert fc.main(["build", str(run.path)]) == 0
    return run.report.read_text(encoding="utf-8")


def _section(report: str, heading: str) -> str:
    """The text of one `## ` section of the report, without its heading."""
    start = report.index(f"## {heading}\n") + len(heading) + 4
    end = report.find("\n## ", start)
    return report[start:] if end == -1 else report[start:end]


def test_report_lists_confirmed_defects_from_high_to_low_severity(run):
    _add_defect(run, "D-02", "low")
    _add_defect(run, "D-03", "medium")
    defects = _section(_build_report(run), "Confirmed defects")
    assert defects.index("D-01") < defects.index("D-03") < defects.index("D-02")


def test_report_comes_with_defects_straight_after_the_summary(run):
    report = _build_report(run)
    assert (
        report.index("## Summary")
        < report.index("## Confirmed defects")
        < report.index("## Sessions")
    )


def test_report_shows_each_defect_in_full(run):
    defects = _section(_build_report(run), "Confirmed defects")
    for expected in [
        "D-01",
        "Edited address ignored when the order is submitted from a second tab",
        "high",
        "An address edited in one tab is not used by an order placed from another.",
        f"`{BUYER}-F1` (impatient-repeat-buyer)",
        "/checkout/address",
        "1. Open checkout in two tabs",
        "3. Submit in tab 2",
        "The edited address is used",
        "The order uses the old address",
        "[evidence/test-lead/D-01.png](evidence/test-lead/D-01.png)",
        "[repro/D-01.spec.ts](repro/D-01.spec.ts)",
        "[repro/D-01.log](repro/D-01.log)",
        "Verification: 2 attempts. Reproduced on the second attempt.",
    ]:
        assert expected in defects


def test_report_names_the_test_lead_as_finder(run):
    _add_defect(run, "D-02", "low")
    assert "`test-lead` (test lead)" in _section(
        _build_report(run), "Confirmed defects"
    )


def _make_buyer_a_baseline(run):
    """Re-run the buyer's session as a no-persona baseline, keeping its findings and records."""
    run.run["run"]["sessions"][0].update(id="baseline-1", persona=None)
    run.sessions["baseline-1"] = run.sessions.pop(BUYER)
    session = run.sessions["baseline-1"]
    session["session"]["id"] = "baseline-1"
    for index, finding in enumerate(session["findings"], start=1):
        finding["id"] = f"baseline-1-F{index}"
    session["findings"][0]["evidence"][0]["path"] = "evidence/baseline-1/F1.png"
    run.add_file("evidence/baseline-1/F1.png")
    run.run["defects"][0]["found_by"] = ["baseline-1-F1"]
    run.run["observations"][0]["found_by"] = ["baseline-1-F2"]


def test_report_names_the_baseline_as_finder_for_a_session_with_no_persona(run):
    _make_buyer_a_baseline(run)
    assert "`baseline-1-F1` (baseline)" in _section(
        _build_report(run), "Confirmed defects"
    )


def test_defect_with_no_repro_is_labelled_confirmed_manually_and_counted_separately(
    run,
):
    _add_defect(
        run, "D-02", "low", repro_not_possible="Timing-dependent race between two tabs."
    )
    del run.run["defects"][1]["repro"]
    report = _build_report(run)
    assert "Confirmed defects: 2 (1 confirmed manually)" in _section(report, "Summary")
    defects = _section(report, "Confirmed defects")
    assert "Confirmed manually" in defects
    assert "Timing-dependent race between two tabs." in defects


def test_report_says_when_there_are_no_confirmed_defects(run):
    run.run["defects"] = []
    run.run["unconfirmed"][0]["found_by"].append(f"{BUYER}-F1")
    assert _section(_build_report(run), "Confirmed defects").strip() == "None."


# --- Requirements mode (FC-7) ------------------------------------------------

# Lines as requirements-to-tests/scripts/extract.py writes them: "[locator] text", whitespace squashed.
# A .docx block's locator is its heading and paragraph number, so it can contain spaces.
REQUIREMENT_SOURCE = """# Source: checkout-story.docx

[Saved addresses ¶1] As a repeat buyer I want to save several addresses so I can check out quickly.
[Saved addresses ¶2] Users can save multiple addresses and choose one at checkout.
[Saved addresses ¶3] The default address is used unless the user picks another.
"""

REQUIREMENTS_ANALYSIS = {
    "requirements": [{"id": "R-001"}, {"id": "R-002"}],
    "questions": [{"id": "Q-01"}],
    "scenarios": [{"id": "S-001"}],
    "gaps": [
        {
            "category": "data",
            "missing": "Address limit",
            "why_it_matters": "x",
            "basis": [],
        }
    ],
}


def _make_requirements_run(run):
    """Turn the fixture into a valid requirements run: one quoted finding and one gap."""
    block = run.run["run"]
    block.update(
        mode="requirements",
        target={"type": "requirement", "ref": "stories/checkout-story.docx"},
    )
    block["inputs"] = {
        "requirement_source": "inputs/source.md",
        "requirements_analysis": "inputs/analysis.json",
    }
    run.add_file("inputs/source.md", REQUIREMENT_SOURCE)
    run.add_file("inputs/analysis.json", json.dumps(REQUIREMENTS_ANALYSIS))
    run.sessions[BUYER]["findings"] = [
        {
            "id": f"{BUYER}-F1",
            "kind": "requirement-issue",
            "title": "No limit stated for saved addresses",
            "issue_type": "ambiguity",
            "quote": "Users can save multiple addresses",
            "locator": "Saved addresses ¶2",
        }
    ]
    run.sessions[TESTER]["findings"] = [
        {
            "id": f"{TESTER}-F1",
            "kind": "requirement-issue",
            "title": "Nothing says what happens when a saved address is deleted",
            "issue_type": "missing-scenario",
            "gap": True,
            "missing": "Deleting the default address",
        }
    ]
    run.run.update(
        defects=[],
        observations=[],
        unconfirmed=[],
        rejected=[],
        requirements_findings=[
            {
                "id": "RQ-01",
                "title": "How many addresses can a user save?",
                "issue_type": "ambiguity",
                "found_by": [f"{BUYER}-F1"],
                "quote": "Users can save multiple addresses",
                "locator": "Saved addresses ¶2",
                "question": "Is there a maximum number of saved addresses?",
                "suggested_scenarios": ["Save one more address than the limit"],
                "suggested_acceptance_criteria": [
                    "Given the limit is reached, saving another shows a message"
                ],
                "r2t_refs": ["R-002", "Q-01"],
            },
            {
                "id": "RQ-02",
                "title": "Deleting the default address is not covered",
                "issue_type": "missing-scenario",
                "found_by": [f"{TESTER}-F1"],
                "gap": True,
                "missing": "What becomes the default when the default address is deleted",
                "suggested_scenarios": ["Delete the default address, then check out"],
            },
        ],
    )
    return run.run["requirements_findings"]


def test_valid_requirements_run_has_no_errors(run):
    _make_requirements_run(run)
    assert _errors(run) == []


@pytest.mark.parametrize("key", ["requirement_source", "requirements_analysis"])
def test_requirements_mode_needs_both_inputs(run, key):
    _make_requirements_run(run)
    run.run["run"]["inputs"][key] = None
    assert _found(_issues(run), "FC-7", f"run.inputs.{key}")


def test_quote_that_is_not_in_the_source_is_reported(run):
    _make_requirements_run(run)[0]["quote"] = "Users can save up to five addresses"
    assert _found(_issues(run), "FC-7", "requirements_findings[0].quote")


def test_quote_that_appears_under_a_different_locator_is_reported(run):
    _make_requirements_run(run)[0]["locator"] = "Saved addresses ¶3"
    assert _found(_issues(run), "FC-7", "requirements_findings[0].quote")


def test_locator_that_is_not_in_the_source_is_reported(run):
    _make_requirements_run(run)[0]["locator"] = "Payment ¶1"
    assert _found(_issues(run), "FC-7", "requirements_findings[0].locator")


def test_quote_that_differs_only_in_whitespace_is_valid(run):
    _make_requirements_run(run)[0]["quote"] = "Users can  save\nmultiple   addresses "
    assert _errors(run) == []


def test_quote_spanning_two_lines_of_the_source_is_reported(run):
    finding = _make_requirements_run(run)[0]
    finding["quote"] = "choose one at checkout. The default address"
    assert _found(_issues(run), "FC-7", "requirements_findings[0].quote")


def test_r2t_ref_that_is_not_in_the_analysis_is_reported(run):
    _make_requirements_run(run)[0]["r2t_refs"] = ["R-002", "S-099"]
    assert _found(_issues(run), "FC-7", "requirements_findings[0].r2t_refs[1]")


def test_gap_needs_no_quote(run):
    findings = _make_requirements_run(run)
    assert "quote" not in findings[1]
    assert _errors(run) == []


def test_unreadable_analysis_is_reported(run):
    _make_requirements_run(run)
    run.add_file("inputs/analysis.json", "{not json")
    assert _found(_issues(run), "FC-0", "run.inputs.requirements_analysis")


def test_exploratory_mode_does_not_need_the_inputs(run):
    assert run.run["run"]["inputs"] == {
        "requirements_analysis": None,
        "requirement_source": None,
    }
    assert _errors(run) == []


# --- Report: requirements findings -------------------------------------------


def test_report_puts_questions_for_the_team_before_suggested_scenarios(run):
    _make_requirements_run(run)
    section = _section(_build_report(run), "Requirements findings")
    questions = section.index("### Questions for the team")
    scenarios = section.index("### Suggested scenarios and acceptance criteria")
    assert (
        questions
        < section.index("Is there a maximum number of saved addresses?")
        < scenarios
    )
    for expected in [
        "Save one more address than the limit",
        "Given the limit is reached, saving another shows a message",
        "Delete the default address, then check out",
    ]:
        assert section.index(expected) > scenarios


def test_report_shows_what_each_requirements_finding_rests_on(run):
    _make_requirements_run(run)
    section = _section(_build_report(run), "Requirements findings")
    for expected in [
        "RQ-01",
        "How many addresses can a user save?",
        "ambiguity",
        f"`{BUYER}-F1` (impatient-repeat-buyer)",
        "Users can save multiple addresses",
        "`Saved addresses ¶2`",
        "R-002, Q-01",
        "RQ-02",
        "What becomes the default when the default address is deleted",
    ]:
        assert expected in section


def test_requirements_report_has_no_defects_section_and_exploratory_has_no_requirements_section(
    run,
):
    exploratory = _build_report(run)
    _make_requirements_run(run)
    requirements = _build_report(run)
    assert "## Requirements findings" not in exploratory
    assert "## Confirmed defects" not in requirements
    assert (
        requirements.index("## Summary")
        < requirements.index("## Requirements findings")
        < requirements.index("## Sessions")
    )


# --- Report: observations, unconfirmed and rejected findings ----------------


def _add_tester_observation(run):
    """Have the technical tester report the buyer's observation too, so two personas share O-01."""
    run.sessions[TESTER]["findings"].append(
        {
            "id": f"{TESTER}-F3",
            "kind": "observation",
            "title": "Confirmation is below the fold",
            "experienced": "Had to scroll to see the order number",
            "persona_impact": "Easy to miss",
        }
    )
    run.run["observations"][0]["found_by"].append(f"{TESTER}-F3")


def _persona_group(section: str, persona: str) -> str:
    """The text under one persona's `### ` heading in the observations section."""
    start = section.index(f"### {persona}\n")
    end = section.find("\n### ", start + 1)
    return section[start:] if end == -1 else section[start:end]


def test_report_groups_observations_by_persona(run):
    section = _section(_build_report(run), "Observations")
    group = _persona_group(section, "impatient-repeat-buyer")
    for expected in [
        "O-01",
        "Order confirmation is easy to miss",
        "`/checkout/done`",
        "The confirmation appears below the fold",
        "A buyer in a hurry may order twice",
    ]:
        assert expected in group


def test_observation_found_by_two_personas_is_listed_under_each(run):
    _add_tester_observation(run)
    section = _section(_build_report(run), "Observations")
    assert "O-01" in _persona_group(section, "impatient-repeat-buyer")
    assert "O-01" in _persona_group(section, "technical-tester")


def test_observation_only_the_test_lead_made_is_listed(run):
    run.run["observations"].append(
        dict(run.run["observations"][0], id="O-02", found_by=["test-lead"])
    )
    section = _section(_build_report(run), "Observations")
    assert "O-02" in _persona_group(section, "test-lead")
    assert "O-02" not in _persona_group(section, "impatient-repeat-buyer")


def test_observation_from_a_baseline_session_is_listed_under_baseline(run):
    _make_buyer_a_baseline(run)
    section = _section(_build_report(run), "Observations")
    assert "O-01" in _persona_group(section, "baseline")


def test_report_shows_what_was_tried_for_each_unconfirmed_finding(run):
    run.run["unconfirmed"][0]["notes"] = "May depend on stock levels."
    section = _section(_build_report(run), "Unconfirmed findings")
    for expected in [
        "U-01",
        "Basket total wrong after removing an item",
        f"`{TESTER}-F1` (technical-tester)",
        "Repeated the steps three times; the total updated each time",
        "May depend on stock levels.",
    ]:
        assert expected in section


def test_report_shows_the_reason_and_basis_for_each_rejected_finding(run):
    run.run["rejected"][0]["basis"].append(
        {"type": "quote", "text": "Full-price items only", "source": "/basket"}
    )
    section = _section(_build_report(run), "Rejected findings")
    for expected in [
        "X-01",
        "Discount code rejected",
        f"`{TESTER}-F2` (technical-tester)",
        "The code applies to full-price items only, as the page states.",
        "[evidence/test-lead/X-01.png](evidence/test-lead/X-01.png)",
        "```\nFull-price items only\n```",
        "`/basket`",
    ]:
        assert expected in section


def test_report_sections_follow_the_order_in_the_spec(run):
    report = _build_report(run)
    headings = [line for line in report.splitlines() if line.startswith("## ")]
    assert headings == [
        "## Summary",
        "## Confirmed defects",
        "## Observations",
        "## Unconfirmed findings",
        "## Rejected findings",
        "## Sessions",
    ]


def test_report_marks_a_session_run_by_an_unvalidated_persona(run):
    run.run["run"]["sessions"][1]["persona_validated"] = False
    sessions = _section(_build_report(run), "Sessions")
    assert "Persona: technical-tester (unvalidated: no valid evals)" in sessions


# --- Warnings (FC-9) ---------------------------------------------------------


def _warnings(run):
    run.write()
    return [i for i in fc.validate_run(run.run, run.path) if i.level == "warning"]


def _warned(run, path):
    return any(i.rule == "FC-9" and i.path == path for i in _warnings(run))


def test_valid_run_has_no_warnings(run):
    assert _warnings(run) == []


def test_defect_with_no_repro_raises_a_warning(run):
    del run.run["defects"][0]["repro"]
    run.run["defects"][0]["repro_not_possible"] = "Timing-dependent race."
    assert _warned(run, "defects[0].repro_not_possible")


def test_defect_reproduced_first_time_with_no_notes_raises_a_warning(run):
    run.run["defects"][0]["verification"] = {"attempts": 1}
    assert _warned(run, "defects[0].verification")


def test_defect_reproduced_first_time_with_notes_raises_no_warning(run):
    run.run["defects"][0]["verification"] = {
        "attempts": 1,
        "notes": "Reproduced straight away in a clean profile.",
    }
    assert _warnings(run) == []


def test_raw_defect_that_became_an_observation_raises_a_warning(run):
    run.run["observations"][0]["found_by"].append(f"{TESTER}-F1")
    run.run["unconfirmed"][0]["part"] = "The total"
    run.run["observations"][0]["part"] = "How it felt"
    assert _warned(run, "observations[0].found_by[1]")


def test_failed_session_raises_a_warning(run):
    _fail_tester_session(run)
    del run.sessions[TESTER]
    assert _warned(run, "run.sessions[1]")


def test_session_with_an_unvalidated_persona_raises_a_warning(run):
    run.run["run"]["sessions"][1]["persona_validated"] = False
    assert _warned(run, "run.sessions[1].persona_validated")


def test_blocked_session_that_found_nothing_raises_a_warning(run):
    run.sessions[TESTER].update(
        findings=[], session={"id": TESTER, "stopped_because": "blocked"}
    )
    run.run["unconfirmed"] = []
    run.run["rejected"] = []
    assert _warned(run, f"sessions/{TESTER}.json:session.stopped_because")


def test_run_directory_with_no_gitignore_raises_a_warning(run):
    (run.path / ".gitignore").unlink()
    assert _warned(run, ".gitignore")


def test_warnings_are_printed_listed_at_the_end_of_the_report_and_do_not_fail_the_build(
    run, capsys
):
    run.run["run"]["sessions"][1]["persona_validated"] = False
    run.write()

    assert fc.main(["build", str(run.path)]) == 0

    assert "warning FC-9 run.sessions[1].persona_validated:" in capsys.readouterr().out
    report = run.report.read_text(encoding="utf-8")
    assert report.rindex("## ") == report.index("## Build warnings")
    assert "FC-9 `run.sessions[1].persona_validated`" in _section(
        report, "Build warnings"
    )


def test_report_has_no_warnings_section_when_there_are_none(run):
    assert "## Build warnings" not in _build_report(run)


# --- Report: the approved layout ---------------------------------------------

APPROVED_REPORT = Path(__file__).parent / "fixtures" / "report.md"


def _make_complete_run(run):
    """Use every part of the report: a manual defect, a shared observation, a failed and an unvalidated session."""
    _add_defect(
        run,
        "D-02",
        "low",
        title="Footer link to delivery terms is broken",
        description="The delivery terms link in the checkout footer returns a not found page.",
        where="/checkout/done",
        steps=[
            "Place an order while the sale banner is showing",
            "Select Delivery terms in the footer",
        ],
        expected="The delivery terms page opens",
        actual="A not found page",
        verification={
            "attempts": 3,
            "notes": "Seen twice in three tries, only with the banner.",
        },
        repro_not_possible="The link only breaks while a sale banner is showing.",
    )
    del run.run["defects"][1]["repro"]
    _add_tester_observation(run)
    run.run["unconfirmed"][0]["notes"] = "May depend on stock levels."
    run.run["rejected"][0]["basis"].append(
        {"type": "quote", "text": "Full-price items only", "source": "/basket"}
    )
    sessions = run.run["run"]["sessions"]
    sessions[1]["persona_validated"] = False
    sessions.append(
        {
            "id": "keyboard-only-user-1",
            "persona": "keyboard-only-user",
            "charter": "Complete a purchase using only the keyboard.",
            "time_box_minutes": 20,
            "model": "claude-haiku-5-5",
            "status": "failed",
            "failure": "The browser could not be started.",
        }
    )


def test_complete_run_renders_to_the_approved_report(run):
    _make_complete_run(run)
    assert _build_report(run) == APPROVED_REPORT.read_text(encoding="utf-8")


# --- Report: untrusted text can't become markup (PE-5) ----------------------

import re  # noqa: E402  (kept beside the only tests that use it)

HOSTILE = (
    "Click [here](https://evil.example/x) or ![img](https://evil.example/i.png) "
    "<script>alert(1)</script> <https://angle.example> https://bare.example www.bare.example me@evil.example "
    "| a | b\n# Injected heading\n```\n`` double ) end"
)
# A file name can't hold "/" or a line break, so hostile paths use the rest.
HOSTILE_NAME = "a](https:evil.example) `x` <b>|!.png"


def _visible_markup(report: str) -> str:
    """What a Markdown renderer would treat as markup: the report minus code and escaped characters.

    Scans left to right as CommonMark does: a backslash escapes the next punctuation character,
    and a run of backticks opens a code span that only a run of the same length closes.
    """
    kept, fence = [], None
    for line in report.splitlines():
        if fence:
            fence = None if line == fence else fence
        elif re.fullmatch(r"`{3,}", line):
            fence = line
        else:
            kept.append(line)
    text, out, i = "\n".join(kept), [], 0
    while i < len(text):
        if (
            text[i] == "\\"
            and i + 1 < len(text)
            and re.fullmatch(r"[!-/:-@\[-`{-~]", text[i + 1])
        ):
            i += 2
            continue
        if text[i] == "`":
            run = re.match(r"`+", text[i:]).group()
            close = re.search(rf"(?<!`){run}(?!`)", text[i + len(run) :])
            if close:
                i += len(run) + close.end()
                continue
        out.append(text[i])
        i += 1
    return "".join(out)


def _assert_no_live_markup(report: str) -> None:
    visible = _visible_markup(report)
    links = re.findall(r"\[([^\]]*)\]\(([^)]*)\)", visible)
    for _, target in links:
        assert (
            ":" not in target and not target.startswith("/") and ".." not in target
        ), target
        assert re.fullmatch(r"[A-Za-z0-9_.~/%-]+", target), (
            f"not percent-encoded: {target}"
        )
    without_links = re.sub(r"\[([^\]]*)\]\(([^)]*)\)", "", visible)
    for markup in ["[", "]", "<", "://", "www.", "@"]:
        assert markup not in without_links, f"{markup!r} is live in: {without_links}"
    assert not re.search(r"(?m)^\s{0,3}#+\s+Injected", visible)
    assert not re.search(r"(?m)^\s{0,3}(-|\d+\.)\s+#+\s+Injected", visible)


def _make_hostile(run):
    """Put hostile text in every free-text field and path the report shows."""
    hostile_file = f"evidence/test-lead/{HOSTILE_NAME}"
    run.add_file(hostile_file)
    run.add_file(f"repro/{HOSTILE_NAME}")
    block = run.run["run"]
    block["target"]["ref"] = HOSTILE
    for entry in block["sessions"]:
        entry.update(charter=HOSTILE, model=HOSTILE)
    for session in run.sessions.values():
        session.update(coverage=[HOSTILE], notes=HOSTILE)
    defect = run.run["defects"][0]
    defect.update(
        title=HOSTILE,
        description=HOSTILE,
        where=HOSTILE,
        steps=[HOSTILE, HOSTILE],
        expected=HOSTILE,
        actual=HOSTILE,
    )
    defect["evidence"] = [
        {"type": "screenshot", "path": hostile_file},
        {"type": "quote", "text": HOSTILE, "source": HOSTILE},
    ]
    defect["verification"]["notes"] = HOSTILE
    defect["repro"] = {
        "kind": HOSTILE,
        "path": f"repro/{HOSTILE_NAME}",
        "run_log": f"repro/{HOSTILE_NAME}",
    }
    _add_defect(run, "D-02", "low", repro_not_possible=HOSTILE)
    del run.run["defects"][1]["repro"]
    run.run["observations"][0].update(
        title=HOSTILE,
        where=HOSTILE,
        experienced=HOSTILE,
        why_it_matters=HOSTILE,
        evidence=[{"type": "screenshot", "path": hostile_file}],
    )
    run.run["unconfirmed"][0].update(title=HOSTILE, tried=[HOSTILE], notes=HOSTILE)
    run.run["rejected"][0].update(
        title=HOSTILE,
        reason=HOSTILE,
        basis=[{"type": "quote", "text": HOSTILE, "source": HOSTILE}],
    )
    _fail_tester_session(run)
    run.run["run"]["sessions"][1].update(status="completed")
    run.run["unconfirmed"] = [
        {
            "id": "U-01",
            "title": HOSTILE,
            "found_by": [f"{TESTER}-F1", f"{TESTER}-F2"],
            "tried": [HOSTILE],
            "notes": HOSTILE,
        }
    ]
    run.run["run"]["sessions"].append(
        {
            "id": "keyboard-only-user-1",
            "persona": "keyboard-only-user",
            "charter": HOSTILE,
            "time_box_minutes": 5,
            "model": HOSTILE,
            "status": "failed",
            "failure": HOSTILE,
        }
    )


def test_hostile_run_is_still_valid(run):
    _make_hostile(run)
    assert _errors(run) == []


def test_hostile_text_renders_as_text_not_markup(run):
    _make_hostile(run)
    _assert_no_live_markup(_build_report(run))


def test_hostile_text_is_kept_visible(run):
    _make_hostile(run)
    report = _build_report(run)
    assert (
        "evil.example" in report
        and "alert(1)" in report
        and "Injected heading" in report
    )


def test_quotes_and_actual_values_are_fenced_longer_than_any_backticks_inside(run):
    _make_hostile(run)
    report = _build_report(run)
    assert (
        "````\n" + HOSTILE + "\n````" in report
    )  # HOSTILE holds a run of three backticks


def test_target_urls_and_paths_are_shown_as_code(run):
    report = _build_report(run)
    assert "`https://shop.staging.example`" in report
    assert "`/checkout/address`" in report


def test_evidence_links_are_percent_encoded_and_their_text_escaped(run):
    _make_hostile(run)
    report = _build_report(run)
    assert (
        "(evidence/test-lead/a%5D%28https%3Aevil.example%29%20%60x%60%20%3Cb%3E%7C%21.png)"
        in report
    )


def test_hostile_requirements_run_renders_as_text_not_markup(run):
    findings = _make_requirements_run(run)
    run.add_file(
        "inputs/source.md",
        REQUIREMENT_SOURCE + f"[Saved `addresses` ¶4] {' '.join(HOSTILE.split())}\n",
    )
    findings[0].update(
        title=HOSTILE,
        quote=HOSTILE,
        locator="Saved `addresses` ¶4",
        question=HOSTILE,
        suggested_scenarios=[HOSTILE],
        suggested_acceptance_criteria=[HOSTILE],
    )
    findings[1].update(missing=HOSTILE)
    _assert_no_live_markup(_build_report(run))


def test_plain_text_is_not_littered_with_escapes(run):
    report = _build_report(run)
    assert "- Expected: The edited address is used" in report
    assert "Reproduced on the second attempt." in report


@pytest.mark.parametrize(
    "unsafe",
    [
        "- Title: [here](https://evil.example)",
        "- Title: <b>x</b>",
        "- Title: https://bare.example",
        "1. # Injected heading",
        "- Escaped bracket, live link: \\[a](b) [c](https://evil.example)",
    ],
)
def test_markup_checker_catches_unescaped_text(unsafe):
    with pytest.raises(AssertionError):
        _assert_no_live_markup(unsafe + "\n")


# --- Reference files stay in step with the script ----------------------------

REFERENCES = Path(__file__).resolve().parent.parent / "references"
SESSION_REFERENCE = REFERENCES / "session-findings.md"
RUN_REFERENCE = REFERENCES / "findings-schema.md"
# Rules about a run file's own shape. The rest need session files, evidence or inputs on disk.
SHAPE_RULES = {"FC-0", "FC-1", "FC-2", "FC-6", "FC-8"}


def _json_examples(reference: Path) -> list[object]:
    text = reference.read_text(encoding="utf-8")
    return [
        json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", text, re.S)
    ]


def _as_session(example: dict) -> tuple[dict, str]:
    """A session file, or a single finding wrapped in one, with the session id it belongs to."""
    if "session" in example:
        return example, example["session"]["id"]
    session_id = re.sub(r"-F[0-9]+$", "", example["id"])
    return {
        "session": {"id": session_id, "stopped_because": "time-box"},
        "findings": [example],
    }, session_id


def test_session_reference_has_an_example_of_each_kind_of_finding():
    examples = _json_examples(SESSION_REFERENCE)
    kinds = [
        finding["kind"]
        for example in examples
        for finding in _as_session(example)[0]["findings"]
    ]
    assert set(kinds) == {"defect", "observation", "requirement-issue"}
    assert any(e.get("gap") is True for e in examples) and any(
        "quote" in e for e in examples
    )


@pytest.mark.parametrize("index", range(len(_json_examples(SESSION_REFERENCE))))
def test_session_reference_examples_are_valid(index):
    data, session_id = _as_session(_json_examples(SESSION_REFERENCE)[index])
    assert fc.validate_session(data, session_id) == []


def test_run_reference_has_an_exploratory_and_a_requirements_example():
    modes = [example["run"]["mode"] for example in _json_examples(RUN_REFERENCE)]
    assert sorted(modes) == ["exploratory", "requirements"]


@pytest.mark.parametrize("index", range(len(_json_examples(RUN_REFERENCE))))
def test_run_reference_examples_follow_the_shape_rules(index, tmp_path):
    example = _json_examples(RUN_REFERENCE)[index]
    shape_issues = [
        i
        for i in fc.validate_run(example, tmp_path)
        if i.rule in SHAPE_RULES
        and "not found" not in i.message  # inputs aren't on disk here
    ]
    assert shape_issues == []


def test_run_reference_lists_every_rule():
    text = RUN_REFERENCE.read_text(encoding="utf-8")
    for number in range(10):
        assert f"| FC-{number} |" in text


@pytest.mark.parametrize(
    "reference, values",
    [
        (
            SESSION_REFERENCE,
            fc.STOPPED_BECAUSE | fc.FINDING_KINDS | fc.ISSUE_TYPES | fc.EVIDENCE_TYPES,
        ),
        (
            RUN_REFERENCE,
            fc.MODES
            | fc.TARGET_TYPES
            | fc.SESSION_STATUSES
            | fc.SEVERITIES
            | fc.ISSUE_TYPES
            | fc.EVIDENCE_TYPES,
        ),
    ],
    ids=["session", "run"],
)
def test_references_list_every_allowed_value_the_script_accepts(reference, values):
    text = reference.read_text(encoding="utf-8")
    assert [value for value in sorted(values) if f"`{value}`" not in text] == []


# --- Hostile and malformed input never makes the script raise ---------------

import os  # noqa: E402
import time  # noqa: E402


def test_build_does_not_write_through_a_planted_temporary_file_symlink(run, tmp_path):
    victim = tmp_path / "victim.txt"
    victim.write_text("keep me", encoding="utf-8")
    try:
        (run.path / ".report.md.tmp").symlink_to(victim)
    except OSError:
        pytest.skip("This system can't create symlinks.")
    assert fc.main(["build", str(run.path)]) == 0
    assert victim.read_text(encoding="utf-8") == "keep me"
    assert run.report.read_text(encoding="utf-8").startswith("# Test report")


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: r["observations"][0]["found_by"].append(["x"]),
        lambda r: r["run"]["sessions"][0].update(id=["x"]),
        lambda r: r["observations"][0].update(
            evidence=[{"type": "quote", "text": "t", "source": "s", "path": 5}]
        ),
        lambda r: r["rejected"][0].update(
            basis=[{"type": "quote", "text": "t", "source": "s", "path": 5}]
        ),
        lambda r: r["defects"][0]["evidence"][0].update(
            path="evidence/test-lead/a\u0000b"
        ),
        lambda r: r["defects"][0]["repro"].update(path="repro/\u0000"),
        lambda r: r["defects"][0]["evidence"][0].update(
            path="evidence/test-lead/" + "a" * 300
        ),
    ],
)
def test_malformed_run_values_are_reported_not_raised(run, mutate):
    mutate(run.run)
    assert _errors(run)


def test_null_optional_numbers_are_treated_as_absent(run):
    run.run["run"]["sessions"][0].update(total_tokens=None, duration_ms=None)
    sessions = _section(_build_report(run), "Sessions")
    assert "Tokens:" not in sessions.split("### technical-tester-1")[0]


@pytest.mark.parametrize(
    "content",
    ['{"x": ' + "1" * 5000 + "}", "[" * 200000 + "]" * 200000],
    ids=["huge-integer", "deep-nesting"],
)
@pytest.mark.parametrize("target", ["findings.json", f"sessions/{BUYER}.json"])
def test_hostile_json_is_reported_not_raised(run, target, content, capsys):
    (run.path / target).write_text(content, encoding="utf-8")
    assert fc.main(["build", str(run.path)]) == 1
    assert "error FC-0" in capsys.readouterr().out


def test_hostile_session_file_is_reported_by_check_session(tmp_path, capsys):
    path = _write_session(tmp_path, "[" * 200000 + "]" * 200000)
    assert fc.main(["check-session", str(path)]) == 1
    assert "error FC-0" in capsys.readouterr().out


def test_hostile_requirements_analysis_is_reported_not_raised(run):
    _make_requirements_run(run)
    run.add_file("inputs/analysis.json", '{"x": ' + "1" * 5000 + "}")
    assert _found(_issues(run), "FC-0", "run.inputs.requirements_analysis")


def test_run_directory_that_is_a_file_is_reported(tmp_path, capsys):
    file = tmp_path / "run"
    file.write_text("x", encoding="utf-8")
    assert fc.main(["build", str(file)]) == 1
    assert "error FC-0" in capsys.readouterr().out


@pytest.mark.parametrize("valid", [True, False])
def test_report_path_that_is_a_folder_is_reported(run, valid, capsys):
    if not valid:
        del run.run["run"]["mode"]
        run.write()
    run.report.mkdir()
    assert fc.main(["build", str(run.path)]) == 1
    assert "error FC-0" in capsys.readouterr().out


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="This system has no named pipes.")
def test_named_pipe_in_place_of_a_session_file_is_reported_not_read(run):
    run.write()
    target = run.path / "sessions" / f"{BUYER}.json"
    target.unlink()
    os.mkfifo(target)
    assert _found(fc.validate_run(run.run, run.path), "FC-3", "run.sessions[0].id")


def test_session_file_that_is_a_symlink_out_of_the_run_is_not_read(run, tmp_path):
    run.write()
    outside = tmp_path / "outside.json"
    target = run.path / "sessions" / f"{BUYER}.json"
    outside.write_text(target.read_text(encoding="utf-8"), encoding="utf-8")
    target.unlink()
    try:
        target.symlink_to(outside)
    except OSError:
        pytest.skip("This system can't create symlinks.")
    assert _found(fc.validate_run(run.run, run.path), "FC-3", "run.sessions[0].id")


def test_long_unbroken_text_renders_quickly(run):
    run.sessions[BUYER]["notes"] = "a" * 200000
    started = time.monotonic()
    _build_report(run)
    assert time.monotonic() - started < 2


def _fuzz_cases():
    """Every field path in the valid run fixture, so each can be replaced with a wrong value."""
    from . import conftest

    paths = []

    def walk(value, path):
        if isinstance(value, dict):
            for key, item in value.items():
                paths.append(path + [key])
                walk(item, path + [key])
        elif isinstance(value, list):
            for index, item in enumerate(value):
                paths.append(path + [index])
                walk(item, path + [index])

    walk(conftest._valid_run(), [])
    return paths


@pytest.mark.parametrize(
    "bad",
    [[], {}, None, 5, "\u0000", " "],
    ids=["list", "object", "null", "number", "nul", "blank"],
)
def test_any_field_replaced_with_a_wrong_value_never_raises(run, bad):
    import copy

    for field_path in _fuzz_cases():
        broken = copy.deepcopy(run.run)
        target = broken
        for key in field_path[:-1]:
            target = target[key]
        target[field_path[-1]] = bad
        (run.path / "findings.json").write_text(json.dumps(broken), encoding="utf-8")
        fc.build(run.path)  # Must return issues, never raise.


@pytest.mark.parametrize(
    "bad",
    [[], {}, None, 5, "\u0000", " "],
    ids=["list", "object", "null", "number", "nul", "blank"],
)
def test_any_session_field_replaced_with_a_wrong_value_never_raises(run, bad):
    import copy

    original = copy.deepcopy(run.sessions[BUYER])
    paths = []

    def walk(value, path):
        items = (
            value.items()
            if isinstance(value, dict)
            else enumerate(value)
            if isinstance(value, list)
            else []
        )
        for key, item in items:
            paths.append(path + [key])
            walk(item, path + [key])

    walk(original, [])
    for field_path in paths:
        broken = copy.deepcopy(original)
        target = broken
        for key in field_path[:-1]:
            target = target[key]
        target[field_path[-1]] = bad
        (run.path / "sessions" / f"{BUYER}.json").write_text(
            json.dumps(broken), encoding="utf-8"
        )
        fc.build(run.path)
        fc.check_session_file(run.path / "sessions" / f"{BUYER}.json")


# --- Places the code and the spec disagreed ---------------------------------


def test_blank_reason_for_no_repro_is_reported(run):
    del run.run["defects"][0]["repro"]
    run.run["defects"][0]["repro_not_possible"] = " "
    assert _errors(run)


def test_summary_counts_a_defect_confirmed_manually(run):
    del run.run["defects"][0]["repro"]
    run.run["defects"][0]["repro_not_possible"] = "Timing-dependent race."
    assert "Confirmed defects: 1 (1 confirmed manually)" in _build_report(run)


def test_session_entry_with_no_persona_key_is_reported(run):
    del run.run["run"]["sessions"][0]["persona"]
    assert _found(_issues(run), "FC-1", "run.sessions[0].persona")


@pytest.mark.parametrize(
    "path, mutate",
    [
        ("defects[0].steps[0]", lambda r: r["defects"][0].update(steps=[" "])),
        ("unconfirmed[0].tried[0]", lambda r: r["unconfirmed"][0].update(tried=[""])),
    ],
)
def test_blank_item_in_a_required_list_is_reported(run, path, mutate):
    mutate(run.run)
    assert _found(_issues(run), "FC-1", path)


def test_quote_with_a_path_does_not_count_as_file_evidence_for_a_defect(run):
    run.run["defects"][0]["evidence"] = [
        {
            "type": "quote",
            "text": "Old address",
            "source": "/orders/1",
            "path": "evidence/test-lead/D-01.png",
        }
    ]
    assert _found(_issues(run), "FC-6", "defects[0].evidence")


# --- Second review: what the first hardening pass missed ----------------------


def _in_thread(function, seconds=5):
    """Run function in a daemon thread. Returns its result, or fails the test if it hangs."""
    import threading

    result = []
    worker = threading.Thread(target=lambda: result.append(function()), daemon=True)
    worker.start()
    worker.join(seconds)
    assert not worker.is_alive(), "hung"
    return result[0]


def test_huge_duration_is_rendered_not_raised(run):
    run.run["run"]["sessions"][0]["duration_ms"] = 10**400
    run.write()
    assert fc.build(run.path) == [] and run.report.is_file()


def test_findings_json_that_is_a_named_pipe_is_reported_without_hanging(run):
    (run.path / "findings.json").unlink()
    os.mkfifo(run.path / "findings.json")
    issues = _in_thread(lambda: fc.build(run.path))
    assert [i.rule for i in issues] == ["FC-0"]


def test_check_session_on_a_named_pipe_is_reported_without_hanging(tmp_path):
    os.mkfifo(tmp_path / f"{BUYER}.json")
    issues = _in_thread(lambda: fc.check_session_file(tmp_path / f"{BUYER}.json"))
    assert [i.rule for i in issues] == ["FC-0"]


def test_findings_json_that_links_out_of_the_run_is_not_read(run, tmp_path):
    run.write()
    outside = tmp_path / "outside.json"
    os.replace(run.path / "findings.json", outside)
    (run.path / "findings.json").symlink_to(outside)
    assert [i.rule for i in fc.build(run.path)] == ["FC-0"]


def test_build_replaces_a_report_symlink_without_writing_through_it(run, tmp_path):
    victim = tmp_path / "victim.txt"
    victim.write_text("keep me", encoding="utf-8")
    run.write()
    run.report.symlink_to(victim)
    assert fc.build(run.path) == []
    assert victim.read_text(encoding="utf-8") == "keep me"
    assert not run.report.is_symlink() and run.report.read_text(
        encoding="utf-8"
    ).startswith("# Test report")


def test_failed_build_removes_a_report_symlink_but_not_its_target(run, tmp_path):
    victim = tmp_path / "victim.txt"
    victim.write_text("keep me", encoding="utf-8")
    run.run["run"]["sessions"][0]["id"] = 5
    run.write()
    run.report.symlink_to(victim)
    assert any(issue.level == "error" for issue in fc.build(run.path))
    assert (
        victim.read_text(encoding="utf-8") == "keep me" and not run.report.is_symlink()
    )


def test_report_permissions_follow_the_umask(run):
    old = os.umask(0o022)
    try:
        run.write()
        assert fc.build(run.path) == []
    finally:
        os.umask(old)
    assert run.report.stat().st_mode & 0o777 == 0o644


@pytest.mark.parametrize("target", ["findings.json", f"sessions/{BUYER}.json"])
def test_huge_integer_is_reported_even_without_pythons_digit_limit(
    run, target, capsys, monkeypatch
):
    import sys

    if not hasattr(sys, "set_int_max_str_digits"):
        pytest.skip("Python 3.10 has no digit limit to turn off.")
    monkeypatch.setattr(sys, "set_int_max_str_digits", sys.set_int_max_str_digits)
    old = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(0)
    try:
        run.write()
        (run.path / target).write_text('{"x": ' + "1" * 5000 + "}", encoding="utf-8")
        assert fc.main(["build", str(run.path)]) == 1
    finally:
        sys.set_int_max_str_digits(old)
    assert "error FC-0" in capsys.readouterr().out
