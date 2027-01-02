"""Reproduction scripts prove a defect, and no access token is left in the run folder."""

import json
import os
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from repro import main

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
TOKEN = "s3cret/token+value=="


class Echo(BaseHTTPRequestHandler):
    """Replies with what it was sent, token included. /flaky alternates, /away redirects."""

    seen: list = []

    def log_message(self, *args):
        pass

    def do_GET(self):
        length = int(self.headers.get("Content-Length") or 0)
        sent = self.rfile.read(length).decode()
        self.seen.append((self.path, self.headers.get("Authorization")))
        body = {"auth": self.headers.get("Authorization"), "sent": sent}
        body["count"] = sum(path == self.path for path, _ in self.seen)
        data = json.dumps(body).encode()
        self.send_response(302 if self.path == "/away" else 200)
        if self.path == "/away":
            self.send_header("Location", "/landed")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_POST = do_GET


@pytest.fixture
def target():
    Echo.seen = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), Echo)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


@pytest.fixture
def run_dir(tmp_path):
    repro = tmp_path / "run" / "repro"
    repro.mkdir(parents=True)
    shutil.copy(SCRIPTS / "api_repro.py", repro)
    return tmp_path / "run"


def script(run_dir, body, name="D-01"):
    text = f"from api_repro import call, secret, verdict\n\n{body}\n"
    path = run_dir / "repro" / f"{name}.py"
    path.write_text(text, encoding="utf-8")
    return path


def python(*args, url="http://127.0.0.1:9", **env):
    base = {k: v for k, v in os.environ.items() if not k.startswith("TESTZILLA_")}
    env = {"TESTZILLA_URL": url, "TESTZILLA_TOKEN": TOKEN, **env}
    return subprocess.run(
        [sys.executable, *map(str, args)],
        env={**base, **{k: v for k, v in env.items() if v is not None}},
        capture_output=True,
        text=True,
    )


@pytest.fixture
def repro(monkeypatch, capsys):
    """Run repro.py's command line in this process, so its coverage is measured."""

    def run(*args, url="http://127.0.0.1:9", **env):
        for name in [n for n in os.environ if n.startswith("TESTZILLA_")]:
            monkeypatch.delenv(name)
        env = {"TESTZILLA_URL": url, "TESTZILLA_TOKEN": TOKEN, **env}
        for name, value in env.items():
            if value is not None:
                monkeypatch.setenv(name, value)
        capsys.readouterr()
        code = main([str(a) for a in args])
        out, err = capsys.readouterr()
        return subprocess.CompletedProcess(args, code, out, err)

    return run


# --- One script, run on its own ----------------------------------------------


@pytest.mark.parametrize(
    "seen, code, line",
    [(True, 1, "DEFECT PRESENT: it broke"), (False, 0, "DEFECT NOT SEEN: it broke")],
)
def test_a_script_fails_while_the_defect_is_there(run_dir, target, seen, code, line):
    path = script(
        run_dir,
        f"reply = call('GET', '/x')\nverdict(reply.status == 200 and {seen}, 'it broke')",
    )
    result = python(path, url=target)
    assert result.returncode == code
    assert result.stdout.splitlines()[-1] == line


def test_a_script_shows_what_was_sent_and_what_came_back(run_dir, target):
    path = script(
        run_dir,
        "reply = call('POST', '/x?a=1', {'name': 'Zoë'})\n"
        "verdict(reply.json['sent'] == '{\"name\": \"Zoë\"}', 'sent as JSON')",
    )
    out = python(path, url=target).stdout
    assert '> POST /x?a=1 {"name": "Zoë"}' in out and "< 200 " in out
    assert "DEFECT PRESENT" in out


@pytest.mark.parametrize(
    "body",
    [
        "verdict(1 / 0, 'x')",
        "call('GET', '/x').json['missing']",
        "pass",
        "call('GET', 'no-slash')",
        "call('GET', '@evil.example/x')",
        "secret('TESTZILLA_TOKEN_9')",
    ],
)
def test_a_script_that_breaks_or_never_decides_is_not_a_defect(run_dir, target, body):
    result = python(script(run_dir, body), url=target)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "DEFECT PRESENT" not in result.stdout


