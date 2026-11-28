"""Tests of the gate itself (not a suite the gate measures)."""

import json
from pathlib import Path

from foureyes.agents import stub_source
from foureyes.check import rule_of
from foureyes.config import load
from foureyes.hooks import pre_tool_use
from foureyes.mutation import mutants_of
from foureyes.tests import Failure

ROOT = Path(__file__).resolve().parents[2]
factory = load(ROOT)

CODE = """\
def apply(order, qty):
    \"\"\"Apply a fill.\"\"\"
    if qty > order.remaining or not order.open:
        raise ValueError("no")
    return order.filled + qty
"""


def test_mutants_only_on_changed_lines():
    on_guard = mutants_of("x.py", CODE, {3})
    assert [m.description for m in on_guard] == [
        "`>` became `>=`", "a `not` was removed", "`or` became `and`",
    ]
    assert all(m.line == 3 for m in on_guard)
    assert [m.description for m in mutants_of("x.py", CODE, {4, 5})] == [
        "a `raise` was removed (a guard that no longer guards)", "`+` became `-`",
    ]
    assert mutants_of("x.py", CODE, {1, 2}) == []


def test_stub_keeps_the_interface_and_drops_the_implementation():
    stub = stub_source(CODE)
    assert "def apply(order, qty):" in stub
    assert "Apply a fill." in stub
    assert "raise NotImplementedError()" in stub
    assert "remaining" not in stub


def test_tiers_and_ownership():
    assert factory.tier_of("src/orders/engine.py").name == "money"
    assert factory.tier_of("src/other.py").name == "standard"
    assert factory.tier_of("README.md").name == "low"
    assert factory.is_owned("invariants/orders.yaml")
    assert factory.is_owned("tests/invariants/test_orders.py")
    assert factory.is_owned("tools/foureyes/check.py")
    assert not factory.is_owned("src/orders/engine.py")
    assert factory.suite_of("tests/blind/test_x.py") == "tester"


def test_a_broken_invariant_is_named():
    f = Failure("protected", "test_never_overfilled", "AssertionError: ORD-1: filled 3 of 2")
    assert rule_of(factory, f).statement == "An order is never filled beyond its quantity."
    assert rule_of(factory, Failure("author", "t", "ORD-1: x")) is None


def decision(capsys, tool_input, tool="Edit"):
    import uuid

    path = tool_input.get("file_path")
    if path:  # a path already read in this session: only the rules of owned files and secrets apply
        pre_tool_use(factory, {"tool_name": "Read", "tool_input": {"file_path": path}, "session_id": "t"})
        capsys.readouterr()
    pre_tool_use(factory, {"tool_name": tool, "tool_input": tool_input, "session_id": "t"})
    out = capsys.readouterr().out
    return json.loads(out)["hookSpecificOutput"].get("permissionDecision", "allow") if out else "allow"


def test_the_first_touch_of_a_path_brings_its_rules(capsys):
    import uuid

    session = uuid.uuid4().hex
    read = {"tool_name": "Read", "tool_input": {"file_path": str(ROOT / "src/orders/model.py")}, "session_id": session}
    pre_tool_use(factory, read)
    first = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert "ORD-1" in first and "Company standard: money" in first
    edit = {"tool_name": "Edit", "tool_input": {"file_path": str(ROOT / "src/orders/model.py"), "new_string": "x"},
            "session_id": session}
    pre_tool_use(factory, edit)
    assert capsys.readouterr().out == ""  # read first: the edit goes through, the rules came once
    new = {"tool_name": "Write", "tool_input": {"file_path": str(ROOT / "src/orders/new.py"), "content": "x"},
           "session_id": session}
    pre_tool_use(factory, new)
    out = json.loads(capsys.readouterr().out)["hookSpecificOutput"]
    assert "permissionDecision" not in out and "Company standard: money" in out["additionalContext"]  # a new file: rules, no refusal


def test_hook_keeps_agents_off_owned_files(capsys):
    assert decision(capsys, {"file_path": str(ROOT / "invariants/orders.yaml"), "new_string": "x"}) == "deny"
    assert decision(capsys, {"file_path": str(ROOT / "tests/invariants/test_orders.py")}, "Write") == "deny"
    assert decision(capsys, {"file_path": str(ROOT / "src/orders/engine.py"), "new_string": "x = 1"}) == "allow"
    assert decision(capsys, {"command": "ls"}, "Bash") == "allow"


