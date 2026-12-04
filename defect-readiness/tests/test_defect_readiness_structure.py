"""Structure checks for the defect-readiness skill. They need no model and no network."""

import re
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
SKILL = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")


def frontmatter(text: str) -> str:
    """The settings block at the top of a Markdown file, without its fences."""
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert match, "file must start with a settings block between --- lines"
    return match[1]


def section(heading: str) -> str:
    """The body of one second-level section of SKILL.md."""
    match = re.search(
        rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", SKILL, re.M | re.S
    )
    assert match, f"SKILL.md has no section called {heading!r}"
    return match[1]


def step(number: int) -> str:
    """The body of one numbered step in The Process."""
    match = re.search(
        rf"^### {number}\. .*?\n(.*?)(?=^### |\Z)", section("The Process"), re.M | re.S
    )
    assert match, f"The Process has no step {number}"
    return match[1]


def test_description_says_to_check_a_draft_before_filing_it():
    front = " ".join(frontmatter(SKILL).split())
    assert "Before you file a new bug or defect you've drafted" in front
    assert len(front) < 1024


def test_a_draft_ends_with_before_filing_and_is_ready_only_at_high():
    draft = step(5)
    assert "**Before filing**" in draft
    assert "run this check again" in draft
    assert "ready to file when the confidence is High" in draft
    assert "only if the user says so" in draft


def test_the_read_only_rule_leaves_filing_a_checked_draft_to_the_agent():
    assert "Checking a draft isn't creating a ticket" in section("Rules")
