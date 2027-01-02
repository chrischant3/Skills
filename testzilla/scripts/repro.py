#!/usr/bin/env python3
"""Run a test run's reproduction scripts, and keep logins out of its files.

Usage:
    repro.py run <run-dir> [<id> ...]
    repro.py scrub <run-dir>

`run` runs each script in repro/ twice. It writes both runs to repro/<id>.log and, when the defect
was seen, one of them to evidence/test-lead/<id>.txt. Only a script that reached a verdict counts.

`scrub` replaces every token and password in the run folder with the name of its environment
variable, and hides anything else that looks like a login. It never changes the scripts in repro/,
because they have to go on working. It lists any that hold one of those values instead.

Both read TESTZILLA_URL, and every variable that starts with TESTZILLA_TOKEN or TESTZILLA_PASSWORD.
"""

import argparse
import codecs
import os
import subprocess
import sys
from pathlib import Path

import api_repro
from api_repro import logins, mask, mask_known

# That rule is for the scripts this runs, not for this one.
api_repro.only_a_verdict_counts(False)

HELPER = "api_repro.py"
RUNS = 2
TIMEOUT_SECONDS = 120
SHORTEST_LOGIN = 6


def run_once(script: Path) -> tuple[str, str | None, str]:
    """One run of a script: everything it printed, and its verdict if it reached one."""
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("TESTZILLA_REQUEST_COUNT", None)  # That limits a session, not the proof.
    try:
        done = subprocess.run(
            [sys.executable, script.name],
            cwd=script.parent,
            env=env,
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
    proof = [(out, what) for out, verdict, what in tries if verdict == "seen"]
    if proof:
        evidence.parent.mkdir(parents=True, exist_ok=True)
        evidence.write_text(proof[0][0], encoding="utf-8")
    seen = f"seen in {len(proof)} of {RUNS} runs"
    if any(verdict is None for _, verdict, _ in tries):
        why = "the script didn't finish, so it shows nothing."
        if proof:
            why = (
                f"{seen}, but the other didn't finish. "
                "If the defect stops the API, restart it and run this again."
            )
        return f"{name} broken: {why} Read repro/{name}.log"
    result = {0: "not seen", RUNS: "confirmed"}.get(len(proof), "intermittent")
    return f"{name} {result}: {seen}. {proof[0][1] if proof else tries[0][2]}"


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


def scrub_file(path: Path, change: bool) -> bool:
    """Say whether a file has a login in it, and take it out if `change` is true."""
    before = path.read_bytes()
    encoding, errors = "utf-8", "surrogateescape"  # Keeps every byte it can't read.
    for mark, name in (
        (codecs.BOM_UTF16_LE, "utf-16-le"),
        (codecs.BOM_UTF16_BE, "utf-16-be"),
    ):
        if before.startswith(mark) and len(before) % 2 == 0:
            encoding, errors = name, "surrogatepass"
    # A script may send a wrong password on purpose, so look only for the real ones in it.
    hide = mask if change else mask_known
    after = hide(before.decode(encoding, errors)).encode(encoding, errors)
    if change and after != before:
        path.write_bytes(after)
    return after != before


def scrub(run_dir: Path) -> int:
    known = logins()
    if any(len(value) < SHORTEST_LOGIN for value in known.values()):
        print(
            "Nothing checked: a login this short also matches ordinary words, so check by hand",
            file=sys.stderr,
        )
        return 2
    changed, scripts, badly_named = [], [], []
    for folder, _, files in os.walk(run_dir):
        for path in (Path(folder) / name for name in files):
            shown_path = path.relative_to(run_dir).as_posix()
            if mask(shown_path) != shown_path:
                badly_named.append(mask(shown_path))
            if (
                path.is_symlink()
                or not path.is_file()
                or shown_path == f"repro/{HELPER}"
            ):
                continue
            is_proof = path.suffix == ".py" and path.parent == run_dir / "repro"
            if scrub_file(path, change=not is_proof):
                (scripts if is_proof else changed).append(mask(shown_path))
    for name in sorted(changed):
        print(f"Removed a login from {name}")
    for name in sorted(scripts):
        print(
            f"Not changed: {name} has the value of a login in it. If that is the login, read it "
            "with secret() and run the script again. If it's only the same word, leave it",
            file=sys.stderr,
        )
    for name in sorted(badly_named):
        print(f"A file name has a login in it, so rename it: {name}", file=sys.stderr)
    if not known:
        print(
            "Only looked for things that look like a login, because no TESTZILLA_TOKEN or "
            "TESTZILLA_PASSWORD is set. If the API needs one, set it and run this again",
            file=sys.stderr,
        )
        return 2
    if not changed and not scripts and not badly_named:
        print("No login found in any file.")
    return 1 if scripts or badly_named else 0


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
