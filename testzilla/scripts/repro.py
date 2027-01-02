#!/usr/bin/env python3
"""Run a test run's reproduction scripts, and keep access tokens out of its files.

Usage:
    repro.py run <run-dir> [<id> ...]
    repro.py scrub <run-dir>

`run` runs each script in repro/ twice. It writes both runs to repro/<id>.log and, when the defect
was seen, one of them to evidence/test-lead/<id>.txt. Only a script that reached a verdict counts.

`scrub` replaces every token in the run folder with the name of its environment variable.

Both read TESTZILLA_URL, TESTZILLA_TOKEN, TESTZILLA_TOKEN_2 and so on from the environment.
"""

import argparse
import atexit
import os
import subprocess
import sys
from pathlib import Path

from api_repro import exit_2_without_a_verdict, mask, token_forms

# That rule is for the scripts this runs, not for this one.
atexit.unregister(exit_2_without_a_verdict)

HELPER = "api_repro.py"
RUNS = 2
TIMEOUT_SECONDS = 120
SHORTEST_TOKEN = 6


def run_once(script: Path) -> tuple[str, str | None, str]:
    """One run of a script: everything it printed, and its verdict if it reached one."""
    try:
        done = subprocess.run(
            [sys.executable, script.name],
            cwd=script.parent,
            env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return f"Stopped after {TIMEOUT_SECONDS} seconds\n", None, ""
    output = mask(f"{done.stdout}{done.stderr}exit code {done.returncode}\n")
    last = (mask(done.stdout).splitlines() or [""])[-1]
    for code, start in ((1, "DEFECT PRESENT: "), (0, "DEFECT NOT SEEN: ")):
        if done.returncode == code and last.startswith(start):
            return output, "seen" if code else "not seen", last.removeprefix(start)
    return output, None, ""


def run_script(run_dir: Path, script: Path) -> str:
    """Run one script, save its log and evidence, and say in one line what it showed."""
    name = script.stem
    tries = [run_once(script) for _ in range(RUNS)]
    log = "\n".join(f"Run {n}\n{out}" for n, (out, _, _) in enumerate(tries, start=1))
    script.with_suffix(".log").write_text(log, encoding="utf-8")
    evidence = run_dir / "evidence" / "test-lead" / f"{name}.txt"
    evidence.unlink(missing_ok=True)
    if any(verdict is None for _, verdict, _ in tries):
        return f"{name} broken: the script didn't finish, so it shows nothing. Read repro/{name}.log"
    proof = [(out, what) for out, verdict, what in tries if verdict == "seen"]
    if proof:
        evidence.parent.mkdir(parents=True, exist_ok=True)
        evidence.write_text(proof[0][0], encoding="utf-8")
    result = {0: "not seen", RUNS: "confirmed"}.get(len(proof), "intermittent")
    what = proof[0][1] if proof else tries[0][2]
    return f"{name} {result}: seen in {len(proof)} of {RUNS} runs. {what}"


def run(run_dir: Path, names: list[str]) -> int:
    found = sorted(p for p in (run_dir / "repro").glob("*.py") if p.name != HELPER)
    scripts = [p for p in found if not names or p.stem in names]
    missing = set(names) - {p.stem for p in scripts}
    if missing or not scripts:
        what = ", ".join(sorted(missing)) or "no scripts"
        print(f"Nothing ran: {what} in {run_dir / 'repro'}", file=sys.stderr)
        return 2
    for script in scripts:  # One at a time, because they share the target's data.
        print(run_script(run_dir, script), flush=True)
    return 0


def scrub(run_dir: Path) -> int:
    forms = [(form.encode(), shown.encode()) for form, shown in token_forms()]
    if not forms:
        print("Nothing checked: set TESTZILLA_TOKEN to the token used", file=sys.stderr)
        return 2
    if min(len(form) for form, _ in forms) < SHORTEST_TOKEN:
        print(
            "Nothing checked: a token this short also matches ordinary words, so check by hand",
            file=sys.stderr,
        )
        return 2
    changed, badly_named = [], []
    for folder, _, files in os.walk(run_dir):
        for path in (Path(folder) / name for name in files):
            shown_path = path.relative_to(run_dir).as_posix()
            if mask(shown_path) != shown_path:
                badly_named.append(mask(shown_path))
            if path.is_symlink() or not path.is_file():
                continue
            before = after = path.read_bytes()
            for form, shown in forms:
                after = after.replace(form, shown)
            if after != before:
                path.write_bytes(after)
                changed.append(mask(shown_path))
    for name in sorted(changed):
        print(f"Removed a token from {name}")
    for name in sorted(badly_named):
        print(f"A file name has a token in it, so rename it: {name}", file=sys.stderr)
    if not changed and not badly_named:
        print("No token found in any file.")
    return 1 if badly_named else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "scrub"):
        commands.add_parser(name).add_argument("run_dir", type=Path)
    commands.choices["run"].add_argument("ids", nargs="*")
    options = parser.parse_args(argv)
    if not options.run_dir.is_dir():
        print(f"{options.run_dir} isn't a folder", file=sys.stderr)
        return 2
    if options.command == "run":
        return run(options.run_dir, options.ids)
    return scrub(options.run_dir)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
