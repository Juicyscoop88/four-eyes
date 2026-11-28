"""Blind tests for a change written by hand, written once and kept in the pull request.

Found on a real pull request: the gate wrote new blind tests on every run, so the same code was blocked, then
passed, then blocked again. Now the gate's tester writes them once per spec, closes its own gaps the way the
autopilot does, and commits them as the tester. Every later run checks the same tests; a new set comes only
when the spec changes.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import subprocess
from pathlib import Path

from foureyes import agents
from foureyes.config import Factory
from foureyes.diff import changed_files, diff_text, git

NAME = "this_change"
# The first line of a tester's file: the spec it was written from and a signature only CI can make. Anyone can put
# tests in tests/blind or commit as "tester agent"; only the factory holds the key, a secret of the repo.
SIG = "# Four Eyes tester:"
KEY = "FOUREYES_KEY"


def spec_id(task: str) -> str:
    return hashlib.sha256(task.strip().encode()).hexdigest()[:12]


def body_of(text: str) -> str:
    return text.split("\n", 1)[1] if text.startswith(SIG) and "\n" in text else ("" if text.startswith(SIG) else text)


def signature(body: str) -> str | None:
    key = os.environ.get(KEY)
    return hmac.new(key.encode(), body.encode(), hashlib.sha256).hexdigest()[:32] if key else None


def sign(path: Path, sid: str = "-") -> None:
    body = body_of(path.read_text())
    path.write_text(f"{SIG} spec {sid} sig {signature(body) or 'none'}\n{body}")


def attested(path: Path) -> bool | None:
    """True: the factory's tester wrote it. False: someone else did (or changed it). None: no key here to tell."""
    if not os.environ.get(KEY):
        return None
    text = path.read_text()
    first = text.split("\n", 1)[0]
    m = re.match(rf"{re.escape(SIG)} spec \S+ sig (\S+)$", first)
    return bool(m) and hmac.compare_digest(m.group(1), signature(body_of(text)) or "")


def independent(factory: Factory, root: Path, files: list[str]) -> list[str]:
    """The tester's files of a change that count as independent: attested, or (with no key) all of them."""
    return [f for f in files if factory.suite_of(f) == "tester" and (root / f).is_file()
            and attested(root / f) is not False]


def pin(factory: Factory, base: str, task: str | None, requested_by: str, log=print, max_rounds: int = 2) -> list[str]:
    """Write and commit the gate's blind tests for this spec, unless the change already has them.
    Returns the commits' files (empty when nothing was needed)."""
    from foureyes.check import check

    root = factory.root
    files = changed_files(root, base)
    rel = f"{factory.suites['tester']}/test_{NAME}.py"
    target = root / rel
    if not task or not any(factory.is_source(f) for f in files):
        return []
    if [f for f in independent(factory, root, files) if f != rel]:
        return []  # the change brings the factory's own blind tests (the autopilot's)
    sid = spec_id(task)
    if target.exists() and target.read_text().startswith(f"{SIG} spec {sid} ") and attested(target) is not False:
        log("gate: the blind tests for this spec are already in the pull request")
        return []

    log("gate: no blind tests for this spec yet, the tester writes them without seeing the code")
    run, written = agents.write_blind_tests(factory, task, NAME, fresh=True)
    if not written:
        log(f"gate: the tester wrote no tests. Its answer: {run.result}")
        return []
    commit(factory, sid, requested_by, "Blind tests from the spec (the tester never saw the code)")
    for rnd in range(1, max_rounds + 1):
        res = check(factory, base, task, False, log=lambda m: None)
        if res.failures or not res.survivors or res.score >= res.mutation_min:
            break  # failing tests are the author's to answer; a met score needs nothing more
        gaps = agents.explain_gaps(factory, task, diff_text(root, base),
                                   [f"{m.id}: {m.path}:{m.line} {m.description}" for m in res.survivors])
        behaviors = [g["behavior"] for g in gaps.gaps if not g.get("equivalent") and g.get("behavior")]
        log(f"gate: round {rnd}, score {res.score:.0%}: the tester adds tests for {len(behaviors)} behaviors")
        if not behaviors:
            break
        agents.write_blind_tests(factory, task, NAME, behaviors)
        commit(factory, sid, requested_by, f"Blind tests for what the gate found untested (round {rnd})")
    return [rel]


def commit(factory: Factory, sid: str, requested_by: str, message: str) -> None:
    root = factory.root
    target = root / factory.suites["tester"] / f"test_{NAME}.py"
    sign(target, sid)
    git(root, "add", str(target.relative_to(root)))
    subprocess.run(
        ["git", "-c", "user.name=tester agent", "-c", "user.email=tester@four-eyes.local", "commit", "-q", "-m",
         f"{message}\n\nFactory-Role: tester\nRequested-by: {requested_by}"],
        cwd=root, check=True,
    )
