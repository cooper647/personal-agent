"""Best-effort audit-hook sandbox for user skills.

This is not a container.  It blocks network/subprocess/ctypes and restricts
file reads/writes to the task workspace and Python installation.  Production
deployments should still run user skills in a no-network container.
"""
from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path


def _within(target: Path, roots: list[Path]) -> bool:
    for root in roots:
        try:
            target.relative_to(root)
            return True
        except ValueError:
            continue
    return False


def main() -> None:
    outputs = Path(os.environ["AGENT_SKILL_OUTPUTS"]).resolve()
    workspace = Path(
        os.environ.get("AGENT_SKILL_WORKSPACE", str(outputs.parent))
    ).resolve()
    script = Path(sys.argv[1]).resolve()
    read_roots = [
        workspace,
        script.parent,
        Path(sys.prefix).resolve(),
        Path(sys.base_prefix).resolve(),
    ]
    if os.name == "nt":
        read_roots.append(Path(os.environ.get("SYSTEMROOT", r"C:\Windows")).resolve())

    blocked_events = {
        "socket.socket",
        "socket.connect",
        "socket.getaddrinfo",
        "socket.gethostbyname",
        "socket.gethostbyaddr",
        "socket.bind",
        "socket.sendto",
        "subprocess.Popen",
        "os.system",
        "os.exec",
        "os.spawn",
        "os.posix_spawn",
        "ctypes.dlopen",
        "ctypes.dlsym",
    }

    def audit(event: str, args: tuple) -> None:
        if event in blocked_events:
            raise PermissionError(f"skill sandbox blocked: {event}")
        if event != "open":
            return
        path = args[0] if args else None
        mode = args[1] if len(args) > 1 else "r"
        if isinstance(path, int):
            return
        try:
            target = Path(os.fsdecode(path)).resolve()
        except Exception:
            return
        if isinstance(mode, str):
            writing = any(flag in mode for flag in "wax+")
        elif isinstance(mode, int):
            writing = bool(
                mode
                & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND)
            )
        else:
            writing = False
        if writing:
            if not _within(target, [workspace]):
                raise PermissionError(f"skill sandbox blocked write: {target}")
        elif not _within(target, read_roots):
            raise PermissionError(f"skill sandbox blocked read: {target}")

    sys.addaudithook(audit)
    try:
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # pragma: no cover - platform dependent
        pass
    sys.path.insert(0, str(script.parent))
    sys.argv = [str(script)]
    runpy.run_path(str(script), run_name="__main__")


if __name__ == "__main__":
    main()
