"""One short-lived Mock endpoint per case. Only the parent owns the trace."""

from contextlib import contextmanager
import json
import os
import select
import subprocess
import time

from artifacts import require, save
from comparator import unique

MAX_REQUEST = 4096
MAX_CALLS = 128


def dispatch(fixture, request):
    require(
        type(request) is dict and set(request) == {"kind", "name", "parameters"},
        "invalid request",
    )
    kind, name, p = request["kind"], request["name"], request["parameters"]
    require(type(name) is str and type(p) is dict, "invalid API types")
    if kind == "query":
        query = fixture["query"]
        require(name == query["name"], "unknown procedure")
        require(p == query["parameters"], "parameter mismatch")
        return query["items"]
    require(kind == "tx" and name in fixture["tx"], "unknown TX")
    require(
        set(p) == {"item_id", "reason"}
        and type(p["item_id"]) is int
        and -(2**31) <= p["item_id"] < 2**31
        and type(p["reason"]) is str,
        "invalid TX parameters",
    )
    return fixture["tx"][name]


def legacy_json(value):
    """Retain FCL fpjson AsJSON spacing for byte-identical Legacy artifacts."""
    if isinstance(value, dict):
        return (
            "{ "
            + ", ".join(
                json.dumps(k) + " : " + legacy_json(v) for k, v in value.items()
            )
            + " }"
        )
    if isinstance(value, list):
        return "[" + ", ".join(map(legacy_json, value)) + "]"
    return json.dumps(value)


class Broker:
    def __init__(self, folder, fixture, target, requests, replies, trace):
        self.folder = folder
        self.fixture = fixture
        self.target = target
        self.requests = requests
        self.replies = replies
        self.trace = trace
        self.count = 0
        self.error = None

    def handle(self, line):
        self.count += 1
        require(
            self.count <= MAX_CALLS and 0 < len(line) <= MAX_REQUEST, "request limit"
        )
        try:
            call = json.loads(line.decode("utf-8"), object_pairs_hook=unique)
            response = dispatch(self.fixture, call)
        except (ValueError, RecursionError) as exc:
            self.error = str(exc)
            reply = {"error": self.error}
        else:
            event = dict(
                case_id=self.fixture["case_id"],
                sequence=self.count,
                kind=call["kind"],
                name=call["name"],
                parameters=call["parameters"],
                response=response,
            )
            record = (
                json.dumps(event, separators=(",", ":"))
                if self.target
                else legacy_json(event)
            )
            self.trace.write(record + "\n")
            reply = {"result": response}
        data = (json.dumps(reply, separators=(",", ":")) + "\n").encode()
        require(
            len(data) <= 4096 and os.write(self.replies, data) == len(data),
            "reply overflow",
        )

    def wait(self, proc, timeout):
        deadline = time.monotonic() + timeout
        pending = b""
        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(proc.args, timeout)
                status = proc.poll()
                if select.select(
                    [self.requests],
                    [],
                    [],
                    0 if status is not None else min(0.025, remaining),
                )[0]:
                    pending += os.read(self.requests, 4096)
                    while b"\n" in pending:
                        line, pending = pending.split(b"\n", 1)
                        self.handle(line)
                    require(len(pending) <= MAX_REQUEST, "request limit")
                elif status is not None:
                    require(not pending, "incomplete request")
                    return status if status or not self.error else "invalid request"
        except (ValueError, OSError) as exc:
            self.error = str(exc)
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            return "invalid request"
        finally:
            if self.error:
                save(self.folder / "protocol-error.json", dict(error=self.error))


@contextmanager
def channel(inputs, folder, snapshot, case, target):
    fixture = json.loads((snapshot / (case + ".json")).read_bytes())
    require(fixture["case_id"] == case, "wrong case")
    endpoint = inputs / "endpoint"
    endpoint.touch()
    endpoint.chmod(0o444)
    calls = inputs / "endpoint.calls"
    replies = inputs / "endpoint.replies"
    os.mkfifo(calls)
    os.mkfifo(replies)
    with (folder / "trace.jsonl").open("x", encoding="utf8") as trace:
        # Keep both sides open in the parent so even a silent child cannot block open().
        r = os.open(calls, os.O_RDWR | os.O_NONBLOCK)
        w = os.open(replies, os.O_RDWR | os.O_NONBLOCK)
        try:
            calls.chmod(0o222)
            replies.chmod(0o444)
            yield Broker(folder, fixture, target, r, w, trace)
        finally:
            os.close(r)
            os.close(w)
