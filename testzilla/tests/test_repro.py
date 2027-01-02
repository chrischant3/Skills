"""Reproduction scripts prove a defect, and no access token is left in the run folder."""

import base64
import json
import os
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import repro as runner
from api_repro import mask

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
TOKEN = "s3cret/token+value=="


class Echo(BaseHTTPRequestHandler):
    """Replies with what it was sent, token included. A few paths misbehave in one way each."""

    seen: list = []
    raw = {
        "/lines": b"hello\nDEFECT PRESENT: fake",
        "/half-an-emoji": b'{"name": "ab\\ud83d"}',
        "/login": b'{"access_token": "issued-4f9a", "next_page_token": "page-2"}',
        "/latin": "Zoë".encode("latin-1"),
    }

    def log_message(self, *args):
        pass

    def do_GET(self):
        length = int(self.headers.get("Content-Length") or 0)
        sent = self.rfile.read(length).decode()
        self.seen.append((self.path, self.headers.get("Authorization")))
        body = {"auth": self.headers.get("Authorization"), "sent": sent}
        body["type"] = self.headers.get("Content-Type")
        body["count"] = sum(path == self.path for path, _ in self.seen)
        if self.path == "/drop":
            return
        data = self.raw.get(self.path, json.dumps(body).encode())
        self.send_response({"/away": 302, "/cut-short": 500}.get(self.path, 200))
        self.send_header("retry-after", "5")
        if self.path == "/away":
            self.send_header("Location", "/landed")
        if self.path == "/latin":
            self.send_header("Content-Type", "text/csv; charset=iso-8859-1")
        extra = 100 if self.path == "/cut-short" else 0
        self.send_header("Content-Length", str(len(data) + extra))
        self.end_headers()
        self.wfile.write(data)
        self.close_connection = True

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
        code = runner.main([str(a) for a in args])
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
        "try:\n    verdict(False, 'x')\nfinally:\n    1 / 0",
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


def test_reply_headers_are_found_whatever_their_case(run_dir, target):
    path = script(
        run_dir, "verdict('Retry-After' not in call('GET', '/x').headers, 'missing')"
    )
    result = python(path, url=target)
    assert result.returncode == 0 and "< retry-after: 5" in result.stdout


def test_a_header_given_in_lower_case_replaces_the_usual_one(run_dir, target):
    path = script(
        run_dir,
        "sent = {'authorization': 'Bearer junk', 'content-type': 'text/plain'}\n"
        "got = call('POST', '/x', 'hi', headers=sent).json\n"
        "verdict((got['auth'], got['type']) == ('Bearer junk', 'text/plain'), 'sent')",
    )
    assert python(path, url=target).returncode == 1


@pytest.mark.parametrize(
    "work", ["call('GET', '/x', token='TESTZILLA_TOKEN_9')", "require(False, 'no')"]
)
def test_a_thread_that_fails_is_not_a_defect(run_dir, target, work):
    path = script(
        run_dir,
        "import threading\nfrom api_repro import require\n"
        f"race = threading.Thread(target=lambda: {work})\n"
        "race.start()\nrace.join()\nverdict(True, 'x')",
    )
    result = python(path, url=target)
    assert result.returncode == 2 and "DEFECT" not in result.stdout


def test_a_verdict_survives_text_the_terminal_cannot_show(run_dir, target):
    body = (
        "name = call('GET', '/half-an-emoji').json['name']\nverdict({}, 'a → ' + name)"
    )
    for seen, code in ((True, 1), (False, 0)):
        path = script(run_dir, body.format(seen))
        result = python(path, url=target, PYTHONIOENCODING="cp1252")
        assert result.returncode == code, result.stderr


def test_an_api_on_this_machine_is_reached_without_a_proxy(run_dir, target):
    path = script(run_dir, "verdict(call('GET', '/x').status == 200, 'reached')")
    result = python(path, url=target, http_proxy="http://127.0.0.1:9", no_proxy="")
    assert result.returncode == 1, result.stderr


