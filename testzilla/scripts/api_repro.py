"""What every API reproduction script uses. Testzilla copies this file into a run's repro/ folder.

    from api_repro import call, require, verdict

    made = call("POST", "/bookings", {"tool_id": 1, "start": "2031-05-01", "end": "2031-05-16"})
    require(made.status != 401, "the token was refused")
    verdict(made.status == 201, "A 15-day booking is accepted; the documentation says 14 at most")

If the defect is that a request gets no reply, catch NoReply around that one request.

The script takes the address from TESTZILLA_URL, and logins from variables that start with
TESTZILLA_TOKEN or TESTZILLA_PASSWORD. It exits 1 while the defect is there, 0 when it isn't seen,
and 2 when it couldn't tell.

A testing session sends its requests with `call` too. TESTZILLA_REQUEST_COUNT names the file that
counts them. With that set, `call` stops at the session's limit and no verdict is needed.
"""

import atexit
import base64
import functools
import html
import http.client
import json
import os
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from email.message import Message

SESSION_LIMIT = 60
LONGEST_SHOWN = 2000
DULL_HEADERS = {"connection", "content-length", "date", "server", "transfer-encoding"}
_decided = False
_guarded = False

# Replies can hold characters the terminal can't show. Printing one mustn't stop the script.
for _stream in (sys.stdout, sys.stderr):
    _stream.reconfigure(encoding="utf-8", errors="backslashreplace")


class Unreachable(Exception):
    """Nothing is running at the address. That's never the defect, so don't catch it."""


class NoReply(Exception):
    """The target took the request and gave no reply, or only part of one.

    Catch this only when giving no reply is the defect.
    """


@dataclass(frozen=True)
class Reply:
    status: int
    headers: Message  # Finds a header whatever the case of its name.
    text: str

    @property
    def json(self):
        return json.loads(self.text)


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # Following one could send the token to another host.


_OPENER = urllib.request.build_opener(_NoRedirects)
_NO_PROXY = urllib.request.build_opener(_NoRedirects, urllib.request.ProxyHandler({}))


# --- Keeping logins out of what's shown --------------------------------------


def secret(name: str) -> str:
    """The value of an environment variable that holds a token or a password."""
    if not os.environ.get(name):
        raise LookupError(f"Set {name} before running this script")
    return os.environ[name]


def logins() -> dict[str, str]:
    """The tokens and passwords in the environment, by the name of their variable."""
    starts = ("TESTZILLA_TOKEN", "TESTZILLA_PASSWORD")
    return {n: v for n, v in os.environ.items() if n.startswith(starts) and v}


def _written(char: str) -> str:
    """A pattern for one character, as it is or escaped for JSON, HTML or a URL."""
    if char.isascii() and char.isalnum():
        return char
    units = memoryview(char.encode("utf-16-le", "surrogatepass")).cast("H")
    ways = [
        "".join(rf"\\{{1,7}}u{unit:04x}" for unit in units),
        "".join(f"%{byte:02x}" for byte in char.encode("utf-8", "surrogateescape")),
        rf"&\#(?:0*{ord(char)}|x0*{ord(char):x});",
    ]
    if html.escape(char) != char:
        ways.append(html.escape(char))
    if char == " ":
        ways.append(r"\+")
    return rf"(?:(?i:{'|'.join(ways)})|\\{{0,7}}{re.escape(char)})"


