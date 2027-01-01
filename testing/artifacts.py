import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
LEGACY = ROOT / "examples/simple-transaction"
SQL = "db/migrations/001.sql"
CLOCK = "2025-01-01T00:00:00Z"
FULL = ["normal", "empty", "boundary", "multi"]
QUICK = ["normal", "multi"]
IMAGE = (
    "postgres@sha256:f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d"
)
TX = {name: {"success": True} for name in ["HoldItem", "ReleaseItem"]}


def require(test, message):
    if not test:
        raise ValueError(message)


def encode(value):
    return (
        json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n"
    ).encode()


def save(path, value):
    path.write_bytes(encode(value))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    return digest(path.read_bytes())


def git(*args, cwd=ROOT):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def revision(path):
    rel = path.relative_to(ROOT)
    commit = git("log", "-1", "--format=%H", "--", str(rel))
    require(
        commit
        and subprocess.check_output(["git", "show", commit + ":" + str(rel)], cwd=ROOT)
        == path.read_bytes(),
        f"uncommitted {rel}",
    )
    return commit


def snapshot_info():
    return dict(
        schema_version=1,
        source="synthetic-postgres",
        image=IMAGE,
        seed=42,
        fixed_clock=CLOCK,
        query_contract_version=1,
        order_by="item_id ASC",
        sql_revision=revision(LEGACY / SQL),
        sql_sha256=sha(LEGACY / SQL),
        seed_sha256=sha(ROOT / "synthetic-data/seed.sql"),
        capture_sha256=sha(ROOT / "synthetic-data/capture.sql"),
    )


def fixture(case, rows):
    require(isinstance(rows, list), "expected array")
    last = 0
    for r in rows:
        require(
            set(r) == {"item_id", "held", "due", "bin"}
            and type(r["item_id"]) is int
            and last < r["item_id"] <= 2147483647
            and type(r["held"]) is bool
            and (r["bin"] is None or isinstance(r["bin"], str))
            and r["due"] <= CLOCK,
            "row contract",
        )
        last = r["item_id"]
    return dict(
        case_id=case,
        version=1,
        sql_revision=revision(LEGACY / SQL),
        query=dict(
            name="public.list_due",
            parameters=dict(batch=case, at_time=CLOCK),
            items=rows,
        ),
        tx=TX,
    )


def capture(out):
    sql = (ROOT / "synthetic-data/capture.sql").read_bytes()
    lines = subprocess.check_output(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "db",
            "psql",
            "-XqAt",
            "-U",
            "snapshot_reader",
            "-d",
            "warehouse",
            "-v",
            "ON_ERROR_STOP=1",
            "-v",
            "clock=" + CLOCK,
        ],
        cwd=ROOT,
        input=sql,
        timeout=15,
    ).splitlines()
    require(
        json.loads(lines[0])
        == ["snapshot_reader", "on", "repeatable read", "160016", False, True],
        "DB version, privileges or isolation",
    )
    save(out / "permissions.json", json.loads(lines[0]))
    require(
        json.loads(lines[1]) == (LEGACY / SQL).read_text().split("$$")[1],
        "procedure definition mismatch",
    )
    cases = {}
    for case, line in zip(FULL, lines[2:], strict=True):
        path = out / (case + ".json")
        save(path, fixture(case, json.loads(line)))
        path.chmod(0o444)
        cases[case] = sha(path)
    manifest = out / "snapshot.json"
    save(manifest, dict(**snapshot_info(), cases=cases))
    print(sha(manifest))


def load_snapshot(folder, pin):
    path = folder / "snapshot.json"
    require(sha(path) == pin, "snapshot ID mismatch")
    cases = {}
    for case in FULL:
        p = folder / (case + ".json")
        cases[case] = sha(p)
        data = json.loads(p.read_bytes())
        require(
            p.read_bytes() == encode(fixture(case, data["query"]["items"])),
            f"invalid fixture {case}",
        )
    require(
        path.read_bytes() == encode(dict(**snapshot_info(), cases=cases)),
        "fixture hash or snapshot metadata mismatch",
    )
