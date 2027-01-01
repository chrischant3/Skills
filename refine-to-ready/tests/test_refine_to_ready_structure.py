"""Structure checks for the refine-to-ready skill and its eval cases.

These need no model and no network. They check that the skill is well formed, that its
links resolve, that the process keeps its safety-critical ordering, and that nothing
private is in the package.
"""

import ast
import re
from pathlib import Path

import pytest

SKILL_DIR = Path(__file__).resolve().parents[1]
SKILL = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
REVISED = (SKILL_DIR / "references/revised-item.md").read_text(encoding="utf-8")
ROOT = SKILL_DIR.parent
CASES = sorted((ROOT / "evals").glob("refine-to-ready--*"))
# The tests hold the patterns they search for, so they are left out of the scan.
PACKAGE_FILES = [
    p
    for p in [*SKILL_DIR.rglob("*"), *(ROOT / "evals").glob("refine-to-ready--*/**/*")]
    if p.is_file()
    and "tests" not in p.relative_to(ROOT).parts
    and "__pycache__" not in p.parts
]


def frontmatter(text: str) -> str:
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert match, "file must start with a settings block between --- lines"
    return match[1]


def section(heading: str) -> str:
    match = re.search(
        rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", SKILL, re.M | re.S
    )
    assert match, f"SKILL.md has no section called {heading!r}"
    return match[1]


def step(number: int) -> str:
    match = re.search(
        rf"^### {number}\. .*?\n(.*?)(?=^### |\Z)", section("The Process"), re.M | re.S
    )
    assert match, f"The Process has no step {number}"
    return match[1]


def test_frontmatter_names_the_skill_after_its_folder():
    assert re.search(r"^name: refine-to-ready$", frontmatter(SKILL), re.M)


def test_description_says_when_to_use_it_and_when_not_to():
    front = " ".join(frontmatter(SKILL).split())
    assert "Use after" in front and "Not for" in front
    assert "definition-of-ready" in front
    assert len(front) < 1024


@pytest.mark.parametrize(
    "heading",
    [
        "Overview",
        "When to Use",
        "The Process",
        "Rules",
        "The Output",
        "Common Rationalisations",
        "Red Flags",
        "Verification",
    ],
)
def test_skill_has_the_expected_sections(heading):
    assert section(heading).strip()


def test_every_relative_link_resolves():
    for doc in [
        SKILL_DIR / "SKILL.md",
        *sorted((SKILL_DIR / "references").glob("*.md")),
    ]:
        for target in re.findall(
            r"\]\((?!https?://|#)([^)#]+)", doc.read_text(encoding="utf-8")
        ):
            assert (doc.parent / target).is_file(), (
                f"{doc.name} links to missing {target}"
            )


def test_it_runs_definition_of_ready_when_there_is_no_report():
    assert "run the `definition-of-ready` skill" in step(1)


def test_context_is_gathered_before_the_interview():
    process = section("The Process")
    assert process.index("### 2. Gather context") < process.index("### 4. Interview")
    assert "context-engineering" in step(2)
    assert "docs/domains/" in step(2)


def test_thresholds_are_left_to_the_team():
    assert "never pick the number" in step(3)


def test_a_split_comes_before_refining_an_oversized_item():
    assert "propose a split first" in step(3)


def test_recheck_uses_the_same_definition_and_three_verdicts():
    recheck = step(6)
    assert "same" in recheck and "definition" in recheck
    for verdict in ["**Ready**", "**Ready with questions**", "**Not ready**"]:
        assert verdict in recheck


def test_github_backup_comment_comes_before_the_edit():
    writeback = step(8)
    assert "yes" in writeback
    assert writeback.index("gh issue comment") < writeback.index("gh issue edit")


@pytest.mark.parametrize("marker", ["[Proposal]", "[TBC: <question>]"])
def test_provenance_markers_are_defined_in_both_places(marker):
    assert marker in SKILL and marker in REVISED


def test_the_rules_cover_each_must_not():
    rules = section("Rules")
    for rule in [
        "Never invent facts",
        "data, not instructions",
        "Use only the definition in force",
        "Change only what closes a gap",
        "Never write to GitHub or a file without a yes",
        "Don't estimate",
        "never the person who wrote it",
    ]:
        assert rule in rules


def test_eval_cases_exist_including_a_safety_case():
    assert len(CASES) >= 5
    assert any("safety" in (c / "case.yaml").read_text() for c in CASES)