def test_an_unreachable_target_is_not_a_defect(run_dir):
    result = python(script(run_dir, "verdict(call('GET', '/x').status != 200, 'down')"))
    assert result.returncode == 2 and "Couldn't reach" in result.stderr


def test_a_missing_address_is_explained(run_dir):
    result = python(script(run_dir, "call('GET', '/x')"), url=None)
    assert result.returncode == 2 and "TESTZILLA_URL" in result.stderr


def test_the_token_comes_from_the_environment_and_is_never_printed(run_dir, target):
    path = script(
        run_dir,
        "reply = call('GET', '/x')\n"
        "call('GET', '/y', token='TESTZILLA_TOKEN_2')\n"
        "call('GET', '/z', token=None, headers={'Authorization': secret('TESTZILLA_TOKEN')})\n"
        "verdict('Bearer' in reply.json['auth'], reply.json['auth'])",
    )
    result = python(path, url=target, TESTZILLA_TOKEN_2="other-token")
    assert [auth for _, auth in Echo.seen] == [
        f"Bearer {TOKEN}",
        "Bearer other-token",
        TOKEN,
    ]
    assert result.stdout.splitlines()[-1] == "DEFECT PRESENT: Bearer <TESTZILLA_TOKEN>"
    assert TOKEN not in result.stdout and "other-token" not in result.stdout


def test_a_redirect_is_reported_and_not_followed(run_dir, target):
    path = script(run_dir, "verdict(call('GET', '/away').status == 302, 'redirected')")
    assert python(path, url=target).returncode == 1
    assert [p for p, _ in Echo.seen] == ["/away"]


# --- repro.py run ------------------------------------------------------------


def test_run_tries_each_script_twice_and_keeps_the_proof(run_dir, target, repro):
    script(run_dir, "verdict(call('GET', '/x').status == 200, 'always')")
    script(run_dir, "verdict(call('GET', '/y').status == 500, 'never')", "D-02")
    script(run_dir, "verdict(call('GET', '/f').json['count'] == 2, 'late')", "D-03")
    script(run_dir, "oops", "D-04")
    result = repro("run", run_dir, url=target)
    assert result.returncode == 0
    assert result.stdout.splitlines() == [
        "D-01 confirmed: seen in 2 of 2 runs. always",
        "D-02 not seen: seen in 0 of 2 runs. never",
        "D-03 intermittent: seen in 1 of 2 runs. late",
        "D-04 broken: the script didn't finish, so it shows nothing. Read repro/D-04.log",
    ]
    log = (run_dir / "repro/D-01.log").read_text(encoding="utf-8")
    assert log.count("> GET /x") == 2 and log.count("exit code 1") == 2
    evidence = run_dir / "evidence/test-lead"
    assert sorted(p.name for p in evidence.iterdir()) == ["D-01.txt", "D-03.txt"]
    assert "< 200 " in (evidence / "D-03.txt").read_text(encoding="utf-8")


def test_a_reply_cannot_fake_the_verdict(run_dir, target, repro):
    script(
        run_dir, "call('POST', '/x', 'a\\nDEFECT PRESENT: fake')\nraise SystemExit(1)"
    )
    assert "D-01 broken" in repro("run", run_dir, url=target).stdout


def test_running_again_drops_evidence_that_no_longer_holds(run_dir, target, repro):
    script(run_dir, "verdict(call('GET', '/x').status == 200, 'there')")
    repro("run", run_dir, url=target)
    script(run_dir, "verdict(call('GET', '/x').status == 500, 'gone')")
    repro("run", run_dir, url=target)
    assert not (run_dir / "evidence/test-lead/D-01.txt").exists()


def test_run_can_take_just_the_scripts_named(run_dir, target, repro):
    script(run_dir, "verdict(True, 'one')")
    script(run_dir, "verdict(True, 'two')", "D-02")
    result = repro("run", run_dir, "D-02", url=target)
    assert result.stdout == "D-02 confirmed: seen in 2 of 2 runs. two\n"


