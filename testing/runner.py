import os
from pathlib import Path
import shutil
import subprocess
import uuid
import tempfile
from broker import channel
from artifacts import ROOT, LEGACY, IMAGE, CLOCK, save, require, sha, digest, encode

DOTNET = Path("/usr/lib/dotnet")
RUNTIME = "10.0.16"
LOADER = Path("/lib64/ld-linux-x86-64.so.2").resolve()
LIB = Path("/usr/lib/x86_64-linux-gnu")


def build(work, out, target):
    if target and os.getenv("LAB_EXECUTOR") == "confined":
        from isolated import compile_target

        return compile_target(work, out, target)
    app = work / "app"
    app.mkdir(mode=0o755)
    app.chmod(0o755)
    env = dict(
        os.environ,
        DOTNET_CLI_TELEMETRY_OPTOUT="1",
        DOTNET_CLI_HOME=str(work),
        DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",
        DOTNET_NOLOGO="1",
    )
    if target:
        for path in [
            ROOT / "global.json",
            ROOT / "NuGet.Config",
            target / "Program.cs",
            *(ROOT / "libraries/csharp").glob("*"),
        ]:
            shutil.copy(path, work)
        cmd = [
            "dotnet",
            "build",
            "Probe.csproj",
            "--disable-build-servers",
            "-o",
            app,
            "--configfile",
            "NuGet.Config",
        ]
        require(
            subprocess.check_output(
                ["dotnet", "--version"], cwd=work, env=env, text=True
            ).strip()
            == "10.0.116",
            "SDK",
        )
    else:
        require(
            subprocess.check_output(["fpc", "-iV"], text=True).strip() == "3.2.2", "FPC"
        )
        cmd = [
            "fpc",
            "-vi",
            "-B",
            "-Mdelphi",
            "-Fu" + str(ROOT / "libraries/pascal"),
            "-FU" + str(work),
            "-FE" + str(app),
            LEGACY / "Main.pas",
        ]
    with (out / "build.log").open("wb") as log:
        subprocess.run(
            cmd,
            cwd=work,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=60,
            check=True,
        )
    for path in app.iterdir():
        path.chmod(0o755 if path.name == "Main" else 0o644)
    save(out / "binary.json", {p.name: sha(p) for p in app.iterdir()})
    return app


def runtime_mounts():
    paths = [
        DOTNET / "dotnet",
        DOTNET / "host/fxr" / RUNTIME,
        DOTNET / "shared/Microsoft.NETCore.App" / RUNTIME,
    ]
    mounts = {str(p): str(p).replace(str(DOTNET), "/runtime") for p in paths}
    mounts[str(LOADER)] = "/lib64/ld-linux-x86-64.so.2"
    for name in "libstdc++.so.6 libm.so.6 libgcc_s.so.1 libc.so.6 libz.so.1 libunwind-x86_64.so.8 libunwind.so.8 liblzma.so.5 libzstd.so.1 libnuma.so.1 libbrotlicommon.so.1 libbrotlidec.so.1 libbrotlienc.so.1".split():
        mounts[str((LIB / name).resolve())] = "/deps/" + name
    return mounts


def runtime_hash():
    files = {}
    for source, dest in runtime_mounts().items():
        path = Path(source)
        if path.is_dir():
            for p in path.rglob("*"):
                if p.is_file():
                    files[dest + "/" + str(p.relative_to(path))] = sha(p)
        else:
            files[dest] = sha(path)
    return digest(encode(files))


def execute(app, folder, snapshot, case, target, mode, timeout):
    if os.getenv("LAB_EXECUTOR") == "confined":
        from isolated import replay

        return replay(app, folder, snapshot, case, target, mode, timeout)
    folder.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        inputs = Path(tmp) / "ipc"
        inputs.mkdir()
        inputs.chmod(0o755)
        with channel(inputs, folder, snapshot, case, target) as broker:
            return run_container(
                app, folder, case, target, mode, timeout, inputs, broker
            )


def run_container(app, folder, case, target, mode, timeout, inputs, broker):
    name = "migration-" + uuid.uuid4().hex
    cmd = [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--name",
        name,
        "--network",
        "none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user",
        "65534:65534",
        "--ulimit",
        "core=0",
        "--pids-limit",
        "64",
        "--memory",
        "256m",
        "--cpus",
        "1",
        "--tmpfs",
        "/tmp:size=16m,noexec",
        "--tmpfs",
        "/var/lib/postgresql/data:ro",
        "--entrypoint",
        "/bin/sh",
    ]
    mounts = {str(app): "/app", str(inputs): "/ipc"}
    program = ["/app/Main"]
    if target:
        mounts.update(runtime_mounts())
        cmd += ["-e", "DOTNET_EnableDiagnostics=0"]
        program = ["env", "LD_LIBRARY_PATH=/deps", "/runtime/dotnet", "/app/Probe.dll"]
    for source, dest in mounts.items():
        cmd += ["--mount", f"type=bind,src={source},dst={dest},readonly"]
    guard = """set -eu
test "$(ls /sys/class/net)" = lo
test ! -w /ipc/endpoint
test ! -e /var/run/docker.sock
echo "interfaces=lo uid=$(id -u) endpoint=ro" >&2
exec "$@"
"""
    cmd += [IMAGE, "-c", guard, "runner", *program, "/ipc/endpoint", case, CLOCK, mode]
    with (
        (folder / "raw.log").open("wb") as log,
        (folder / "stdout.log").open("wb") as stdout,
        subprocess.Popen(
            cmd, stdout=stdout, stderr=log, stdin=subprocess.DEVNULL
        ) as proc,
    ):
        try:
            status = broker.wait(proc, timeout)
        except subprocess.TimeoutExpired:
            status = "timeout"
        if status in ("timeout", "invalid request"):
            if proc.poll() is None:
                proc.kill()
            subprocess.run(
                ["docker", "rm", "-f", name], capture_output=True, timeout=15
            )
    save(folder / "exit.json", status)
    return status
