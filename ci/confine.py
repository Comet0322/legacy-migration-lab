"""Linux x86-64, Landlock ABI >= 3 and libseccomp. Fail closed."""

import ctypes as C
import os, resource, socket, sys
from pathlib import Path

lib = C.CDLL(None, use_errno=True)
sc = C.CDLL("libseccomp.so.2")
sc.seccomp_init.restype = C.c_void_p


def check(ret):
    if ret < 0:
        raise OSError(C.get_errno(), str(ret))
    return ret


class Rule(C.Structure):
    _layout_ = "ms"
    _pack_ = 1
    _fields_ = [("access", C.c_uint64), ("parent", C.c_int)]


def enter(uid, scratch, inputs):
    os.setgroups([])
    os.setgid(uid)
    os.setuid(uid)
    os.umask(0o077)
    os.chdir(scratch)
    for key, value in [
        (resource.RLIMIT_CORE, 0),
        (resource.RLIMIT_NPROC, 128),
        (resource.RLIMIT_FSIZE, 32 << 20),
        (resource.RLIMIT_CPU, 40),
    ]:
        resource.setrlimit(key, (value, value))
    check(lib.prctl(38, 1, 0, 0, 0))
    abi = check(lib.syscall(444, 0, 0, 1))
    if abi < 3:
        raise RuntimeError("Landlock ABI")
    mask = C.c_uint64((1 << 15) - 1)
    fd = check(lib.syscall(444, C.byref(mask), 8, 0))

    def allow(path, bits):
        f = os.open(path, os.O_PATH | os.O_CLOEXEC)
        check(lib.syscall(445, fd, 1, C.byref(Rule(bits, f)), 0))
        os.close(f)

    for path in ["/proc/self", "/usr", *inputs]:
        allow(path, 13)
    if uid == 12001:
        calls = Path(inputs[0]) / "endpoint.calls"
        if not calls.is_fifo():
            raise RuntimeError("missing request pipe")
        allow(calls, 2)
    for path in [
        "/etc/ld.so.cache",
        "/etc/passwd",
        "/etc/os-release",
        "/proc/cpuinfo",
        "/proc/meminfo",
        "/proc/self/status",
        "/proc/self/cmdline",
        "/proc/self/maps",
        "/proc/self/stat",
        "/dev/random",
        "/dev/urandom",
    ]:
        if Path(path).exists():
            allow(path, 4)
    allow("/dev/null", 6)
    allow(scratch, mask.value & ~1)
    check(lib.syscall(446, fd, 0))
    os.close(fd)
    ctx = C.c_void_p(sc.seccomp_init(0x7FFF0000))
    for call in "socket connect bind listen accept accept4 sendto sendmsg sendmmsg io_uring_setup ptrace process_vm_readv process_vm_writev setsid setpgid".split():
        nr = check(sc.seccomp_syscall_resolve_name(call.encode()))
        check(sc.seccomp_rule_add(ctx, 0x50001, nr, 0))
    check(sc.seccomp_load(ctx))
    for domain in [socket.AF_INET, socket.AF_INET6, socket.AF_UNIX]:
        try:
            socket.socket(domain)
        except PermissionError:
            continue
        raise RuntimeError("socket allowed")
    for path in ["/etc/hosts", "/proc/1/environ"]:
        try:
            open(path, "rb")
        except PermissionError:
            continue
        raise RuntimeError("read allowed")
    print(
        f"uid={uid} landlock={abi} socket=denied inet6=denied unix=denied private=denied",
        file=sys.stderr,
        flush=True,
    )


if __name__ == "__main__":
    uid, work, inputs, *cmd = sys.argv[1:]
    enter(int(uid), work, [inputs])
    os.execvpe(
        cmd[0],
        cmd,
        dict(
            PATH="/usr/bin:/bin",
            HOME=work,
            TMPDIR=work,
            DOTNET_EnableDiagnostics="0",
            DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1",
            DOTNET_CLI_TELEMETRY_OPTOUT="1",
            DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",
            DOTNET_NOLOGO="1",
            DOTNET_PROCESSOR_COUNT="2",
        ),
    )
