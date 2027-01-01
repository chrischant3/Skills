# Spec: install the skills from a local clone

## Objective

Today the README says to copy each skill's folder into `~/.claude/skills` by hand. That's 9 copies, they go stale when the repo changes, and agents other than Claude Code are left out. Add `scripts/install-local.sh`, which links every skill in a clone into the places agents look, and keeps those links in step with the repo each time it runs.

Inspired by `scripts/install-local.sh` in testobsessed/exploratory-testing-skills (MIT), credited in a comment.

Users: anyone who clones this repo to use the skills, on macOS or Linux.

## Decisions (agreed 2026-12-04)

1. **Symlink, don't copy.** A `git pull` updates every installed skill. The clone has to stay where it is.
2. **Two destinations.** `~/.claude/skills` (Claude Code) and `~/.agents/skills` (Codex and other agents), since the skills are model-agnostic. `CLAUDE_SKILLS_DIR` and `AGENTS_SKILLS_DIR` override them. If both are the same folder, install once.
3. **Repoint an old symlink, but ask first.** When a skill's name is already a symlink pointing somewhere else (such as an older clone), report it and ask `Repoint? [y/N]`. Anything but `y` leaves it. A real file or folder with that name is never touched.
4. **The pr-reviewer agent too.** Each `agents/*.md` is linked into `~/.claude/agents` (`CLAUDE_AGENTS_DIR` overrides). Claude only.

## Behaviour

- A skill is a top-level folder with a `SKILL.md`. Nothing else is linked.
- Each run prints one line per item: `installed`, `unchanged`, `repointed`, `conflict` (left alone, on stderr), `removed` or `preserved`.
- The script records the links it made in a manifest file in each destination. On the next run, a link it made for a skill that's no longer in the repo is removed, but only if it's still a symlink to the same place; otherwise it's `preserved`.
- It never deletes a real file or folder, and it writes nowhere outside the destination folders.
- POSIX `sh`, no dependencies beyond coreutils and `awk`.

## Project structure

```
scripts/install-local.sh                 → the script
scripts/tests/test_install_local.py      → tests, run the script against temporary folders
README.md                                → install instructions point at the script
```

## Commands

```
Tests: python -m pytest scripts -q
Lint:  ruff check . && ruff format --check .
Run:   scripts/install-local.sh
```

## Testing strategy

pytest runs the real script with the destinations set to temporary folders, and asserts on what ends up there and what it prints:

- a fresh install links every skill into both folders, and the agent into the agents folder;
- a second run reports everything `unchanged`;
- a real folder with a skill's name is left alone and reported as a conflict;
- a symlink pointing elsewhere is repointed after `y`, and left after `n` or no answer;
- a skill that has left the repo has its link removed, unless the link was changed since;
- the same folder for both destinations installs once.

## Boundaries

- **Always:** ask before repointing; leave real files and folders alone.
- **Never:** delete anything the script didn't create; write outside the destination folders.

## Success criteria

- The tests pass in CI on Linux, and the script runs on macOS.
- Implementation (script and README) is under 200 lines.
