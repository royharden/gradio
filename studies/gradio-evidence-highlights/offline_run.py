"""Linux/WSL-only test launcher. No firewall or user configuration changes."""
import ctypes
import errno
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile


def deny_network():
    lib = ctypes.CDLL("libseccomp.so.2", use_errno=True)
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32,
                                    ctypes.c_int, ctypes.c_uint]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    context = lib.seccomp_init(0x7FFF0000)  # SCMP_ACT_ALLOW
    if not context:
        raise RuntimeError("seccomp_init failed")
    try:
        for name in ("connect", "bind", "listen", "sendto", "sendmsg",
                     "sendmmsg", "io_uring_setup"):
            number = lib.seccomp_syscall_resolve_name(name.encode())
            if number < 0:
                raise RuntimeError(f"unknown syscall: {name}")
            if lib.seccomp_rule_add(context, 0x00050000 | errno.EPERM,
                                    number, 0) != 0:
                raise RuntimeError(f"cannot deny {name}")
        if lib.seccomp_load(context) != 0:
            raise RuntimeError("seccomp_load failed")
    finally:
        lib.seccomp_release(context)


def probe():
    for family, address in ((socket.AF_INET, ("127.0.0.1", 9)),
                            (socket.AF_INET6, ("::1", 9))):
        for operation in ("connect", "bind"):
            with socket.socket(family) as sock:
                try:
                    getattr(sock, operation)(address)
                except OSError as exc:
                    if exc.errno != errno.EPERM:
                        raise RuntimeError(f"not policy denial: {exc}") from exc
                    print(f"DENIED {family.name} {operation}: EPERM", flush=True)
                else:
                    raise RuntimeError(f"{operation} unexpectedly permitted")


def main():
    root = Path(__file__).resolve().parent
    if sys.argv[1:] == ["--probe-child"]:
        probe()
        return 0
    probe_only = sys.argv[1:] == ["--probe-only"]
    if sys.argv[1:] not in ([], ["--probe-only"]):
        raise SystemExit("usage: offline_run.py [--probe-only]")
    with tempfile.TemporaryDirectory(prefix="isolated-", dir=root) as folder:
        home = Path(folder)
        # Allowlist, rather than inheriting API tokens, proxy settings or credentials.
        os.environ.clear()
        os.environ.update({
            "PATH": str(Path(sys.executable).parent) + ":/usr/bin:/bin",
            "HOME": folder, "TMPDIR": folder, "LANG": "C.UTF-8",
            "XDG_CACHE_HOME": str(home / "cache"),
            "XDG_CONFIG_HOME": str(home / "config"),
            "XDG_DATA_HOME": str(home / "data"),
            "HF_HOME": str(home / "hf"),
            "HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1",
            "GRADIO_ANALYTICS_ENABLED": "False",
            "GRADIO_TEMP_DIR": str(home / "gradio"),
            "MPLCONFIGDIR": str(home / "mpl"),
            "PYTHONDONTWRITEBYTECODE": "1",
        })
        deny_network()
        probe()
        # exec'd descendant proves the kernel filter survives process creation.
        subprocess.run([sys.executable, "-B", __file__, "--probe-child"],
                       check=True, close_fds=True)
        if probe_only:
            return 0
        return subprocess.run([sys.executable, "-B", "-m", "unittest", "-v",
                               "test_evidence"], cwd=root, close_fds=True).returncode


if __name__ == "__main__":
    raise SystemExit(main())