def test_a_new_owned_file_can_be_drafted_until_it_is_committed(capsys):
    # Setup wrote factory.yaml, saw a wrong line and could not fix it: the file was locked the moment it existed.
    assert decision(capsys, {"file_path": str(ROOT / "invariants/a_new_draft.yaml"), "content": "x"}, "Write") == "allow"
    assert decision(capsys, {"file_path": str(ROOT / "factory.yaml"), "new_string": "x"}) == "deny"


def test_hook_blocks_secrets(capsys):
    key = "AKIA" + "ABCDEFGHIJKLMNOP"
    assert decision(capsys, {"file_path": str(ROOT / "src/x.py"), "content": f"KEY = '{key}'"}, "Write") == "deny"
    pem = "-----BEGIN RSA " + "PRIVATE KEY-----"
    assert decision(capsys, {"file_path": str(ROOT / "src/x.py"), "new_string": pem}) == "deny"
    ref = "KEY = secret('trading-api')"
    assert decision(capsys, {"file_path": str(ROOT / "src/x.py"), "new_string": ref}) == "allow"


def test_mutants_reach_arithmetic_constants_and_rounding():
    code = "x = round(a * b / 10**6, ROUND_HALF_EVEN)\n"
    found = {m.description for m in mutants_of("x.py", code, {1})}
    assert {"`*` became `/`", "`/` became `*`", "`10` became `11`", "`ROUND_HALF_EVEN` became `ROUND_HALF_UP`",
            "the call to `round()` was removed"} <= found
    assert mutants_of("x.py", '"""Doc 6."""\n', {1}) == []


def test_cards_travel_in_the_comment():
    from foureyes.report import cards_from

    cards = [{"where": "a.py:1", "why": "w", "question": "q?", "options": ["keep: x", "reject: y"]}]
    comment = "## FourEyes gate\n...\n<!-- four-eyes-cards " + json.dumps(cards) + " -->\n"
    assert cards_from(comment) == cards
    assert cards_from("no cards") == []


def test_rules_for_names_owners_invariants_and_standards():
    from foureyes.rules import rules_for

    money = rules_for(factory, "src/orders/engine.py")
    assert "tier **money**" in money and "ORD-1" in money and "Money in code" not in money.split("##")[0]
    assert "Company standard: money" in money and "Company standard: basics" in money
    app = rules_for(factory, "apps/recon/page.tsx")
    assert "Company standard: design-system" in app and "Standard: standards/optimistic-ui.md" in app
    assert "ORD-1" not in app
    assert "Owned by people" in rules_for(factory, "invariants/orders.yaml")


def test_assumptions_become_cards():
    from foureyes.check import Result, assumptions_of

    task = "# T\n\n## Assumptions\n\n1. **Total.** With 4 of 10\n   filled, 12 leaves 8.\n2. NaN is rejected.\n\n## Decisions\n"
    assert assumptions_of(task) == ["**Total.** With 4 of 10 filled, 12 leaves 8.", "NaN is rejected."]
    res = Result("b", [], "money")
    res.assumptions = assumptions_of(task)
    assert [c["id"] for c in res.cards()] == ["A1", "A2"]


def test_assumptions_in_any_list_style():
    from foureyes.check import assumptions_of

    task = "## Assumptions\n\n- A1. Limit price.\n- A2. No rounding.\n* 3) Zero fills.\n"
    assert assumptions_of(task) == ["Limit price.", "No rounding.", "Zero fills."]


def test_agents_are_hermetic_with_only_the_servers_factory_yaml_names(tmp_path):
    from foureyes.config import agents

    repo = load(Path(__file__).resolve().parents[2])
    assert repo.models == {"author": "sonnet", "tester": "opus", "reviewer": "sonnet"}
    assert repo.mcp == {"author": ("four-eyes",), "tester": (), "reviewer": ()}
    # A plain model name still works, and a repo adds its own server for one role.
    got = agents({"agents": {"tester": "haiku", "author": {"mcp": ["four-eyes", "gitlab"]}},
                  "mcp": {"gitlab": {"command": "gitlab-mcp"}}})
    assert got["models"]["tester"] == "haiku" and got["mcp"]["tester"] == ()
    assert got["mcp"]["author"] == ("four-eyes", "gitlab") and "gitlab" in got["servers"]


def test_a_role_naming_an_undefined_server_fails_loudly():
    import pytest
    from foureyes.config import agents

    with pytest.raises(ValueError, match="neon"):
        agents({"agents": {"author": {"mcp": ["neon"]}}})


