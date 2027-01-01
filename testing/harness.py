import argparse
import os
import json
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from artifacts import (
    ROOT,
    LEGACY,
    FULL,
    QUICK,
    SQL,
    IMAGE,
    TX,
    capture,
    load_snapshot,
    require,
    git,
    revision,
    encode,
    save,
    sha,
)
from comparator import read_trace, compare
from runner import build, execute, runtime_hash


def versions(pin):
    paths = [
        "migration-test",
        "testing/harness.py",
        "testing/artifacts.py",
        "testing/runner.py",
        "testing/broker.py",
        "testing/comparator.py",
        "libraries/pascal/Warehouse.pas",
        "libraries/csharp/Warehouse.cs",
        "libraries/csharp/Probe.csproj",
        "knowledge-base/api-mapping.json",
        "global.json",
        "NuGet.Config",
    ]

    return dict(
        executor=os.getenv("LAB_EXECUTOR", "docker"),
        ci_components={
            p: sha(ROOT / p) for p in ["testing/isolated.py", "ci/confine.py"]
        }
        if os.getenv("LAB_EXECUTOR") == "confined"
        else {},
        snapshot_id=pin,
        legacy_commit=revision(LEGACY / "Main.pas"),
        legacy_sha256=sha(LEGACY / "Main.pas"),
        sql_revision=revision(LEGACY / SQL),
        sql_sha256=sha(LEGACY / SQL),
        harness_version=2,
        trace_source="harness-fifo-v1",
        comparator_version=1,
        contract_version=1,
        mock_version=2,
        suite_version=1,
        fpc="3.2.2",
        sdk="10.0.116",
        runtime="10.0.16",
        runtime_sha256=runtime_hash(),
        image=IMAGE,
        components={p: sha(ROOT / p) for p in paths},
    )


def target_info(target):
    commit = git("rev-parse", "HEAD", cwd=target)
    for path in ["Program.cs", SQL]:
        blob = subprocess.check_output(
            ["git", "show", commit + ":./" + path], cwd=target
        )
        require(blob == (target / path).read_bytes(), f"dirty target {path}")

    return dict(
        target_commit=commit,
        target_sql_sha256=sha(target / SQL),
        target_sha256=sha(target / "Program.cs"),
    )


def case_hashes(folder):
    return {
        case: {
            name: sha(folder / case / name)
            for name in ["trace.jsonl", "raw.log", "exit.json"]
        }
        for case in FULL
    }


def validate_trace(case, events, snapshot):
    q = json.loads((snapshot / (case + ".json")).read_bytes())["query"]
    first = dict(
        case_id=case,
        sequence=1,
        kind="query",
        name=q["name"],
        parameters=q["parameters"],
        response=q["items"],
    )
    require(
        events and encode(events[0]) == encode(first), case + " missing or wrong query"
    )
    for n, event in enumerate(events[1:], 2):
        p = event["parameters"]
        require(
            set(p) == {"item_id", "reason"}
            and type(p["item_id"]) is int
            and isinstance(p["reason"], str),
            "TX parameters",
        )
        expected = dict(
            case_id=case,
            sequence=n,
            kind="tx",
            name=event["name"],
            parameters=p,
            response=TX[event["name"]],
        )
        require(encode(event) == encode(expected), case + " invalid TX")


def golden(folder, pin, meta, snapshot):
    manifest = folder / "golden.json"
    require(sha(manifest) == pin, "Golden ID mismatch")
    require(
        manifest.read_bytes() == encode(dict(**meta, cases=case_hashes(folder))),
        "Golden hash or metadata mismatch",
    )
    traces = {}
    for case in FULL:
        require(
            (folder / case / "exit.json").read_bytes() == encode(0),
            case + " Legacy exit",
        )
        traces[case] = read_trace(folder / case / "trace.jsonl")
        validate_trace(case, traces[case], snapshot)
    return traces


