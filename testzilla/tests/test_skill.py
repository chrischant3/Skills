"""The skill, its session brief, its personas and its scripts agree with each other."""

import re
from pathlib import Path

from repro import HELPER, api_repro

ROOT = Path(__file__).resolve().parent.parent
SKILL = (ROOT / "SKILL.md").read_text(encoding="utf-8")
BRIEF = (ROOT / "references/session-brief.md").read_text(encoding="utf-8")


def frontmatter(text):
    return re.match(r"---\n(.*?)\n---\n", text, re.S)[1]


def test_the_description_fits_and_says_when_to_load_it_and_when_not_to():
    front = " ".join(frontmatter(SKILL).split())
    assert front.startswith("name: testzilla description: >- Load this skill")
    assert "Not for" in front and len(front) < 1024


def test_every_link_and_every_file_it_names_exists():
    named = re.findall(r"\]\((?!https?://)([^)#]+)\)", SKILL)
    named += re.findall(r"<skill>/([\w./-]+\.(?:py|md))", SKILL + BRIEF)
    assert len(named) >= 8
    for name in named:
        assert (ROOT / name).exists(), f"{name} isn't there"


def test_each_session_is_named_after_its_persona():
    rows = re.findall(
        r"^\| `([\w-]+)-1` \| `<skill>/personas/([\w-]+)\.md` \|$", SKILL, re.M
    )
    assert len(rows) == 2
    for session, persona in rows:
        text = (ROOT / "personas" / f"{persona}.md").read_text(encoding="utf-8")
        assert session == persona
        assert re.search(rf"^name: {persona}$", frontmatter(text), re.M)
    assert len(rows) == len(list((ROOT / "personas").glob("*.md")))


def test_the_plan_and_the_brief_give_the_same_request_limit():
    assert "at most 60 requests from each session" in SKILL
    assert "Send at most 60 requests" in BRIEF
    assert api_repro.SESSION_LIMIT == 60


def test_the_brief_shows_how_to_send_a_request_with_the_script_it_names():
    example = re.search(r"```python\n(.*?)```", BRIEF, re.S)[1]
    compile(example, "the example", "exec")
    for name in re.search(r"from api_repro import (.+)", example)[1].split(", "):
        assert callable(getattr(api_repro, name))
    source = (ROOT / "scripts" / HELPER).read_text(encoding="utf-8")
    for variable in re.findall(r"\b(TESTZILLA_[A-Z]+)\b", SKILL + BRIEF):
        assert variable in source, variable


def test_the_run_folder_is_the_same_everywhere():
    schema = (ROOT / "references/findings-schema.md").read_text(encoding="utf-8")
    for text in (SKILL, schema):
        assert ".testzilla/runs/" in text and "test-reports" not in text
