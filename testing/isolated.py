"""Restricted build and replay backend for the central Docker executor."""

import os, subprocess, signal, shutil, sys, tempfile
from pathlib import Path
from broker import channel
from artifacts import ROOT, CLOCK, save, require, sha


def invoke(uid, inputs, cmd, timeout, stdout, stderr, broker=None):
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        os.chown(tmp, uid, uid)
        proc = subprocess.Popen(
            [sys.executable, "-I", ROOT / "ci/confine.py", str(uid), tmp, inputs, *cmd],
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            env={},
            stdout=stdout,
            stderr=stderr,
        )
        try:
            status = broker.wait(proc, timeout) if broker else proc.wait(timeout)
        except subprocess.TimeoutExpired:
            status = "timeout"
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
        if uid == 12000 and status == 0:
            result = Path(tmp) / "Probe.dll"
            require(result.is_file() and not result.is_symlink(), "no compiled dll")
            shutil.copyfile(result, inputs / "Probe.dll")
        return status


def compile_target(work, out, target):
    require(
        subprocess.check_output(["dotnet", "--version"], text=True).strip()
        == "10.0.116",
        "SDK",
    )
    work.chmod(0o755)
    src = work / "src"
    src.mkdir(mode=0o755)
    for path in [target / "Program.cs", ROOT / "libraries/csharp/Warehouse.cs"]:
        shutil.copyfile(path, src / path.name)
    (src / "Imports.cs").write_text(
        "".join(
            "global using System." + ns + ";"
            for ns in [
                "IO",
                "Linq",
                "Collections.Generic",
                "Threading",
                "Threading.Tasks",
            ]
        )
        + "global using System;"
    )
    for path in src.iterdir():
        path.chmod(0o444)
    refs = Path("/usr/lib/dotnet/packs/Microsoft.NETCore.App.Ref/10.0.16/ref/net10.0")
    cmd = [
        "dotnet",
        "/usr/lib/dotnet/sdk/10.0.116/Roslyn/bincore/csc.dll",
        "-noconfig",
        "-nostdlib+",
        "-deterministic",
        "-nullable:enable",
        "-out:Probe.dll",
        *["-r:" + str(p) for p in sorted(refs.glob("*.dll"))],
        *sorted(src.glob("*.cs")),
    ]
    with (out / "build.log").open("wb") as log:
        require(invoke(12000, src, cmd, 60, log, subprocess.STDOUT) == 0, "csc failed")
    app = work / "app"
    app.mkdir()
    shutil.move(src / "Probe.dll", app / "Probe.dll")
    save(
        app / "Probe.runtimeconfig.json",
        dict(
            runtimeOptions=dict(
                tfm="net10.0",
                rollForward="Disable",
                framework=dict(name="Microsoft.NETCore.App", version="10.0.16"),
            )
        ),
    )
    save(out / "binary.json", {p.name: sha(p) for p in app.iterdir()})
    return app


def replay(app, folder, snapshot, case, target, mode, timeout):
    folder.mkdir()
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        inputs = Path(tmp)
        inputs.chmod(0o755)
        for path in app.iterdir():
            shutil.copyfile(path, inputs / path.name)
            (inputs / path.name).chmod(0o555 if path.name == "Main" else 0o444)
        cmd = ["dotnet", inputs / "Probe.dll"] if target else [inputs / "Main"]
        with (
            (folder / "raw.log").open("wb") as log,
            (folder / "stdout.log").open("wb") as stdout,
            channel(inputs, folder, snapshot, case, target) as broker,
        ):
            status = invoke(
                12001,
                inputs,
                [*cmd, inputs / "endpoint", case, CLOCK, mode],
                timeout,
                stdout,
                log,
                broker,
            )
    save(folder / "exit.json", status)
    return status
