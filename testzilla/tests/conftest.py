"""Shared test setup: makes the scripts importable and builds valid fixtures to break."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "orchestrator" / "scripts"))

SESSION_ID = "impatient-repeat-buyer-1"


@pytest.fixture
def session():
    """A valid session findings file with one finding of each kind."""
    return {
        "session": {"id": SESSION_ID, "stopped_because": "time-box"},
        "findings": [
            {
                "id": f"{SESSION_ID}-F1",
                "kind": "defect",
                "title": "Saved address lost when switching tabs",
                "where": "/checkout/address",
                "steps": [
                    "Open checkout in two tabs",
                    "Edit the address in tab 1",
                    "Submit in tab 2",
                ],
                "expected": "The edited address is used",
                "actual": "The order uses the old address",
                "evidence": [
                    {"type": "screenshot", "path": f"evidence/{SESSION_ID}/F1.png"}
                ],
            },
            {
                "id": f"{SESSION_ID}-F2",
                "kind": "observation",
                "title": "Order confirmation is easy to miss",
                "experienced": "The confirmation appears below the fold",
                "persona_impact": "A buyer in a hurry may order twice",
            },
            {
                "id": f"{SESSION_ID}-F3",
                "kind": "requirement-issue",
                "title": "No limit stated for saved addresses",
                "issue_type": "ambiguity",
                "quote": "Users can save multiple addresses",
                "locator": "L14",
            },
        ],
        "coverage": ["checkout", "saved addresses"],
        "notes": "Could not reach payment.",
    }


BUYER = "impatient-repeat-buyer-1"
TESTER = "technical-tester-1"


class RunFixture:
    """A valid run directory on disk. Tests change `run` or `sessions`, then call `write()`."""

    def __init__(self, path: Path):
        self.path = path
        self.run = _valid_run()
        self.sessions = _valid_sessions()
        for name in _RUN_FILES:
            self.add_file(name)
        self.add_file(".gitignore", "*\n")
        self.write()

    def add_file(self, name: str, text: str = "x") -> Path:
        target = self.path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target

    def write(self) -> Path:
        """Write findings.json and the session files, replacing what was there."""
        import json
        import shutil

        shutil.rmtree(self.path / "sessions", ignore_errors=True)
        for session_id, data in self.sessions.items():
            self.add_file(f"sessions/{session_id}.json", json.dumps(data))
        self.add_file("findings.json", json.dumps(self.run))
        return self.path

    @property
    def report(self) -> Path:
        return self.path / "report.md"


@pytest.fixture
def run(tmp_path):
    """A valid exploratory run: two sessions, and one record in each category that applies."""
    return RunFixture(tmp_path / "2026-11-09-shop-staging")


_RUN_FILES = [
    f"evidence/{BUYER}/F1.png",
    f"evidence/{TESTER}/F1.txt",
    f"evidence/{TESTER}/F2.txt",
    "evidence/test-lead/D-01.png",
    "evidence/test-lead/X-01.png",
    "repro/D-01.spec.ts",
    "repro/D-01.log",
]


def _valid_sessions() -> dict:
    return {
        BUYER: {
            "session": {"id": BUYER, "stopped_because": "time-box"},
            "findings": [
                {
                    "id": f"{BUYER}-F1",
                    "kind": "defect",
                    "title": "Saved address lost when switching tabs",
                    "where": "/checkout/address",
                    "steps": [
                        "Open checkout in two tabs",
                        "Edit the address in tab 1",
                        "Submit in tab 2",
                    ],
                    "expected": "The edited address is used",
                    "actual": "The order uses the old address",
                    "evidence": [
                        {"type": "screenshot", "path": f"evidence/{BUYER}/F1.png"}
                    ],
                },
                {
                    "id": f"{BUYER}-F2",
                    "kind": "observation",
                    "title": "Order confirmation is easy to miss",
                    "where": "/checkout/done",
                    "experienced": "The confirmation appears below the fold",
                    "persona_impact": "A buyer in a hurry may order twice",
                },
            ],
            "coverage": ["checkout", "saved addresses"],
            "notes": "Could not reach payment.",
        },
        TESTER: {
            "session": {"id": TESTER, "stopped_because": "charter-complete"},
            "findings": [
                {
                    "id": f"{TESTER}-F1",
                    "kind": "defect",
                    "title": "Basket total wrong after removing an item",
                    "where": "/basket",
                    "steps": ["Add two items", "Remove one"],
                    "expected": "Total drops by the item's price",
                    "actual": "Total is unchanged",
                    "evidence": [
                        {"type": "response", "path": f"evidence/{TESTER}/F1.txt"}
                    ],
                },
                {
                    "id": f"{TESTER}-F2",
                    "kind": "defect",
                    "title": "Discount code rejected",
                    "where": "/basket",
                    "steps": ["Apply SAVE10 to a sale item"],
                    "expected": "Ten percent off",
                    "actual": "Code refused",
                    "evidence": [
                        {"type": "response", "path": f"evidence/{TESTER}/F2.txt"}
                    ],
                },
            ],
            "coverage": ["basket", "discount codes"],
        },
    }


def _valid_run() -> dict:
    return {
        "run": {
            "id": "2026-11-09-shop-staging",
            "date": "2026-11-09",
            "mode": "exploratory",
            "target": {"type": "browser", "ref": "https://shop.staging.example"},
            "context": "Online shop; checkout was rebuilt last sprint.",
            "isolated": True,
            "inputs": {"requirements_analysis": None, "requirement_source": None},
            "test_lead": {"model": "claude-opus-5-5"},
            "sessions": [
                {
                    "id": BUYER,
                    "persona": "impatient-repeat-buyer",
                    "charter": "Buy a previously bought item using saved details.",
                    "time_box_minutes": 20,
                    "model": "claude-sonnet-5-5",
                    "status": "completed",
                    "total_tokens": 84852,
                    "duration_ms": 1203000,
                },
                {
                    "id": TESTER,
                    "persona": "technical-tester",
                    "charter": "Probe basket arithmetic and discount codes.",
                    "time_box_minutes": 20,
                    "model": "claude-sonnet-5-5",
                    "status": "completed",
                },
            ],
        },
        "defects": [
            {
                "id": "D-01",
                "title": "Edited address ignored when the order is submitted from a second tab",
                "severity": "high",
                "description": "An address edited in one tab is not used by an order placed from another.",
                "found_by": [f"{BUYER}-F1"],
                "where": "/checkout/address",
                "steps": [
                    "Open checkout in two tabs",
                    "Edit the address in tab 1",
                    "Submit in tab 2",
                ],
                "expected": "The edited address is used",
                "actual": "The order uses the old address",
                "evidence": [
                    {"type": "screenshot", "path": "evidence/test-lead/D-01.png"}
                ],
                "verification": {
                    "attempts": 2,
                    "notes": "Reproduced on the second attempt.",
                },
                "repro": {
                    "kind": "browser",
                    "path": "repro/D-01.spec.ts",
                    "run_log": "repro/D-01.log",
                },
            }
        ],
        "observations": [
            {
                "id": "O-01",
                "title": "Order confirmation is easy to miss",
                "found_by": [f"{BUYER}-F2"],
                "where": "/checkout/done",
                "experienced": "The confirmation appears below the fold",
                "why_it_matters": "A buyer in a hurry may order twice",
            }
        ],
        "requirements_findings": [],
        "unconfirmed": [
            {
                "id": "U-01",
                "title": "Basket total wrong after removing an item",
                "found_by": [f"{TESTER}-F1"],
                "tried": [
                    "Repeated the steps three times; the total updated each time"
                ],
            }
        ],
        "rejected": [
            {
                "id": "X-01",
                "title": "Discount code rejected",
                "found_by": [f"{TESTER}-F2"],
                "reason": "The code applies to full-price items only, as the page states.",
                "basis": [
                    {"type": "screenshot", "path": "evidence/test-lead/X-01.png"}
                ],
            }
        ],
    }
