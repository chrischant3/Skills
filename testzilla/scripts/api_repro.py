"""What every API reproduction script uses. Testzilla copies this file into a run's repro/ folder.

    from api_repro import call, require, verdict

    made = call("POST", "/bookings", {"tool_id": 1, "start": "2031-05-01", "end": "2031-05-16"})
    require(made.status != 401, "the token was refused")
    verdict(made.status == 201, "A 15-day booking is accepted; the documentation says 14 at most")

The script takes the address from TESTZILLA_URL and tokens from TESTZILLA_TOKEN, TESTZILLA_TOKEN_2
and so on. It exits 1 while the defect is there, 0 when it isn't seen, and 2 when it couldn't tell.
"""

import atexit
import base64
import http.client
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

LONGEST_SHOWN = 2000
_decided = False


class Unreachable(Exception):
    """The target gave no reply. Catch this only when giving no reply is the defect."""


@dataclass(frozen=True)
class Reply:
    status: int
    headers: dict
    text: str

    @property
    def json(self):
        return json.loads(self.text)


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # Following one could send the token to another host.


_OPENER = urllib.request.build_opener(_NoRedirects)


def secret(name: str) -> str:
    """The value of an environment variable that holds a token."""
    if not os.environ.get(name):
        raise LookupError(f"Set {name} before running this script")
    return os.environ[name]


def token_forms() -> list[tuple[str, str]]:
    """Every way a token could be written down, longest first, with what to show instead."""
    forms = {}
    for name, value in os.environ.items():
        if name.startswith("TESTZILLA_TOKEN") and value:
            escaped = json.dumps(value)[1:-1]
            for form in (
                value,
                escaped,
                escaped.replace("/", "\\/"),
                urllib.parse.quote(value, safe=""),
                base64.b64encode(value.encode()).decode(),
            ):
                forms[form] = f"<{name}>"
    return sorted(forms.items(), key=lambda item: len(item[0]), reverse=True)


def mask(text: str) -> str:
    for form, shown in token_forms():
        text = text.replace(form, shown)
    return text


def _show(mark: str, text: str) -> None:
    text = mask(text)
    if len(text) > LONGEST_SHOWN:
        text = f"{text[:LONGEST_SHOWN]} [{len(text) - LONGEST_SHOWN} more characters]"
    # Every line gets the mark, so a reply can't print something that looks like a verdict.
    print("\n".join(f"{mark} {line}" for line in text.splitlines() or [""]))


def call(method, path, body=None, *, token="TESTZILLA_TOKEN", headers=None) -> Reply:
    """Send one request and show it with its reply.

    `token` names the environment variable to send as a bearer token, or None to send none. For
    other kinds of login, use token=None and headers={"X-Api-Key": secret("TESTZILLA_TOKEN")}.
    `body` is sent as JSON, or as it is when it's a string.
    """
    if not path.startswith("/"):
        raise ValueError("path must start with /, so requests only go to TESTZILLA_URL")
    sent = dict(headers or {})
    if token:
        sent.setdefault("Authorization", f"Bearer {secret(token)}")
    text = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)
    data = None if body is None else text.encode()
    if data is not None:
        sent.setdefault("Content-Type", "application/json")
    url = secret("TESTZILLA_URL").rstrip("/") + urllib.parse.quote(
        path, safe="/?&=%#:+,;@!$'()*[]~"
    )
    _show(">", f"{method} {path}" + ("" if body is None else f" {text}"))
    for name, value in (headers or {}).items():
        _show(">", f"{name}: {value}")
    request = urllib.request.Request(url, data=data, method=method, headers=sent)
    try:
        with _OPENER.open(request, timeout=30) as got:
            reply = Reply(got.status, dict(got.headers), _text(got))
    except urllib.error.HTTPError as got:
        reply = Reply(got.code, dict(got.headers), _text(got))
    except (OSError, http.client.HTTPException) as error:
        raise Unreachable(f"Couldn't reach {url}: {error}") from error
    _show("<", f"{reply.status} {reply.text}")
    return reply


def _text(got) -> str:
    return got.read().decode("utf-8", "replace")


def require(ok: bool, what: str) -> None:
    """Stop, without a verdict, when a step the proof depends on didn't work."""
    if not ok:
        print(mask(f"Couldn't tell: {what}"), file=sys.stderr)
        sys.exit(2)


def verdict(defect_seen: bool, what: str) -> None:
    """End the script. `what` says in one line what went wrong and what should have happened."""
    global _decided
    _decided = True
    print(
        f"DEFECT {'PRESENT' if defect_seen else 'NOT SEEN'}: {' '.join(mask(what).split())}"
    )
    sys.exit(1 if defect_seen else 0)


@atexit.register
def exit_2_without_a_verdict() -> None:
    # Python exits 1 when a script crashes, which would look like a proven defect.
    if not _decided:
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(2)
