"""The pull request's code runs in a cage: no network, no reads of the home folder, writes only in the gate's copy.

The gate runs code it has not reviewed: the change's tests and every injected fault. Without a cage that code ran
next to the factory's key and could send anything anywhere. The cage is Anthropic's Sandbox Runtime (`srt`, the
one Claude Code uses: Seatbelt on macOS, bubblewrap on Linux), not one of our own.
"""

from __future__ import annotations

import functools
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

INSTALL = ("npm install -g @anthropic-ai/sandbox-runtime@0.0.83 "
           "(on Linux also bubblewrap, socat and ripgrep; Ubuntu 24.04: "
           "sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0)")


@functools.cache
def python_homes(python: str) -> tuple[str, ...]:
    """Where the project's interpreter and its packages live: they stay readable inside the cage."""
    out = subprocess.run([python, "-c", "import sys; print(sys.prefix); print(sys.base_prefix)"],
                         capture_output=True, text=True, check=True).stdout.split()
    return tuple(dict.fromkeys(out))


def settings(workdir: Path, root: Path, python: str) -> dict:
    return {
        "network": {"allowedDomains": [], "deniedDomains": []},  # an empty list: no network at all
        "filesystem": {
            "denyRead": ["~"],
            "allowRead": [str(workdir), str(root), *python_homes(python)],
            "allowWrite": [str(workdir), tempfile.gettempdir()],
            "denyWrite": [],
        },
    }


def wrap(factory, workdir: Path, cmd: list[str]) -> list[str]:
    """cmd as the gate runs it: in the cage when factory.yaml says `sandbox: true`."""
    if not factory.sandbox:
        return cmd
    srt = shutil.which("srt")
    if not srt:
        raise SystemExit(f"factory.yaml says sandbox: true, but srt is not installed here: {INSTALL}")
    # srt reads its settings once, before the code starts; the caller removes the file afterwards (`done`).
    with tempfile.NamedTemporaryFile("w", suffix=".json", prefix="gate-sandbox-", delete=False) as f:
        json.dump(settings(workdir, factory.root, factory.python), f)
    return [srt, "--settings", f.name, *cmd]


def done(cmd: list[str]) -> None:
    if len(cmd) > 2 and cmd[1] == "--settings":
        Path(cmd[2]).unlink(missing_ok=True)
