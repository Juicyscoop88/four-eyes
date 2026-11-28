"""Security checks of the change, deterministic: the security lead's "did an agent add a vulnerability?".

Two existing tools, nothing of our own: Semgrep with the official semgrep-rules for Python, pinned to one commit
(the same code gives the same findings, which a model review cannot promise), on the changed lines only; and
pip-audit for a dependency the change adds or moves. Only the rules Semgrep marks ERROR count: its WARNINGs
(a missing timeout, an unchecked call) are noise at a gate. On the strictest tier a finding blocks; elsewhere it
is a question for a person.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from foureyes.config import Factory
from foureyes.diff import changed_lines, git

SEMGREP = "semgrep==1.187.0"
PIP_AUDIT = "pip-audit==2.10.1"
RULES = "https://github.com/semgrep/semgrep-rules"
RULES_AT = "a5ad1714f00c9f7fde980cab0ea1d6dc6d414fd2"
DEPENDENCY_FILES = re.compile(r"(^|/)(pyproject\.toml|requirements[^/]*\.txt|setup\.py|setup\.cfg)$")


@dataclass
class Finding:
    where: str  # path:line, or the package for a dependency
    rule: str
    message: str


def rules_dir() -> Path:
    """The Python rules of semgrep-rules at the pinned commit, fetched once per machine."""
    home = Path.home() / ".cache" / "four-eyes" / f"semgrep-rules-{RULES_AT[:12]}"
    if not (home / "python").is_dir():
        home.mkdir(parents=True, exist_ok=True)
        for cmd in (["init", "-q"], ["remote", "add", "origin", RULES], ["sparse-checkout", "set", "python"],
                    ["fetch", "-q", "--depth", "1", "origin", RULES_AT], ["checkout", "-q", "FETCH_HEAD"]):
            subprocess.run(["git", *cmd], cwd=home, check=True, capture_output=True)
    return home / "python"


def code(factory: Factory, base: str, files: list[str]) -> list[Finding]:
    """Semgrep's ERROR findings on the lines this change touched."""
    lines = {f: changed_lines(factory.root, base, f) for f in files
             if f.endswith(".py") and factory.is_source(f) and (factory.root / f).exists()}
    if not lines:
        return []
    out = subprocess.run(["uvx", SEMGREP, "scan", "--config", str(rules_dir()), "--json", "--quiet",
                          "--metrics=off", "--severity=ERROR", *lines], cwd=factory.root, capture_output=True,
                         text=True, check=False)
    data = json.loads(out.stdout or "{}")
    if out.returncode not in (0, 1) or "results" not in data:
        raise RuntimeError(f"semgrep failed: {(out.stderr or out.stdout).strip()[-400:]}")
    return [
        Finding(f"{r['path']}:{r['start']['line']}", r["check_id"].rsplit(".", 1)[-1],
                " ".join(r["extra"]["message"].split())[:300])
        for r in data["results"] if r["start"]["line"] in lines.get(r["path"], set())
    ]


def dependencies(factory: Factory, base: str, files: list[str]) -> list[Finding]:
    """Known vulnerabilities (pip-audit) of the packages the change names in a dependency file."""
    named = set()
    for f in files:
        if DEPENDENCY_FILES.search(f) and (factory.root / f).exists():
            text = (factory.root / f).read_text().splitlines()
            for n in changed_lines(factory.root, base, f):
                if m := re.search(r"[\"']?([A-Za-z0-9][A-Za-z0-9._-]*)\s*(\[|[<>=!~]|[\"',]|$)", text[n - 1].strip()):
                    named.add(m.group(1).lower().replace("_", "-"))
    if not named:
        return []
    purelib = subprocess.run([factory.python, "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"],
                             capture_output=True, text=True, check=True).stdout.strip()
    out = subprocess.run(["uvx", PIP_AUDIT, "--path", purelib, "-f", "json", "--progress-spinner", "off"],
                         capture_output=True, text=True, check=False)
    data = json.loads(out.stdout or "{}")
    return [
        Finding(d["name"], v["id"], f"{d['name']} {d['version']}: {v.get('description', '')[:200]}".strip())
        for d in data.get("dependencies", []) if d["name"].lower() in named for v in d.get("vulns", [])
    ]


def check(factory: Factory, base: str, files: list[str]) -> list[Finding]:
    if not factory.sast:
        return []
    git(factory.root, "rev-parse", base)  # a base that does not exist fails here, not as "no findings"
    return code(factory, base, files) + dependencies(factory, base, files)