def report(out, info, results):
    failures = {k: v for k, v in results.items() if v}
    save(out / "diff.json", failures)
    summary = dict(
        **info,
        status="failed" if failures else "passed",
        cases=list(results),
        total=len(results),
        passed=len(results) - len(failures),
        failed=len(failures),
    )
    save(out / "summary.json", summary)
    suite = ET.Element(
        "testsuite",
        name="simple-transaction",
        tests=str(len(results)),
        failures=str(len(failures)),
    )
    for case, diff in results.items():
        test = ET.SubElement(suite, "testcase", name=case, classname="migration")
        if diff:
            ET.SubElement(test, "failure", message=diff["type"]).text = json.dumps(diff)
    ET.ElementTree(suite).write(
        out / "junit.xml", encoding="utf-8", xml_declaration=True
    )
    print(summary["status"], out)
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="command", required=True)
    for name in ["capture", "baseline", "run"]:
        p = subs.add_parser(name)
        p.add_argument("--out", type=Path, required=True)
        if name == "capture":
            continue
        p.add_argument("--snapshot", type=Path, required=True)
        p.add_argument("--snapshot-id", required=True)
        p.add_argument("--timeout", type=int, default=10)
        if name == "run":
            p.add_argument("--golden", type=Path, required=True)
            p.add_argument("--baseline-id", required=True)
            p.add_argument("--target", type=Path, required=True)
            p.add_argument("--suite", default="full")
            p.add_argument("--variant", default="ok")
    a = parser.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    if a.command == "capture":
        capture(out)
        return 0
    info = dict(command=a.command, snapshot_id=a.snapshot_id)
    results = {}
    current = "preflight"
    try:
        snapshot = a.snapshot.resolve()
        load_snapshot(snapshot, a.snapshot_id)
        meta = versions(a.snapshot_id)
        info.update(meta)
        target = None
        cases = FULL
        mode = "ok"
        require(0 < a.timeout <= 120, "invalid timeout")
        if a.command == "run":
            info.update(baseline_id=a.baseline_id, suite=a.suite, variant=a.variant)
            cases = {"quick": QUICK, "full": FULL}.get(a.suite, [])
            require(cases and set(cases) <= set(FULL), "empty or unknown suite")
            expected = golden(a.golden, a.baseline_id, meta, snapshot)
            target = a.target.resolve()
            mode = a.variant
            require(
                mode == "ok" or target == ROOT / "testing/reference",
                "test-only variant",
            )
            info.update(target_info(target))
        current = "build"
        with tempfile.TemporaryDirectory() as temp:
            app = build(Path(temp), out, target)
            for case in cases:
                current = case
                folder = out / case
                status = execute(app, folder, snapshot, case, target, mode, a.timeout)
                log = (folder / "raw.log").read_bytes()
                require(
                    (log.startswith(b"uid=12001 landlock=") and b"socket=denied" in log)
                    if os.getenv("LAB_EXECUTOR") == "confined"
                    else log.startswith(b"interfaces=lo uid=65534 endpoint=ro\n"),
                    "isolation check",
                )
                if status != 0:
                    kind = (
                        "timeout"
                        if status == "timeout"
                        else "protocol"
                        if status == "invalid request"
                        else "exception"
                        if b"Exception" in log
                        else "exit"
                    )
                    results[case] = dict(
                        type=kind, expected=0, actual=status, log=case + "/raw.log"
                    )
                    continue
                actual = read_trace(folder / "trace.jsonl")
                if target:
                    results[case] = compare(expected[case], actual)
                else:
                    validate_trace(case, actual, snapshot)
                    results[case] = None
        current = "manifest"
        require(list(results) == cases, "case count")
        if not target and not any(results.values()):
            save(out / "golden.json", dict(**meta, cases=case_hashes(out)))
            info["baseline_id"] = sha(out / "golden.json")
    except Exception as error:
        results[current] = dict(
            type="validation", expected="valid inputs and execution", actual=str(error)
        )
    return report(out, info, results)
