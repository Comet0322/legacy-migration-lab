"""Rebuild isolated databases and verify the entire offline gate."""

from pathlib import Path
import json
import os
import subprocess
import shutil
import sys
import uuid
import tempfile
from runner import execute
from xml.etree import ElementTree as ET
from artifacts import ROOT, LEGACY, SQL, CLOCK, FULL, QUICK, require, sha, save, git
from comparator import difference

OUT = Path(sys.argv[1]).resolve()
OUT.mkdir(parents=True)
os.chdir(ROOT)
os.environ["COMPOSE_PROJECT_NAME"] = "lab" + uuid.uuid4().hex
REF = ROOT / "testing/reference"
CLI = ROOT / "migration-test"


def read(path):
    return json.loads(path.read_bytes())


def cmd(*args, data=None):
    result = subprocess.run(args, input=data, capture_output=True, timeout=120)
    with (OUT / "accept.log").open("ab") as log:
        log.write(
            ("$ " + " ".join(map(str, args)) + "\n").encode()
            + result.stdout
            + result.stderr
        )
    result.check_returncode()
    return result.stdout


def compose(*args, data=None):
    return cmd("docker", "compose", *args, data=data)


def database(label, source):
    print(label, flush=True)
    try:
        compose("up", "--wait", "--wait-timeout", "45")
        compose("ps")
        cid = compose("ps", "-q", "db").decode().strip()
        details = json.loads(
            cmd("docker", "inspect", "--format", "{{json .HostConfig.Tmpfs}}", cid)
        )
        require("/var/lib/postgresql/data" in details, "data mount")
        psql = [
            "exec",
            "-T",
            "db",
            "psql",
            "-X",
            "-v",
            "ON_ERROR_STOP=1",
            "-d",
            "warehouse",
            "-U",
        ]
        compose(
            *psql,
            "postgres",
            data=(ROOT / "synthetic-data/seed.sql").read_bytes()
            + (source / SQL).read_bytes(),
        )
        if source == LEGACY:
            cmd(CLI, "capture", "--out", OUT / label)
        else:
            lines = compose(
                *psql,
                "snapshot_reader",
                "-qAt",
                "-v",
                "clock=" + CLOCK,
                data=(ROOT / "synthetic-data/capture.sql").read_bytes(),
            ).splitlines()
            rows = [json.loads(line) for line in lines[2:]]
            require(
                rows
                == [
                    read(OUT / "snapshot" / (case + ".json"))["query"]["items"]
                    for case in FULL
                ],
                "SQL OUT",
            )
            save(
                OUT / (label + ".json"),
                dict(
                    commit=git("rev-parse", "HEAD"),
                    sql_sha256=sha(source / SQL),
                    rows=rows,
                ),
            )
    finally:
        compose("down")
    require(not compose("ps", "-aq").strip(), "DB still present")


def verify(label, args, fail=None):
    folder = OUT / label
    result = subprocess.run([CLI, *args, "--out", folder], timeout=90)
    diffs = read(folder / "diff.json")
    summary = read(folder / "summary.json")
    suite = ET.parse(folder / "junit.xml").getroot()
    require(
        result.returncode == int(bool(fail))
        and bool(diffs) == bool(fail)
        and len(diffs) == summary["failed"] == int(suite.get("failures"))
        and len(suite) == summary["total"],
        label + " " + str(diffs),
    )
    if fail:
        if fail == "validation":
            require("preflight" in diffs, label)
        require(all(d["type"] == fail for d in diffs.values()), label + str(diffs))
    else:
        require(summary["cases"] == (QUICK if label == "quick" else FULL), label)
    return diffs


def pascal_contract(snapshot):
    with tempfile.TemporaryDirectory() as temp:
        app = Path(temp)
        app.chmod(0o755)
        cmd(
            "fpc",
            "-B",
            "-Mdelphi",
            "-Fulibraries/pascal",
            "-FU" + temp,
            "-o" + temp + "/Main",
            "testing/Contract.pas",
        )
        for mode, message in {
            "procedure": "unknown procedure",
            "batch": "parameter mismatch",
            "unknown": "unknown TX",
            "ok": "",
        }.items():
            folder = OUT / ("pascal-" + mode)
            status = execute(app, folder, snapshot, "normal", None, mode, 10)
            require(
                bool(status) == bool(message)
                and message in (folder / "raw.log").read_text(),
                mode,
            )