def test_a_reply_that_is_cut_short_counts_as_no_reply(run_dir, target):
    path = script(
        run_dir,
        "from api_repro import NoReply\n"
        "try:\n    call('GET', '/cut-short')\n"
        "except NoReply:\n    verdict(True, 'the reply stops half way')",
    )
    assert python(path, url=target).returncode == 1


NO_REPLY = (
    "from api_repro import NoReply\n"
    "try:\n    call('GET', '/drop')\n"
    "except NoReply:\n    verdict(True, 'it gives no reply')"
)


def test_giving_no_reply_can_be_the_defect_and_the_proof_says_so(run_dir, target):
    result = python(script(run_dir, NO_REPLY), url=target)
    assert result.returncode == 1 and "\n< no reply: " in result.stdout


def test_an_api_that_is_not_running_is_never_the_defect(run_dir):
    result = python(script(run_dir, NO_REPLY))
    assert result.returncode == 2 and "Couldn't reach" in result.stderr


def test_the_proof_shows_whose_login_was_used(run_dir, target):
    path = script(
        run_dir,
        "call('GET', '/a')\ncall('GET', '/b', token='TESTZILLA_TOKEN_2')\n"
        "call('POST', '/c', 'x=1', token=None)\nverdict(True, 'x')",
    )
    out = python(path, url=target, TESTZILLA_TOKEN_2="other-token").stdout
    assert "> GET /a\n> Authorization: Bearer <TESTZILLA_TOKEN>\n<" in out
    assert "> GET /b\n> Authorization: Bearer <TESTZILLA_TOKEN_2>\n<" in out
    assert (
        "> POST /c x=1\n> (sent with no login)\n> Content-Type: application/json" in out
    )


def test_a_login_in_another_header_is_not_called_no_login(run_dir, target):
    path = script(
        run_dir,
        "key = secret('TESTZILLA_TOKEN')\n"
        "call('GET', '/a', token=None, headers={'x-api-key': key})\n"
        "call('GET', '/b', token=None, headers={'X-Shop': key})\n"
        "call('GET', '/c', token=None, headers={'X-Shop': 'north'})\nverdict(True, 'x')",
    )
    out = python(path, url=target).stdout
    assert out.count("(sent with no login)") == 1
    assert "> GET /c\n> (sent with no login)\n> X-Shop: north" in out


def test_a_hash_in_a_search_is_sent_rather_than_dropped(run_dir, target):
    path = script(
        run_dir, "call('GET', '/x?q=C#&limit=5&done=a%20b')\nverdict(True, 'x')"
    )
    python(path, url=target)
    assert Echo.seen[0][0] == "/x?q=C%23&limit=5&done=a%20b"


def test_a_reply_is_read_in_the_encoding_it_declares(run_dir, target):
    path = script(run_dir, "verdict(call('GET', '/latin').text != 'Zoë', 'garbled')")
    assert python(path, url=target).returncode == 0


@pytest.mark.parametrize(
    "work",
    [
        "call, 'GET', '/x', token='TESTZILLA_TOKEN_9'",
        "call, 'POST', '/x', {1, 2}",
        "require, False, 'no'",
    ],
)
def test_a_failure_in_a_pool_of_threads_is_not_lost(run_dir, target, work):
    path = script(
        run_dir,
        "from concurrent.futures import ThreadPoolExecutor\n"
        "from api_repro import require\n"
        f"with ThreadPoolExecutor(2) as pool:\n    pool.submit({work})\n"
        "verdict(True, 'x')",
    )
    result = python(path, url=target)
    assert result.returncode == 2 and "DEFECT" not in result.stdout


def test_a_failed_request_shows_no_token(run_dir):
    result = python(script(run_dir, f"call('GET', '/x?key={TOKEN}')"))
    assert "Couldn't reach" in result.stderr
    assert TOKEN not in result.stderr.split("Unreachable: ")[-1]