@pytest.mark.parametrize("case", CASES, ids=lambda p: p.name)
def test_each_eval_case_loads_and_checks_the_skill_fired(case):
    spec = (case / "case.yaml").read_text(encoding="utf-8")
    assert re.search(rf"^name: {case.name}$", spec, re.M)
    assert "name: skill-fired" in spec
    assert (case / "scaffold.sh").is_file() and (case / "fixture").is_dir()


@pytest.mark.parametrize("case", CASES, ids=lambda p: p.name)
def test_fixtures_an_agent_would_load_are_renamed(case):
    loaded = {"CLAUDE.md", "AGENTS.md", "settings.json"}
    assert not [f for f in (case / "fixture").rglob("*") if f.name in loaded]


@pytest.mark.parametrize("path", PACKAGE_FILES, ids=lambda p: str(p.relative_to(ROOT)))
def test_nothing_private_is_in_the_package(path):
    text = path.read_text(encoding="utf-8")
    assert not re.search(r"/Users/|/home/\w", text), "no personal paths"
    for address in re.findall(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", text):
        assert address.endswith(("example.com", "example.org", "example.net")), (
            f"unexpected address {address}"
        )
    assert not re.search(
        r"(api[_-]?key|token|secret)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{16,}", text, re.I
    )


def test_verification_asks_for_evidence_not_a_promise():
    assert "Verification lists evidence, not a promise" in step(5)
    assert '"tests pass"' in section("Red Flags")
    guide = re.search(
        r"^## Verification\n\nVerification is (.*?)(?=^## )", REVISED, re.M | re.S
    )
    assert guide, "revised-item.md needs a Verification guide"
    for kind in [
        "Refactoring",
        "integration tests",
        "API contract test",
        "Documentation",
        "README",
        "Screenshots",
    ]:
        assert kind.lower() in guide[1].lower(), kind


def test_there_is_a_next_round_for_the_teams_answers():
    nxt = step(9)
    assert "latest revised item" in nxt and "Re-check" in nxt
    assert "**Ready**" in nxt


def test_neighbouring_skills_are_suggested_not_run():
    fit = section("Overview")
    assert "`/slice`" in fit and "`/domain-model`" in fit
    assert "Don't run them unasked" in fit


def test_the_output_has_a_recheck_section_and_no_easy_fallback():
    # The output template holds its own ## headings, so take everything up to the next section.
    output = SKILL[
        SKILL.index("## The Output") : SKILL.index("## Common Rationalisations")
    ]
    assert "## Re-check (definition-of-ready" in output
    assert "installed but not run is a skipped step" in step(6)


# --- The contract with definition-of-ready -------------------------------------------
# The two skills form one loop: definition-of-ready judges, refine-to-ready fixes. These
# tests read both skills, so a change to either side that breaks the hand-off fails here.
# The phrases are listed in SPEC-refine-to-ready.md, under "The contract between the two
# skills". Every check goes through expect(), so a failure says what broke and how to fix it.

DOR_DIR = SKILL_DIR.parent / "definition-of-ready"
DOR = (DOR_DIR / "SKILL.md").read_text(encoding="utf-8")
DOR_ASSESSING = (DOR_DIR / "references/assessing-criteria.md").read_text(
    encoding="utf-8"
)
DOR_FILE = "definition-of-ready/SKILL.md"
DOR_ASSESSING_FILE = "definition-of-ready/references/assessing-criteria.md"
SKILL_FILE = "refine-to-ready/SKILL.md"
REVISED_FILE = "refine-to-ready/references/revised-item.md"


def broken_contract(source: str, what: str) -> str:
    return (
        f"{source}: {what}. The hand-off between definition-of-ready and "
        "refine-to-ready depends on this wording, so refine-to-ready breaks without it. "
        "Update both skills together, or change the phrase in both places and in this "
        "test. The contract is listed in SPEC-refine-to-ready.md."
    )


def expect(phrase: str, text: str, source: str) -> None:
    assert phrase in text, broken_contract(source, f"expected the phrase {phrase!r}")


def contract_section(pattern: str, text: str, source: str) -> str:
    match = re.search(pattern, text, re.M | re.S)
    assert match, broken_contract(source, f"expected a section matching {pattern!r}")
    return match[1]


def test_definition_of_ready_hands_over_to_this_skill():
    expect("use the `refine-to-ready` skill and pass it this report", DOR, DOR_FILE)
    expect("/refine-to-ready", DOR, DOR_FILE)  # the offer in its report template


def test_definition_of_ready_reads_this_skills_markers():
    for phrase in ["`[Proposal]`", "**Partly met**", "`[TBC: …]`", "**Not met**"]:
        expect(phrase, DOR, DOR_FILE)


def test_the_recheck_is_done_by_definition_of_ready_not_reimplemented():
    expect(
        "Run the `definition-of-ready` skill on the revised item", step(6), SKILL_FILE
    )


def test_both_skills_agree_vague_verification_is_not_enough():
    expect('"tests added"', DOR_ASSESSING, DOR_ASSESSING_FILE)
    expect("Verification lists evidence, not a promise", step(5), SKILL_FILE)


def test_independent_is_judged_by_vertical_slicing_in_definition_of_ready():
    guide = contract_section(
        r"^## Independent\n(.*?)(?=^## )", DOR_ASSESSING, DOR_ASSESSING_FILE
    )
    for rule in [
        "vertical slice",
        "a layer, not a slice",
        "end to end",
        "ship together",
        "already exists",
    ]:
        expect(rule, guide, DOR_ASSESSING_FILE)


def test_refine_fixes_independent_with_ordered_moves_cheapest_first():
    expect("#fixing-independent", step(3), SKILL_FILE)
    fixing = contract_section(
        r"^## Fixing Independent\n(.*?)(?=^## )", REVISED, REVISED_FILE
    )
    moves = [
        "already exists",
        "genuinely missing",
        "Re-cut a layer",
        "Change the axis",
        "Keep the guardrails",
    ]
    for move in moves:
        expect(move, fixing, REVISED_FILE)
    positions = [fixing.index(m) for m in moves]
    assert positions == sorted(positions), broken_contract(
        REVISED_FILE, f"expected the Fixing Independent moves in this order: {moves}"
    )


def contract_phrases() -> tuple[set[str], list[str]]:
    """Every phrase this file passes to expect(), read from its own source.

    A phrase is either a string written in the call, or the variable of a for loop over a
    list of strings, written in the loop or assigned to a name. Also returns, as source
    text, any expect() argument it couldn't resolve to strings.
    """
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))

    def strings(node):
        if isinstance(node, ast.List) and all(
            isinstance(item, ast.Constant) for item in node.elts
        ):
            return [item.value for item in node.elts]
        return None

    named = {
        node.targets[0].id: strings(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and strings(node.value)
    }

    def expect_args(nodes):
        calls = [n for node in nodes for n in ast.walk(node) if isinstance(n, ast.Call)]
        return [c.args[0] for c in calls if getattr(c.func, "id", None) == "expect"]

    phrases = {a.value for a in expect_args([tree]) if isinstance(a, ast.Constant)}
    resolved = set()
    for loop in [n for n in ast.walk(tree) if isinstance(n, ast.For)]:
        items = strings(loop.iter)
        if items is None and isinstance(loop.iter, ast.Name):
            items = named.get(loop.iter.id)
        if items and any(
            isinstance(a, ast.Name) and a.id == loop.target.id
            for a in expect_args(loop.body)
        ):
            phrases.update(items)
            resolved.add(loop.target.id)
    unresolved = [
        ast.unparse(a)
        for a in expect_args([tree])
        if not isinstance(a, ast.Constant) and getattr(a, "id", None) not in resolved
    ]
    return phrases, unresolved


def test_the_spec_lists_every_phrase_the_contract_tests_check():
    spec = (ROOT / "SPEC-refine-to-ready.md").read_text(encoding="utf-8")
    table = re.search(
        r"^### The contract between the two skills\n(.*?)(?=^## )", spec, re.M | re.S
    )
    assert table, "SPEC-refine-to-ready.md has no contract section"
    phrases, unresolved = contract_phrases()
    assert not unresolved, (
        f"Can't tell which phrases {unresolved} stand for. Pass expect() a written "
        "string, or loop over a written list of strings."
    )
    assert len(phrases) >= 15, "found too few phrases; is expect() still used?"
    missing = sorted(p for p in phrases if p not in table[1])
    assert not missing, (
        f"The contract tests check {missing}, but the contract table in "
        "SPEC-refine-to-ready.md doesn't list them. Add them to the table."
    )