def main():
    offline = sys.argv[2:] == ["--offline"]
    require(
        not git("status", "--porcelain", "--untracked-files=no"),
        "commit tracked changes before acceptance",
    )
    snap = OUT / "snapshot"
    if offline:
        from artifacts import fixture, snapshot_info

        snap.mkdir()
        cases = {}
        lines = (ROOT / "fixtures/expected.rows").read_text().splitlines()
        for case, line in zip(FULL, lines, strict=True):
            path = snap / (case + ".json")
            save(path, fixture(case, json.loads(line)))
            cases[case] = sha(path)
        save(snap / "snapshot.json", dict(**snapshot_info(), cases=cases))
    else:
        compose("config")
        database("snapshot", LEGACY)
        database("repeat", LEGACY)
        database("target-sql", ROOT / "examples/target")
    sid = sha(snap / "snapshot.json")
    if not offline:
        require(sid == sha(OUT / "repeat/snapshot.json"), "snapshot repeat")
    for case, ids in zip(FULL, [[42], [], [44], [45, 47, 49]], strict=True):
        rows = read(snap / (case + ".json"))["query"]["items"]
        require([r["item_id"] for r in rows] == ids, case)
        if case == "boundary":
            require(rows[0]["bin"] is None and rows[0]["due"] == CLOCK, case)
    require(
        (REF / SQL).read_bytes() == (ROOT / "examples/target" / SQL).read_bytes(),
        "template migration",
    )
    pascal_contract(snap)
    base = ["--snapshot", snap, "--snapshot-id", sid]
    for label in ["legacy", "replay"]:
        verify(label, ["baseline", *base])
    golden = OUT / "legacy"
    gid = sha(golden / "golden.json")
    require(gid == sha(OUT / "replay/golden.json"), "baseline repeat")
    for folder in [snap, golden]:
        for p in folder.rglob("*"):
            p.chmod(0o555 if p.is_dir() else 0o444)
        folder.chmod(0o555)
    run = ["run", *base, "--golden", golden, "--baseline-id", gid, "--target", REF]
    for case in FULL:
        require(
            (golden / case / "trace.jsonl").read_bytes()
            == (ROOT / "fixtures" / (case + ".jsonl")).read_bytes(),
            case + " historical trace",
        )
    candidate = [ROOT / "examples/target" if v == REF else v for v in run]
    for suite in ["quick", "full"]:
        verify(suite, [*candidate, "--suite", suite])
    require(set(QUICK) < set(FULL), "subset")
    verify(
        "stdout-only",
        [ROOT / "testing/stdout-only" if arg == REF else arg for arg in run],
        "missing trace",
    )
    for case in FULL:
        folder = OUT / "stdout-only" / case
        require(
            (folder / "trace.jsonl").read_bytes() == b""
            and read(folder / "exit.json") == 0,
            case,
        )
        require(
            (folder / "stdout.log").read_bytes()
            == (OUT / "full" / case / "trace.jsonl").read_bytes(),
            case + " diagnostics",
        )
    failures = {
        "protocol": "protocol",
        "parameter": "mismatch",
        "missing": "missing TX",
        "extra": "extra TX",
        "order": "order",
        "procedure": "exception",
        "batch": "exception",
        "unknown": "exception",
        "exception": "exception",
        "silent": "missing trace",
        "exit": "exit",
        "timeout": "timeout",
    }
    for mode, kind in failures.items():
        args = [*run, "--suite", "quick", "--variant", mode]
        if mode == "timeout":
            args += ["--timeout", "2"]
        diffs = verify(mode, args, kind)
        if mode in ["procedure", "batch", "unknown", "exception"]:
            message = {
                "procedure": "unknown procedure",
                "batch": "parameter mismatch",
                "unknown": "unknown TX",
                "exception": "test exception",
            }[mode]
            require(message in (OUT / mode / "normal/raw.log").read_text(), mode)
        if mode == "exit":
            require(diffs["normal"]["actual"] == 17, mode)
    verify("empty-suite", [*run, "--suite", ""], "validation")
    verify("wrong-snapshot", [("0" * 64 if v == sid else v) for v in run], "validation")
    verify("wrong-baseline", [("0" * 64 if v == gid else v) for v in run], "validation")
    for folder, path in [
        (snap, "boundary.json"),
        (snap, "snapshot.json"),
        (golden, "boundary/trace.jsonl"),
        (golden, "golden.json"),
    ]:
        for action in ["remove", "corrupt"]:
            label = action + "-" + Path(path).name
            temp = OUT / ("copy-" + label)
            shutil.copytree(folder, temp)
            file = temp / path
            file.parent.chmod(0o755)
            file.unlink()
            if action == "corrupt":
                if path == "boundary.json":
                    data = read(folder / path)
                    data["query"]["items"][0]["bin"] = "Z"
                    save(file, data)
                else:
                    file.write_bytes(b"{}")
            verify(label, [temp if v == folder else v for v in run], "validation")
    require(
        difference(True, 1) and difference(1, 1.0) and difference(None, []), "types"
    )
    require(
        sha(golden / "golden.json") == gid and sha(snap / "snapshot.json") == sid,
        "input modified",
    )
    verify("final-check", candidate)
    save(
        OUT / "gate.json",
        dict(
            status="passed",
            offline=offline,
            stdout_only="rejected",
            snapshot_id=sid,
            baseline_id=gid,
            revision=git("rev-parse", "HEAD"),
            expected_failures=failures,
            full=FULL,
            quick=QUICK,
        ),
    )
    print((OUT / "gate.json").read_text())


if __name__ == "__main__":
    main()