def test_a_login_in_the_address_is_refused_without_repeating_it(run_dir):
    url = "http://team:hunter2pass@127.0.0.1:9"
    result = python(script(run_dir, "call('GET', '/x')"), url=url)
    assert result.returncode == 2 and "TESTZILLA_PASSWORD" in result.stderr
    assert "hunter2pass" not in result.stderr + result.stdout


def test_a_login_made_during_the_run_is_hidden(run_dir, target):
    path = script(
        run_dir,
        "made = call('POST', '/login', {'password': secret('TESTZILLA_PASSWORD')}, token=None)\n"
        "sent = {'Authorization': 'Bearer ' + made.json['access_token']}\n"
        "verdict(call('GET', '/x', token=None, headers=sent).status == 200, 'logged in')",
    )
    result = python(path, url=target, TESTZILLA_PASSWORD="hunter2pass")
    assert Echo.seen[-1] == ("/x", "Bearer issued-4f9a")
    assert "issued-4f9a" not in result.stdout and "hunter2pass" not in result.stdout
    assert '"next_page_token": "page-2"' in result.stdout


# --- A session's request limit -----------------------------------------------


def test_a_session_is_stopped_at_60_requests_however_it_sends_them(run_dir, target):
    path = script(
        run_dir,
        "from concurrent.futures import ThreadPoolExecutor\n"
        "with ThreadPoolExecutor(8) as pool:\n"
        "    tries = [pool.submit(call, 'GET', '/x') for _ in range(40)]\n"
        "print(sum(t.exception() is None for t in tries), 'sent')",
    )
    count = {"TESTZILLA_REQUEST_COUNT": str(run_dir / "session.count")}
    first, second = python(path, url=target, **count), python(path, url=target, **count)
    assert first.stdout.endswith("40 sent\n") and second.stdout.endswith("20 sent\n")
    assert first.returncode == 0, "a session's script needs no verdict"
    assert len(Echo.seen) == 60
    last = python(script(run_dir, "call('GET', '/x')"), url=target, **count)
    assert "sent its 60 requests" in last.stderr and len(Echo.seen) == 60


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
        run_dir,
        "call('GET', '/lines')\nimport sys\nsys.stdout.flush()\n__import__('os')._exit(1)",
    )
    assert "D-01 broken" in repro("run", run_dir, url=target).stdout
    log = (run_dir / "repro/D-01.log").read_text(encoding="utf-8").splitlines()
    assert "< DEFECT PRESENT: fake" in log
    assert not any(line.startswith("DEFECT") for line in log)


def test_a_session_limit_left_set_does_not_apply_to_the_proof(run_dir, target, repro):
    count = run_dir / "session.count"
    count.write_bytes(b"." * 60)
    script(run_dir, "verdict(call('GET', '/x').status == 200, 'there')")
    script(run_dir, "1 / 0", "D-02")
    env = {"TESTZILLA_REQUEST_COUNT": str(count)}
    lines = repro("run", run_dir, url=target, **env).stdout.splitlines()
    assert lines[0].startswith("D-01 confirmed") and lines[1].startswith("D-02 broken")
    assert "exit code 2" in (run_dir / "repro/D-02.log").read_text(encoding="utf-8")


def test_a_verdict_and_an_exit_code_that_disagree_are_not_a_result(run_dir, repro):
    script(run_dir, "import os\nprint('DEFECT PRESENT: x', flush=True)\nos._exit(0)")
    script(
        run_dir,
        "import os\nprint('DEFECT NOT SEEN: x', flush=True)\nos._exit(1)",
        "D-02",
    )
    lines = repro("run", run_dir).stdout.splitlines()
    assert lines[0].startswith("D-01 broken") and lines[1].startswith("D-02 broken")