def test_the_testers_open_questions_never_block():
    from foureyes.check import is_open

    assert is_open("tests/blind/test_x.py::test_open_exactly_365_days")
    assert is_open("test_open_rounding[ru-1100]")
    assert not is_open("tests/blind/test_x.py::test_rounds_up_to_next_year")


def test_a_venv_python_is_kept_as_its_link_not_the_system_python_behind_it(tmp_path):
    # uv makes .venv/bin/python a link to the interpreter it was built from. Following that link loses
    # the venv (and its pytest), so the gate saw a broken invariant where the code was fine.
    import shutil
    import sys

    (tmp_path / ".venv" / "bin").mkdir(parents=True)
    (tmp_path / ".venv" / "bin" / "python").symlink_to(sys.executable)
    text = (ROOT / "factory.yaml").read_text()
    (tmp_path / "factory.yaml").write_text(text + "\npython: .venv/bin/python\n")
    for file in yaml_list(text, "rules"):
        (tmp_path / file).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / file, tmp_path / file)
    assert load(tmp_path).python == str(tmp_path / ".venv" / "bin" / "python")


def yaml_list(text: str, key: str) -> list[str]:
    import yaml

    return yaml.safe_load(text).get(key, [])


def test_a_company_standard_ships_with_the_factory_and_an_unknown_one_fails_loudly(tmp_path):
    import pytest
    from foureyes.config import standard

    design = standard(tmp_path, {"paths": ["apps/**"], "company": "design-system"})
    assert design.company and "Design system" in design.text()   # nothing copied into the repo
    with pytest.raises(ValueError, match="design-sytem.*basics, design-system, money"):
        standard(tmp_path, {"paths": ["apps/**"], "company": "design-sytem"})