def _in_base64(value: str) -> list[str]:
    """Patterns for a value inside base64, wherever it starts. Basic logins are written this way."""
    found = []
    raw = value.encode("utf-8", "surrogateescape")
    for before in range(3):
        text = base64.b64encode(b"\0" * before + raw).decode()
        # Leave out the characters at each end that also hold bits of whatever is next to it.
        whole = text[-(-before * 8 // 6) : (before + len(raw)) * 8 // 6]
        if len(whole) >= 6:
            found.append(
                "".join({"+": "[+-]", "/": r"\\{0,7}[/_]"}.get(c, c) for c in whole)
            )
    return found


@functools.lru_cache
def _known(values: tuple[tuple[str, str], ...]) -> re.Pattern:
    ways = []
    for number, (_, value) in enumerate(values):
        forms = ["".join(map(_written, value)), *_in_base64(value)]
        ways.append(f"(?P<login_{number}>{'|'.join(forms)})")
    return re.compile("|".join(ways))


# Logins the API hands out during the run, which no variable holds.
_NAMES = r"""(?: (?:(?:access|api|auth|id|refresh|reset|session)[_-]?)?token | jwt
    | (?:x-)?api[_-]?key | session[_-]?id | (?:client[_-]?)?secret | pass(?:word|wd) )"""
_HEADERS = r"""(?: (?:proxy-)?authorization | (?:set-)?cookie | (?:x-)?api-?key
    | x-(?:access|api|auth|session)-token )"""
_LOGIN_FIELD = re.compile(
    rf"""(?ix) (?P<start> (?P<quote>\\{{0,7}}["']) (?:{_NAMES}|{_HEADERS}) (?P=quote)
        \s*:\s* (?P<open>\\{{0,7}}["']) ) (?P<value>.*?) (?P<end>(?<!\\)(?P=open))"""
)
_LOGIN_HEADER = re.compile(
    rf"""(?imx) (?P<start> ^[ \t]*(?:[<>*][ \t]*)? {_HEADERS}
        :[ \t]* (?:(?:basic|bearer)[ ]+)? ) (?P<value>[^\r\n]+) (?P<end>)"""
)
_LOGIN_IN_A_URL = re.compile(
    rf"(?ix) (?P<start>(?<=[?&\#]) {_NAMES}=) (?P<value>[^\s&\"'<>\\]+) (?P<end>)"
)
_LOGIN_FIRST_IN_A_FORM = re.compile(
    rf"(?ix) (?P<start>(?<!\S) {_NAMES}=) (?P<value>[^\s&\"'<>\\]+) (?P<end>&)"
)
_BEARER = re.compile(
    r"(?i)(?P<start>\bbearer[ ]+)(?P<value>(?=[^\s\"']*\d)[\w.~+/=-]{8,})(?P<end>)"
)
_JWT = re.compile(r"(?P<start>)(?P<value>\beyJ[\w-]{8,}(?:\.[\w-]+){2,4})(?P<end>)")
_LOOKS_LIKE_A_LOGIN = (
    _LOGIN_FIELD,
    _LOGIN_HEADER,
    _LOGIN_IN_A_URL,
    _LOGIN_FIRST_IN_A_FORM,
    _BEARER,
    _JWT,
)
_ALREADY_HIDDEN = re.compile(r"(?:\w+ )?<[\w ]+>|")


def _hide(found: re.Match) -> str:
    if _ALREADY_HIDDEN.fullmatch(found["value"]):
        return found[0]
    return f"{found['start']}<hidden>{found['end']}"


def mask_known(text: str) -> str:
    """Replace every login that's in the environment with the name of its variable."""
    values = sorted(logins().items(), key=lambda item: len(item[1]), reverse=True)
    if not values:
        return text
    return _known(tuple(values)).sub(
        lambda found: f"<{values[int(found.lastgroup.removeprefix('login_'))][0]}>",
        text,
    )


def mask(text: str) -> str:
    """Replace those logins, and anything else that looks like one."""
    text = mask_known(text)
    for pattern in _LOOKS_LIKE_A_LOGIN:
        text = pattern.sub(_hide, text)
    return text


def _show(mark: str, *parts: str) -> None:
    lines = []
    for text in parts:
        text = mask(text)
        if len(text) > LONGEST_SHOWN:
            text = (
                f"{text[:LONGEST_SHOWN]} [{len(text) - LONGEST_SHOWN} more characters]"
            )
        lines += text.splitlines() or [""]
    # Every line gets the mark, so a reply can't print something that looks like a verdict.
    print("\n".join(f"{mark} {line}" for line in lines))


# --- Sending a request -------------------------------------------------------


def _count_request() -> None:
    """Count one more request for this session, and refuse it if that's over the limit."""
    name = os.environ.get("TESTZILLA_REQUEST_COUNT")
    if not name:
        return
    # Each request adds one byte, so the count is right even when several are sent at once.
    with open(name, "ab", buffering=0) as count:
        count.write(b".")
        if count.tell() > SESSION_LIMIT:
            raise RuntimeError(
                f"This session has sent its {SESSION_LIMIT} requests. Write up what you have"
            )


def _target() -> tuple[str, urllib.request.OpenerDirector]:
    url = secret("TESTZILLA_URL").rstrip("/")
    parts = urllib.parse.urlsplit(url)
    if "@" in parts.netloc:
        raise ValueError(
            "TESTZILLA_URL has a login in it. Put the password in TESTZILLA_PASSWORD instead"
        )
    host = parts.hostname or ""
    here = host in ("localhost", "::1") or host.startswith("127.")
    return url, _NO_PROXY if here else _OPENER


def call(method, path, body=None, *, token="TESTZILLA_TOKEN", headers=None) -> Reply:
    """Send one request and show it with its reply.

    `token` names the environment variable to send as a bearer token, or None to send none. For
    other kinds of login, use token=None and headers={"X-Api-Key": secret("TESTZILLA_TOKEN")}.
    `body` is sent as JSON, or as it is when it's a string. `call` can be used from several threads.
    """
    try:
        return _send(method, path, body, token, headers)
    except NoReply:
        raise
    except Exception:
        # A pool of threads keeps an error to itself until somebody reads the result.
        if _guarded and threading.current_thread() is not threading.main_thread():
            _crashed(*sys.exc_info())
        raise


def _send(method, path, body, token, headers) -> Reply:
    if not path.startswith("/"):
        raise ValueError("path must start with /, so requests only go to TESTZILLA_URL")
    address, opener = _target()
    url = address + urllib.parse.quote(path, safe="/?&=%:+,;@!$'()*[]~")
    sent = dict(headers or {})
    given = {name.lower() for name in sent}
    if token and "authorization" not in given:
        sent["Authorization"] = f"Bearer {secret(token)}"
    text = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)
    data = None if body is None else text.encode()
    if data is not None and "content-type" not in given:
        sent["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, method=method, headers=sent)
    _count_request()
    shown = [f"{method} {path}" + ("" if body is None else f" {text}")]
    lines = [f"{name}: {value}" for name, value in sent.items()]
    if not any(_LOGIN_HEADER.match(line) or mask_known(line) != line for line in lines):
        # A reply that should have been refused is easy to miss if nothing points it out.
        shown.append("(sent with no login)")
    _show(">", *shown, *lines)
    try:
        try:
            got = opener.open(request, timeout=30)
        except urllib.error.HTTPError as error:
            got = error  # A reply with an error status is still a reply.
        with got:
            reply = Reply(got.status, got.headers, _text(got))
    except (OSError, http.client.HTTPException) as error:
        # urllib wraps an error from before the request was sent, unless the target cut it off.
        why = error.reason if isinstance(error, urllib.error.URLError) else None
        if why and not isinstance(why, (BrokenPipeError, ConnectionResetError)):
            raise Unreachable(mask(f"Couldn't reach {url}: {why}")) from error
        _show("<", f"no reply: {error!r}")
        raise NoReply(mask(f"No whole reply from {url}: {error!r}")) from error
    headers = reply.headers.items()
    shown = [f"{n}: {v}" for n, v in headers if n.lower() not in DULL_HEADERS]
    _show("<", f"{reply.status} {reply.text}", *shown)
    return reply


def _text(got) -> str:
    data = got.read()
    try:
        return data.decode(got.headers.get_content_charset("utf-8"), "replace")
    except LookupError:  # The reply declares an encoding that doesn't exist.
        return data.decode("utf-8", "replace")


# --- Reaching a verdict ------------------------------------------------------


def require(ok: bool, what: str) -> None:
    """Stop, without a verdict, when a step the proof depends on didn't work."""
    if not ok:
        print(mask(f"Couldn't tell: {what}"), file=sys.stderr)
        _stop(2)


def verdict(defect_seen: bool, what: str) -> None:
    """End the script. `what` says in one line what went wrong and what should have happened."""
    global _decided
    start = "DEFECT PRESENT" if defect_seen else "DEFECT NOT SEEN"
    print(f"{start}: {' '.join(mask(what).split())}", flush=True)
    _decided = True
    _stop(1 if defect_seen else 0)


def _stop(code: int) -> None:
    if threading.current_thread() is threading.main_thread():
        sys.exit(code)
    _leave(code)  # sys.exit would end only this thread.


def _leave(code: int) -> None:
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)


def _crashed(*error) -> None:
    sys.__excepthook__(*error)
    _leave(2)


def _thread_crashed(thread) -> None:
    # Python carries on when a thread fails, so the script could reach a verdict without it.
    _crashed(thread.exc_type, thread.exc_value, thread.exc_traceback)


def _finished() -> None:
    if not _decided:
        _leave(2)


def only_a_verdict_counts(on: bool) -> None:
    """Python exits 1 when a script crashes, which would look like a proven defect. Exit 2."""
    global _guarded
    _guarded = on
    atexit.unregister(_finished)
    if on:
        atexit.register(_finished)
    sys.excepthook = _crashed if on else sys.__excepthook__
    threading.excepthook = _thread_crashed if on else threading.__excepthook__


only_a_verdict_counts("TESTZILLA_REQUEST_COUNT" not in os.environ)