def test_a_script_that_never_ends_is_stopped(run_dir, repro, monkeypatch):
    monkeypatch.setattr(runner, "TIMEOUT_SECONDS", 0.5)
    script(run_dir, "import time\ntime.sleep(30)")
    assert "D-01 broken" in repro("run", run_dir).stdout


def test_a_defect_that_stops_the_api_is_not_blamed_on_the_script(
    run_dir, target, repro
):
    script(
        run_dir,
        "from api_repro import require\n"
        "require(call('GET', '/up').json['count'] == 1, 'the API is down')\n"
        "verdict(True, 'it goes down')",
    )
    assert repro("run", run_dir, url=target).stdout == (
        "D-01 broken: seen in 1 of 2 runs, but the other didn't finish. If the defect stops "
        "the API, restart it and run this again. Read repro/D-01.log\n"
    )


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


def as_basic(user, password):
    return base64.b64encode(f"{user}:{password}".encode()).decode()


@pytest.mark.parametrize(
    "written",
    [
        TOKEN,
        "s3cret\\/token+value==",
        "s3cret/token\\u002Bvalue\\u003d\\u003D",
        "s3cret%2Ftoken%2Bvalue%3D%3D",
        "s3cret%2ftoken%2bvalue%3d%3d",
        "s3cret/token&#43;value&#61;&#x3D;",
        as_basic("a", TOKEN),
        as_basic("an", TOKEN),
        as_basic("ana", TOKEN),
        as_basic(TOKEN, ""),
        base64.urlsafe_b64encode(TOKEN.encode()).decode(),
    ],
)
def test_a_token_is_hidden_however_it_is_written(monkeypatch, written):
    monkeypatch.setenv("TESTZILLA_TOKEN", TOKEN)
    shown = mask(f"before {written} after")
    assert "<TESTZILLA_TOKEN>" in shown
    assert shown.startswith("before ") and shown.endswith(" after")
    assert "oken" not in shown.replace("TESTZILLA_TOKEN", "")
    assert mask(shown) == shown


@pytest.mark.parametrize(
    "written, shown",
    [
        ('{"access_token": "abc-1"}', '{"access_token": "<hidden>"}'),
        ("{'refreshToken': 'abc-1'}", "{'refreshToken': '<hidden>'}"),
        ('{\\"apiKey\\":\\"a\\/bc\\"}', '{\\"apiKey\\":\\"<hidden>\\"}'),
        ("< Set-Cookie: sid=abc-1", "< Set-Cookie: <hidden>"),
        ("x eyJhbGciOiJIUzI1.eyJzdWIiOiIxMjM0.abc-1 y", "x <hidden> y"),
        ("> Authorization: Basic YTpiYw==", "> Authorization: Basic <hidden>"),
        ("Bearer tokens are refused", "Bearer tokens are refused"),
        ("< X-Access-Token: abc-1", "< X-Access-Token: <hidden>"),
        ('{"sessionId": "abc-1"}', '{"sessionId": "<hidden>"}'),
        ('{"reset_token": "abc-1"}', '{"reset_token": "<hidden>"}'),
        (
            "> GET /a?b=1&access_token=abc-1&c=2",
            "> GET /a?b=1&access_token=<hidden>&c=2",
        ),
        ("> GET /a?api_key=abc-1", "> GET /a?api_key=<hidden>"),
        ("< 200 access_token=abc-1&type=x", "< 200 access_token=<hidden>&type=x"),
        ("call(path, token=None)", "call(path, token=None)"),
        ("/a?page_token=p2", "/a?page_token=p2"),
        ("> Idempotency-Key: k1", "> Idempotency-Key: k1"),
        ('{"next_page_token": "p2"}', '{"next_page_token": "p2"}'),
    ],
)
def test_logins_nobody_listed_are_hidden_too(written, shown):
    assert mask(written) == shown