def small_repo(tmp_path: Path, files: dict[str, str]) -> Path:
    """A git repo with a factory.yaml, the given files committed on `main`."""
    import subprocess

    (tmp_path / "factory.yaml").write_text(
        "owned: [factory.yaml]\nsource: src\n"
        "suites: {author: tests, tester: tests/blind, invariants: tests/invariants}\n"
        "tiers: {money: {paths: ['src/**'], mutation_min: 0.5}, low: {paths: ['**'], mutation_min: 0.0}}\n"
    )
    for path, text in files.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(text)
    for cmd in (["init", "-q", "-b", "main"], ["add", "-A"],
                ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base"]):
        subprocess.run(["git", *cmd], cwd=tmp_path, check=True)
    return tmp_path


def test_a_test_that_failed_before_the_change_is_reported_and_never_blocks(tmp_path):
    # A mature repo often carries a red test nobody fixed yet. It blocked every pull request and sent the
    # autopilot's author off to fix someone else's test (pandas_market_calendars, a time zone test).
    from foureyes.check import check

    root = small_repo(tmp_path, {
        "src/calc.py": "def double(x):\n    return x * 2\n",
        "tests/test_old.py": "def test_red_before():\n    assert False, 'red on main'\n",
    })
    (root / "src/calc.py").write_text("def double(x):\n    return x * 2\n\n\ndef triple(x):\n    return x * 3\n")
    (root / "tests/test_calc.py").write_text("from calc import triple\n\n\ndef test_triple():\n    assert triple(2) == 6\n")
    res = check(load(root), "main", None, False, log=lambda m: None)
    assert [f.test for f in res.preexisting] == ["test_red_before"]
    assert not res.failures
    assert not any("author" in b for b in res.blocks)


def test_a_broken_invariant_blocks_even_when_it_was_red_before(tmp_path):
    from foureyes.check import check

    root = small_repo(tmp_path, {
        "src/calc.py": "def double(x):\n    return x * 2\n",
        "tests/invariants/test_inv.py": "def test_inv():\n    assert False, 'red on main'\n",
    })
    (root / "src/calc.py").write_text("def double(x):\n    return x * 2 + 0\n")
    res = check(load(root), "main", None, False, log=lambda m: None)
    assert [f.test for f in res.failures] == ["test_inv"] and not res.preexisting and res.blocks


def test_a_test_this_change_breaks_still_blocks(tmp_path):
    from foureyes.check import check

    root = small_repo(tmp_path, {
        "src/calc.py": "def double(x):\n    return x * 2\n",
        "tests/test_calc.py": "from calc import double\n\n\ndef test_double():\n    assert double(2) == 4\n",
    })
    (root / "src/calc.py").write_text("def double(x):\n    return x + 2 + 1\n")
    res = check(load(root), "main", None, False, log=lambda m: None)
    assert [f.test for f in res.failures] == ["test_double"] and not res.preexisting
    assert res.blocks


def test_each_mutant_runs_only_the_tests_the_gate_uses(tmp_path):
    # Every mutant ran the whole repo (1700 tests, 50 s each): 32 mutants took 25 minutes. Only the independent
    # suites count and the change's own tests are measured; the rest of the repo decides nothing.
    from foureyes.check import check

    root = small_repo(tmp_path, {
        "src/calc.py": "def double(x):\n    return x * 2\n",
        # The rest of the repo: had it run against a mutant, it would show up as a catch by the author's suite.
        "tests/test_rest_of_repo.py": "def test_always_red():\n    assert False\n",
    })
    (root / "src/calc.py").write_text("def double(x):\n    return x * 2\n\n\ndef triple(x):\n    return x * 3\n")
    (root / "tests/blind").mkdir()
    (root / "tests/blind/test_triple.py").write_text("from calc import triple\n\n\ndef test_triple():\n    assert triple(2) == 6\n")
    res = check(load(root), "main", None, False, log=lambda m: None)
    assert len(res.mutants) == 2 and all(m.caught_by == {"tester"} for m in res.mutants)


def test_a_hand_made_change_gets_blind_tests_from_the_gate(tmp_path, monkeypatch):
    # design.md promised it, the gate did not: a change written by hand had only its author's tests.
    from foureyes import agents
    from foureyes.check import check

    def tester(factory, task, name, gaps=(), model=None, dest_root=None, fresh=False):
        (dest_root / "tests/blind").mkdir(parents=True, exist_ok=True)
        (dest_root / "tests/blind/test_this_change.py").write_text(
            "from calc import triple\n\n\ndef test_triple():\n    assert triple(2) == 6\n")
        return agents.AgentRun("tester", "haiku", "", 0.01, 1), ["tests/blind/test_this_change.py"]

    def reviewer(factory, task, diff, facts):
        return agents.Review(agents.AgentRun("reviewer", "haiku", "", 0.01, 1), [], [], "")

    monkeypatch.setattr(agents, "write_blind_tests", tester)
    monkeypatch.setattr(agents, "review", reviewer)
    root = small_repo(tmp_path, {"src/calc.py": "def double(x):\n    return x * 2\n"})
    (root / "src/calc.py").write_text("def double(x):\n    return x * 2\n\n\ndef triple(x):\n    return x * 3\n")
    res = check(load(root), "main", "Add triple.", True, log=lambda m: None)
    assert res.blind_written == ["tests/blind/test_this_change.py"]
    assert res.mutants and all("tester" in m.caught_by for m in res.mutants)
    assert not (root / "tests/blind").exists()  # the branch is unchanged


def test_a_failing_blind_test_the_gate_wrote_is_shown_in_the_report(tmp_path, monkeypatch):
    # Petra's pull request: two of the gate's blind tests failed, and nobody could see what they expected.
    from foureyes import agents
    from foureyes.check import check
    from foureyes.report import report

    def tester(factory, task, name, gaps=(), model=None, dest_root=None, fresh=False):
        (dest_root / "tests/blind").mkdir(parents=True, exist_ok=True)
        (dest_root / "tests/blind/test_this_change.py").write_text(
            "from calc import triple\n\n\ndef test_triple():\n    assert triple(2) == 7\n")
        return agents.AgentRun("tester", "haiku", "", 0.01, 1), ["tests/blind/test_this_change.py"]

    def reviewer(factory, task, diff, facts):
        return agents.Review(agents.AgentRun("reviewer", "haiku", "", 0.01, 1), [], [], "")

    monkeypatch.setattr(agents, "write_blind_tests", tester)
    monkeypatch.setattr(agents, "review", reviewer)
    root = small_repo(tmp_path, {"src/calc.py": "def double(x):\n    return x * 2\n"})
    (root / "src/calc.py").write_text("def double(x):\n    return x * 2\n\n\ndef triple(x):\n    return x * 3\n")
    factory = load(root)
    res = check(factory, "main", "Add triple.", True, log=lambda m: None)
    assert "assert triple(2) == 7" in report(factory, res, "HEAD")


def test_a_tester_that_writes_nothing_says_why_in_the_report(tmp_path, monkeypatch):
    # Petra's pull request: the tester left after 14 seconds without a test, and the gate only said "0 of 28".
    from foureyes import agents
    from foureyes.check import check

    def tester(factory, task, name, gaps=(), model=None, dest_root=None, fresh=False):
        return agents.AgentRun("tester", "haiku", "There is no src/ folder here. Nothing to test.", 0.02, 1), []

    def reviewer(factory, task, diff, facts):
        return agents.Review(agents.AgentRun("reviewer", "haiku", "", 0.01, 1), [], [], "")

    monkeypatch.setattr(agents, "write_blind_tests", tester)
    monkeypatch.setattr(agents, "review", reviewer)
    root = small_repo(tmp_path, {"src/calc.py": "def double(x):\n    return x * 2\n"})
    (root / "src/calc.py").write_text("def double(x):\n    return x * 2\n\n\ndef triple(x):\n    return x * 3\n")
    res = check(load(root), "main", "Add triple.", True, log=lambda m: None)
    assert "the tester wrote no tests. It said: There is no src/ folder here." in res.blocks


def test_an_owned_file_is_locked_unless_git_says_it_is_new(tmp_path):
    # Card 1 of PR #20 (deny-in-repo): a fresh `git init` drafts freely, a folder git cannot read stays locked.
    import subprocess

    from foureyes.hooks import committed

    assert committed(tmp_path, "factory.yaml")  # not a repo: git cannot answer, so it counts as committed
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    assert not committed(tmp_path, "factory.yaml")  # fresh repo, no commit yet


def test_the_summary_counts_per_change_from_the_gate_reports():
    # The team lead's question, "are we faster?", answered from what the gate already writes, never per person.
    from foureyes.summary import summarize

    def report(passed, mutants, caught, cost, cards=1):
        stats = {"passed": passed, "tier": "money", "files": 2, "tests_run": 10, "failures": 0, "preexisting": 0,
                 "mutants": mutants, "caught": caught, "cards": cards, "blind_written": True, "cost_usd": cost}
        return {"body": "## Four Eyes gate\n<!-- four-eyes-stats " + json.dumps(stats) + " -->"}

    prs = [
        {"createdAt": "2026-11-20T10:00:00Z", "mergedAt": "2026-11-20T14:00:00Z",
         "comments": [report(False, 10, 6, 0.2), report(True, 10, 9, 0.3)]},
        {"createdAt": "2026-11-21T10:00:00Z", "mergedAt": None, "comments": [report(False, 4, 1, 0.1, 3)]},
        {"createdAt": "2026-11-22T10:00:00Z", "mergedAt": "2026-11-22T12:00:00Z", "comments": []},
    ]
    text = summarize(prs, 7)
    assert "**3** pull requests, **2** merged, median **3.0 h**" in text
    assert "**2** went through the gate; it stopped **1**" in text
    assert "caught **10 of 14**" in text and "$0.40" in text


def test_a_repo_without_four_eyes_gets_one_offer_of_setup(tmp_path, capsys, monkeypatch):
    import subprocess

    from foureyes.cli import main

    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.stdin", __import__("io").StringIO("{}"))
    assert main(["hook", "session-start"]) == 0
    assert "/four-eyes:setup" in capsys.readouterr().out
    monkeypatch.setattr("sys.stdin", __import__("io").StringIO("{}"))
    assert main(["hook", "pre-tool-use"]) == 0
    assert capsys.readouterr().out == ""


def test_the_company_says_once_who_adopts_a_self_built_tool(capsys):
    # Anna does not know who in engineering should own her tool; the company decided it once, in the factory.
    import yaml

    from foureyes.cli import main

    assert main(["company"]) == 0
    company = yaml.safe_load(capsys.readouterr().out)
    assert company["org"] and company["adopters"].startswith("@") and "/" in company["requests"]


def test_protected_tests_are_owned_and_block_without_any_yaml(tmp_path):
    # Leaner than named invariants: a folder of tests people own. No YAML, no ids: a failing one blocks.
    import subprocess

    from foureyes.check import check
    from foureyes.rules import rules_for

    (tmp_path / "factory.yaml").write_text(
        "owned: [factory.yaml, tests/protected/**]\nsource: src\n"
        "suites: {author: tests, tester: tests/blind, protected: tests/protected}\n"
        "tiers: {money: {paths: ['src/**'], mutation_min: 0.0}}\n"
    )
    (tmp_path / "src").mkdir()
    (tmp_path / "src/calc.py").write_text("def total(rows):\n    return sum(rows)\n")
    (tmp_path / "tests/protected").mkdir(parents=True)
    (tmp_path / "tests/protected/test_rows.py").write_text(
        "from calc import total\n\n\ndef test_no_row_is_dropped():\n    assert total([1, 2, 3]) == 6\n")
    for cmd in (["init", "-q", "-b", "main"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base"]):
        subprocess.run(["git", *cmd], cwd=tmp_path, check=True)
    (tmp_path / "src/calc.py").write_text("def total(rows):\n    return sum(rows[1:])\n")
    f = load(tmp_path)
    assert f.suites["protected"] == "tests/protected" and f.is_owned("tests/protected/test_rows.py")
    res = check(f, "main", None, False, log=lambda m: None)
    assert any("protected tests" in b for b in res.blocks)
    assert "Protected tests" in rules_for(f, "src/calc.py")


def test_a_risky_change_without_a_task_is_asked_for_one(tmp_path):
    # The tester writes its tests from the task alone, so the gate asks for the what and why before anything else.
    from foureyes.check import NO_SPEC, check

    root = small_repo(tmp_path, {"src/calc.py": "def double(x):\n    return x * 2\n"})
    (root / "src/calc.py").write_text("def double(x):\n    return x * 2\n\n\ndef triple(x):\n    return x * 3\n")
    assert NO_SPEC in check(load(root), "main", None, False, log=lambda m: None).blocks
    assert NO_SPEC in check(load(root), "main", "fix", False, log=lambda m: None).blocks
    task = "Add triple(x), which returns three times x. Example: triple(2) is 6."
    assert NO_SPEC not in check(load(root), "main", task, False, log=lambda m: None).blocks


def test_without_a_tester_the_gate_says_why_not_just_zero(tmp_path):
    # Anna's first pull request, run for real: no key in the new repo, so no tester, and the gate only said
    # "caught 0 of 13, needs 80%". It now says what is missing and who adds it.
    from foureyes.check import NO_TESTER, check

    root = small_repo(tmp_path, {"src/calc.py": "def double(x):\n    return x * 2\n"})
    (root / "src/calc.py").write_text("def double(x):\n    return x * 2\n\n\ndef triple(x):\n    return x * 3\n")
    task = "Add triple(x), which returns three times x. Example: triple(2) is 6."
    assert NO_TESTER in check(load(root), "main", task, False, log=lambda m: None).blocks


def test_the_suites_run_in_the_projects_python_not_the_tools(tmp_path, monkeypatch):
    # Found on a real run: a pip project with no python in factory.yaml ran its suites in the interpreter that
    # runs foureyes (the plugin's own), without pytest or the project, and every check said "no report".
    from foureyes.config import project_python

    (tmp_path / ".venv/bin").mkdir(parents=True)
    (tmp_path / ".venv/bin/python").write_text("")
    assert project_python(tmp_path) == str(tmp_path / ".venv/bin/python")
    (tmp_path / ".venv/bin/python").unlink()
    bindir = tmp_path / "runner-bin"
    bindir.mkdir()
    (bindir / "python3").write_text("#!/bin/sh\n")
    (bindir / "python3").chmod(0o755)
    monkeypatch.setenv("PATH", str(bindir))
    assert project_python(tmp_path) == str(bindir / "python3")  # the runner's, never sys.executable


def test_an_agents_json_with_a_sentence_around_it_is_still_read():
    # Found by /decide on a real pull request: the reviewer wrote a line before its JSON, and the run crashed.
    from foureyes.agents import json_block

    assert json_block('```json\n{"a": 1}\n```') == {"a": 1}
    assert json_block('Here is the review:\n{"a": {"b": 2}}\nThat is all.') == {"a": {"b": 2}}


def test_the_gates_blind_tests_are_written_once_per_spec_and_kept(tmp_path, monkeypatch):
    # Petra's pull request: the gate wrote new blind tests on every run, so the same code was blocked, then passed.
    import subprocess

    from foureyes import agents
    from foureyes.blind import SIG, pin

    calls = []

    def tester(factory, task, name, gaps=(), model=None, dest_root=None, fresh=False):
        calls.append(task)
        target = factory.root / "tests/blind/test_this_change.py"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("from calc import triple\n\n\ndef test_triple():\n    assert triple(2) == 6\n")
        return agents.AgentRun("tester", "haiku", "", 0.01, 1), ["tests/blind/test_this_change.py"]

    monkeypatch.setattr(agents, "write_blind_tests", tester)
    root = small_repo(tmp_path, {"src/calc.py": "def double(x):\n    return x * 2\n"})
    (root / "src/calc.py").write_text("def double(x):\n    return x * 2\n\n\ndef triple(x):\n    return x * 3\n")
    subprocess.run(["git", "switch", "-qc", "feat"], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=p", "-c", "user.email=p@p", "commit", "-qam", "triple"], cwd=root, check=True)
    factory = load(root)

    assert pin(factory, "main", "Add triple.", "petra", log=lambda m: None) == ["tests/blind/test_this_change.py"]
    assert (root / "tests/blind/test_this_change.py").read_text().startswith(SIG)
    log = subprocess.run(["git", "log", "-1", "--format=%an%n%B"], cwd=root, capture_output=True, text=True).stdout
    assert log.startswith("tester agent") and "Requested-by: petra" in log

    assert pin(factory, "main", "Add triple.", "petra", log=lambda m: None) == []  # same spec: the same tests
    assert len(calls) == 1
    pin(factory, "main", "Add triple. Negative numbers too.", "petra", log=lambda m: None)  # the spec changed
    assert len(calls) == 2


def test_an_owned_file_is_reported_and_left_to_its_owners_approval(tmp_path):
    # A block here never cleared, not even after the owner approved: CODEOWNERS enforces the approval instead.
    import subprocess

    from foureyes.check import check
    from foureyes.report import report

    root = small_repo(tmp_path, {"src/calc.py": "def double(x):\n    return x * 2\n"})
    subprocess.run(["git", "switch", "-qc", "feat"], cwd=root, check=True)
    (root / "factory.yaml").write_text((root / "factory.yaml").read_text() + "# a comment\n")
    factory = load(root)
    res = check(factory, "main", None, False, log=lambda m: None)
    assert res.passed and res.owned_changed == ["factory.yaml"]
    assert "Their owners approve the merge" in report(factory, res, "HEAD")


def test_the_reviewer_sees_the_change_not_the_factorys_records(tmp_path):
    # An old gate report in the diff made the reviewer quote "0 of 17" under a run that caught 28 of 28.
    import subprocess

    from foureyes.diff import diff_text

    root = small_repo(tmp_path, {"src/calc.py": "def double(x):\n    return x * 2\n"})
    subprocess.run(["git", "switch", "-qc", "feat"], cwd=root, check=True)
    (root / "src/calc.py").write_text("def double(x):\n    return x + x\n")
    (root / ".factory/runs").mkdir(parents=True)
    (root / ".factory/runs/old.md").write_text("independent tests caught 0 of 17\n")
    (root / "gate-report.md").write_text("Blocked\n")
    text = diff_text(root, "main")
    assert "x + x" in text and "0 of 17" not in text and "Blocked" not in text


def test_a_source_that_is_itself_a_package_is_imported_from_its_parent(tmp_path):
    # babel: with babel/ itself on the path, its numbers.py shadowed Python's and pytest wrote no report.
    from foureyes.tests import import_root

    (tmp_path / "babel").mkdir()
    (tmp_path / "babel/__init__.py").write_text("")
    (tmp_path / "src/orders").mkdir(parents=True)
    assert import_root(tmp_path, "babel") == tmp_path
    assert import_root(tmp_path, "src") == tmp_path / "src"


def test_tests_in_the_testers_folder_count_only_with_the_factorys_signature(tmp_path, monkeypatch):
    # An independent review: anyone could put their own tests in tests/blind and have them counted as independent.
    import subprocess

    from foureyes.blind import sign
    from foureyes.check import check

    monkeypatch.setenv("FOUREYES_KEY", "ci-only")
    root = small_repo(tmp_path, {"src/calc.py": "def double(x):\n    return x * 2\n"})
    subprocess.run(["git", "switch", "-qc", "feat"], cwd=root, check=True)
    (root / "src/calc.py").write_text("def double(x):\n    return x + x\n")
    (root / "tests/blind").mkdir(parents=True)
    mine = root / "tests/blind/test_mine.py"
    mine.write_text("from calc import double\n\n\ndef test_double():\n    assert double(2) == 4\n")
    res = check(load(root), "main", None, False, log=lambda m: None)
    assert res.unattested == ["tests/blind/test_mine.py"] and not res.caught("tester")

    sign(mine)  # what only the factory's tester can do in CI
    res = check(load(root), "main", None, False, log=lambda m: None)
    assert res.unattested == [] and res.caught("tester")

    mine.write_text(mine.read_text().replace("== 4", "!= 5"))  # changed after signing: someone else's again
    assert check(load(root), "main", None, False, log=lambda m: None).unattested == ["tests/blind/test_mine.py"]


def test_the_pull_requests_code_runs_without_the_factorys_secrets(tmp_path, monkeypatch):
    # The gate's reviewer on PR #23: a test in the pull request could read the signing key from its environment.
    from foureyes.tests import run_suites

    monkeypatch.setenv("FOUREYES_KEY", "ci-only")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    root = small_repo(tmp_path, {
        "src/calc.py": "x = 1\n",
        "tests/test_env.py": "import os\n\n\ndef test_no_secret():\n"
                             "    assert 'FOUREYES_KEY' not in os.environ and 'ANTHROPIC_API_KEY' not in os.environ\n",
    })
    failures, total = run_suites(load(root), root)
    assert total == 1 and not failures


def test_a_shell_injection_on_a_changed_line_blocks_on_the_strictest_tier(tmp_path):
    # The security lead: "how do I know it didn't add a vulnerability?" Semgrep, pinned rules, changed lines only.
    import shutil
    import subprocess

    import pytest

    from foureyes.check import check

    if not shutil.which("uvx"):
        pytest.skip("uvx is not installed here")
    old = "import subprocess\n\n\ndef ls(path):\n    return subprocess.run(['ls', path])\n"
    root = small_repo(tmp_path, {"src/files.py": old})
    (root / "factory.yaml").write_text((root / "factory.yaml").read_text() + "sast: true\n")
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "sast on"], cwd=root, check=True)
    subprocess.run(["git", "switch", "-qc", "feat"], cwd=root, check=True)
    (root / "src/files.py").write_text(old + "\n\ndef grep(word):\n    return subprocess.call('grep ' + word, shell=True)\n")
    res = check(load(root), "main", None, False, log=lambda m: None)
    assert [f.where for f in res.security] and all(f.where.startswith("src/files.py:9") for f in res.security)
    assert any(b.startswith("security at `src/files.py:9`") for b in res.blocks)
def test_the_changes_code_runs_in_a_cage_without_network_or_home(tmp_path, monkeypatch):
    # The gate runs code nobody reviewed yet: the change's tests and every injected fault.
    import shutil

    import pytest

    from foureyes.tests import run_suites

    if not shutil.which("srt"):
        pytest.skip("srt is not installed here")
    secret = Path.home() / ".four-eyes-cage-probe"
    secret.write_text("key")
    try:
        root = small_repo(tmp_path, {
            "src/calc.py": "x = 1\n",
            "tests/test_escape.py": (
                "import pathlib, socket\n\n\n"
                f"def test_home_is_closed():\n    assert not _reads('{secret}')\n\n\n"
                "def test_network_is_closed():\n    s = socket.socket()\n    s.settimeout(3)\n"
                "    try:\n        s.connect(('1.1.1.1', 443))\n        assert False, 'connected'\n"
                "    except OSError:\n        pass\n\n\n"
                "def _reads(path):\n    try:\n        return pathlib.Path(path).read_text()\n"
                "    except OSError:\n        return ''\n"
            ),
        })
        (root / "factory.yaml").write_text((root / "factory.yaml").read_text() + "sandbox: true\n")
        failures, total = run_suites(load(root), root)
        assert total == 2 and not failures, failures
    finally:
        secret.unlink()


def test_sandbox_true_without_srt_says_how_to_install(tmp_path, monkeypatch):
    import pytest

    from foureyes import sandbox

    monkeypatch.setattr(sandbox.shutil, "which", lambda name: None)
    root = small_repo(tmp_path, {"src/calc.py": "x = 1\n"})
    (root / "factory.yaml").write_text((root / "factory.yaml").read_text() + "sandbox: true\n")
    with pytest.raises(SystemExit, match="npm install -g @anthropic-ai/sandbox-runtime"):
        sandbox.wrap(load(root), root, ["python", "-V"])


def test_a_change_is_judged_by_the_base_branchs_factory_yaml(tmp_path):
    # An independent review: a pull request could set its own tier's floor to 0 and get a green check.
    import subprocess

    from foureyes.config import load_for_gate

    root = small_repo(tmp_path, {"src/calc.py": "x = 1\n"})
    subprocess.run(["git", "switch", "-qc", "feat"], cwd=root, check=True)
    (root / "factory.yaml").write_text((root / "factory.yaml").read_text().replace("mutation_min: 0.5", "mutation_min: 0"))
    assert load(root).tiers[0].mutation_min == 0
    assert load_for_gate(root, "main").tiers[0].mutation_min == 0.5


def test_a_base_that_does_not_exist_stops_the_gate(tmp_path):
    # The gate's reviewer on PR #26: reading the change's own rules on any git error would reopen the hole.
    import pytest

    from foureyes.config import load_for_gate

    root = small_repo(tmp_path, {"src/calc.py": "x = 1\n"})
    with pytest.raises(SystemExit, match="does not exist"):
        load_for_gate(root, "origin/nope")
