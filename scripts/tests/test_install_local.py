"""Run scripts/install-local.sh against temporary folders and check what it leaves there."""

import os
import signal
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "install-local.sh"
SKILLS = sorted(p.parent.name for p in REPO.glob("*/SKILL.md"))
AGENTS = sorted(p.name for p in (REPO / "agents").glob("*.md"))


@pytest.fixture
def dests(tmp_path):
    return {
        "CLAUDE_SKILLS_DIR": tmp_path / "claude-skills",
        "AGENTS_SKILLS_DIR": tmp_path / "agents-skills",
        "CLAUDE_AGENTS_DIR": tmp_path / "claude-agents",
    }


def env_for(dests):
    return {**os.environ, **{k: str(v) for k, v in dests.items()}}


def install(dests, answer=""):
    env = env_for(dests)
    return subprocess.run(
        ["sh", str(SCRIPT)],
        input=answer,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )


def links_in(folder):
    return {p.name: Path(os.readlink(p)) for p in folder.iterdir() if p.is_symlink()}


def test_a_fresh_install_links_every_skill_and_agent(dests):
    assert SKILLS and AGENTS

    install(dests)

    for key in ("CLAUDE_SKILLS_DIR", "AGENTS_SKILLS_DIR"):
        assert links_in(dests[key]) == {name: REPO / name for name in SKILLS}
    assert links_in(dests["CLAUDE_AGENTS_DIR"]) == {
        name: REPO / "agents" / name for name in AGENTS
    }


def test_only_folders_with_a_skill_md_are_linked(dests):
    install(dests)

    for name in ("docs", "evals", "scripts", "agents"):
        assert not (dests["CLAUDE_SKILLS_DIR"] / name).exists()


def test_a_second_run_changes_nothing(dests):
    install(dests)
    out = install(dests).stdout

    assert "installed" not in out
    assert out.count("unchanged") == 2 * len(SKILLS) + len(AGENTS)


def test_a_real_folder_with_a_skills_name_is_left_alone(dests):
    mine = dests["CLAUDE_SKILLS_DIR"] / SKILLS[0]
    mine.mkdir(parents=True)
    (mine / "SKILL.md").write_text("my own version")

    result = install(dests, answer="y\n" * 10)

    assert not mine.is_symlink()
    assert (mine / "SKILL.md").read_text() == "my own version"
    assert f"conflict   {SKILLS[0]}" in result.stderr


def old_link(dests, tmp_path):
    old = tmp_path / "old-clone" / SKILLS[0]
    old.mkdir(parents=True)
    link = dests["CLAUDE_SKILLS_DIR"] / SKILLS[0]
    link.parent.mkdir(parents=True)
    link.symlink_to(old)
    return link, old


def test_a_symlink_pointing_elsewhere_is_repointed_after_yes(dests, tmp_path):
    link, old = old_link(dests, tmp_path)

    result = install(dests, answer="y\n")

    assert Path(os.readlink(link)) == REPO / SKILLS[0]
    assert str(old) in result.stdout
    assert f"repointed  {SKILLS[0]}" in result.stdout


@pytest.mark.parametrize("answer", ["n\n", ""])
def test_a_symlink_pointing_elsewhere_is_kept_without_a_yes(dests, tmp_path, answer):
    link, old = old_link(dests, tmp_path)

    result = install(dests, answer=answer)

    assert Path(os.readlink(link)) == old
    assert f"conflict   {SKILLS[0]}" in result.stderr


def a_link_to_a_skill_that_left_the_repo(dests, tmp_path, relink=None):
    install(dests)
    folder = dests["CLAUDE_SKILLS_DIR"]
    gone_target = tmp_path / "gone-skill"
    link = folder / "gone"
    link.symlink_to(relink or gone_target)
    manifest = next(folder.glob(".*-links"))
    with manifest.open("a") as f:
        f.write(f"gone\t{gone_target}\n")
    return link


def test_stopping_at_the_prompt_leaves_every_link_in_place(dests, tmp_path):
    install(dests)
    link, _ = old_link_after_install(dests, tmp_path)
    run = subprocess.Popen(
        ["sh", str(SCRIPT)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=env_for(dests),
    )
    seen = b""
    while b"[y/N]" not in seen:
        seen += run.stdout.read(1)
    run.send_signal(signal.SIGINT)
    run.stdin.close()
    run.wait(timeout=10)

    assert set(links_in(dests["CLAUDE_SKILLS_DIR"])) == set(SKILLS)


def old_link_after_install(dests, tmp_path):
    old = tmp_path / "old-clone" / SKILLS[-1]
    old.mkdir(parents=True)
    link = dests["CLAUDE_SKILLS_DIR"] / SKILLS[-1]
    link.unlink()
    link.symlink_to(old)
    return link, old


def test_a_skill_that_left_the_repo_has_its_link_removed(dests, tmp_path):
    link = a_link_to_a_skill_that_left_the_repo(dests, tmp_path)

    result = install(dests)

    assert not link.is_symlink()
    assert "removed    gone" in result.stdout


def test_a_link_changed_since_the_last_run_is_preserved(dests, tmp_path):
    link = a_link_to_a_skill_that_left_the_repo(
        dests, tmp_path, relink=tmp_path / "someone-elses"
    )

    result = install(dests)

    assert link.is_symlink()
    assert "preserved  gone" in result.stderr


def test_the_same_folder_for_both_destinations_installs_once(dests):
    dests["AGENTS_SKILLS_DIR"] = dests["CLAUDE_SKILLS_DIR"]

    out = install(dests).stdout

    assert out.count("installed") == len(SKILLS) + len(AGENTS)