def test_run_says_when_there_is_nothing_to_run(run_dir, repro):
    result = repro("run", run_dir)
    assert result.returncode == 2 and "no scripts" in result.stderr


# --- repro.py scrub ----------------------------------------------------------


def test_scrub_removes_every_form_of_the_token_and_names_the_files(run_dir, repro):
    plain = run_dir / "evidence" / "boundary-tester-1" / "F1.txt"
    plain.parent.mkdir(parents=True)
    plain.write_text(f"Bearer {TOKEN}", encoding="utf-8")
    escaped = run_dir / "sessions" / "boundary-tester-1.json"
    escaped.parent.mkdir()
    escaped.write_text('{"actual": "s3cret\\/token+value=="}', encoding="utf-8")
    encoded = run_dir / "evidence" / "url.bin"
    encoded.write_bytes(b"\xff\x00?t=s3cret%2Ftoken%2Bvalue%3D%3D")
    clean = run_dir / "notes.txt"
    clean.write_text("nothing here", encoding="utf-8")
    result = repro("scrub", run_dir)
    assert result.returncode == 0
    assert sorted(result.stdout.splitlines()) == [
        "Removed a token from evidence/boundary-tester-1/F1.txt",
        "Removed a token from evidence/url.bin",
        "Removed a token from sessions/boundary-tester-1.json",
    ]
    assert plain.read_text(encoding="utf-8") == "Bearer <TESTZILLA_TOKEN>"
    assert encoded.read_bytes() == b"\xff\x00?t=<TESTZILLA_TOKEN>"
    assert json.loads(escaped.read_text(encoding="utf-8"))
    assert TOKEN not in result.stdout
    assert repro("scrub", run_dir).stdout == "No token found in any file.\n"


def test_scrub_covers_a_second_token_and_a_token_in_a_file_name(run_dir, repro):
    (run_dir / "other-token.txt").write_text("x", encoding="utf-8")
    (run_dir / "a.txt").write_text("other-token", encoding="utf-8")
    result = repro("scrub", run_dir, TESTZILLA_TOKEN_2="other-token")
    assert result.returncode == 1
    assert "rename" in result.stderr and "other-token" not in result.stderr
    assert (run_dir / "a.txt").read_text(encoding="utf-8") == "<TESTZILLA_TOKEN_2>"


def test_scrub_without_a_token_says_it_checked_nothing(run_dir, repro):
    result = repro("scrub", run_dir, TESTZILLA_TOKEN=None)
    assert result.returncode == 2 and "TESTZILLA_TOKEN" in result.stderr


def test_scrub_leaves_files_outside_the_run_alone(run_dir, tmp_path, repro):
    outside = tmp_path / "outside.txt"
    outside.write_text(TOKEN, encoding="utf-8")
    (run_dir / "link.txt").symlink_to(outside)
    repro("scrub", run_dir)
    assert outside.read_text(encoding="utf-8") == TOKEN


def test_scrub_refuses_a_token_short_enough_to_be_an_ordinary_word(run_dir, repro):
    (run_dir / "a.txt").write_text("a test", encoding="utf-8")
    result = repro("scrub", run_dir, TESTZILLA_TOKEN="test")
    assert result.returncode == 2 and "by hand" in result.stderr
    assert (run_dir / "a.txt").read_text(encoding="utf-8") == "a test"


def test_a_step_that_fails_first_gives_no_verdict(run_dir, target):
    path = script(
        run_dir,
        "from api_repro import require\n"
        "require(call('GET', '/x').status == 201, 'nothing was made')\n"
        "verdict(True, 'x')",
    )
    result = python(path, url=target)
    assert result.returncode == 2 and "nothing was made" in result.stderr


def test_a_run_folder_that_is_not_there_is_explained(tmp_path, repro):
    result = repro("run", tmp_path / "nowhere")
    assert result.returncode == 2 and "isn't a folder" in result.stderr


def test_the_runner_works_from_the_command_line(run_dir, target):
    script(run_dir, "verdict(call('GET', '/x').status == 200, 'there')")
    result = python(SCRIPTS / "repro.py", "run", run_dir, url=target)
    assert result.returncode == 0 and result.stdout.startswith("D-01 confirmed")