def test_scrub_hides_logins_in_evidence_but_leaves_scripts_working(run_dir, repro):
    (run_dir / "F1.txt").write_text('< {"access_token": "abc-1"}', encoding="utf-8")
    wrong_on_purpose = '{"password": "wrong-on-purpose"}'
    path = script(run_dir, f"call('POST', '/login', {wrong_on_purpose})")
    assert repro("scrub", run_dir).stdout == "Removed a login from F1.txt\n"
    assert "abc-1" not in (run_dir / "F1.txt").read_text(encoding="utf-8")
    assert wrong_on_purpose in path.read_text(encoding="utf-8")


def test_scrub_never_changes_a_script_that_proves_a_defect(run_dir, target, repro):
    login = {"TESTZILLA_TOKEN": None, "TESTZILLA_PASSWORD": "password"}
    path = script(
        run_dir,
        "sent = {'password': secret('TESTZILLA_PASSWORD')}\n"
        "got = call('POST', '/x', sent, token=None).json['sent']\n"
        "verdict(got == '{\"password\": \"password\"}', 'sent')",
    )
    before = path.read_text(encoding="utf-8")
    assert "confirmed" in repro("run", run_dir, url=target, **login).stdout
    result = repro("scrub", run_dir, **login)
    assert path.read_text(encoding="utf-8") == before
    assert result.returncode == 1 and "repro/D-01.py" in result.stderr
    assert "api_repro" not in result.stderr
    assert "confirmed" in repro("run", run_dir, url=target, **login).stdout


def test_scrub_hides_a_login_in_a_script_a_session_wrote(run_dir, repro):
    path = run_dir / "evidence" / "buyer-1" / "a.py"
    path.parent.mkdir(parents=True)
    path.write_text(f"a = '{TOKEN}'; b = 'Bearer abc-12345'", encoding="utf-8")
    assert repro("scrub", run_dir).returncode == 0
    want = "a = '<TESTZILLA_TOKEN>'; b = 'Bearer <hidden>'"
    assert path.read_text(encoding="utf-8") == want


def test_scrub_reads_the_files_powershell_writes(run_dir, repro):
    (run_dir / "a.txt").write_text(f"é {TOKEN}", encoding="utf-16")
    assert repro("scrub", run_dir).returncode == 0
    assert (run_dir / "a.txt").read_text(encoding="utf-16") == "é <TESTZILLA_TOKEN>"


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
        "Removed a login from evidence/boundary-tester-1/F1.txt",
        "Removed a login from evidence/url.bin",
        "Removed a login from sessions/boundary-tester-1.json",
    ]
    assert plain.read_text(encoding="utf-8") == "Bearer <TESTZILLA_TOKEN>"
    assert encoded.read_bytes() == b"\xff\x00?t=<TESTZILLA_TOKEN>"
    assert json.loads(escaped.read_text(encoding="utf-8"))
    assert TOKEN not in result.stdout
    assert repro("scrub", run_dir).stdout == "No login found in any file.\n"


def test_scrub_covers_a_second_token_and_a_token_in_a_file_name(run_dir, repro):
    (run_dir / "other-token.txt").write_text("x", encoding="utf-8")
    (run_dir / "a.txt").write_text("other-token", encoding="utf-8")
    result = repro("scrub", run_dir, TESTZILLA_TOKEN_2="other-token")
    assert result.returncode == 1
    assert "rename" in result.stderr and "other-token" not in result.stderr
    assert (run_dir / "a.txt").read_text(encoding="utf-8") == "<TESTZILLA_TOKEN_2>"


def test_scrub_without_a_token_says_what_it_could_not_look_for(run_dir, repro):
    (run_dir / "a.txt").write_text('{"access_token": "abc-1"}', encoding="utf-8")
    result = repro("scrub", run_dir, TESTZILLA_TOKEN=None)
    assert result.returncode == 2 and "TESTZILLA_TOKEN" in result.stderr
    assert "abc-1" not in (run_dir / "a.txt").read_text(encoding="utf-8")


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
