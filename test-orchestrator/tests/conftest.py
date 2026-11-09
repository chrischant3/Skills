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
                "steps": ["Open checkout in two tabs", "Edit the address in tab 1", "Submit in tab 2"],
                "expected": "The edited address is used",
                "actual": "The order uses the old address",
                "evidence": [{"type": "screenshot", "path": f"evidence/{SESSION_ID}/F1.png"}],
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
