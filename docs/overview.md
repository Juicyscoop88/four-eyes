# Four Eyes in one page, and what it does for each person

*The short version of [design.md](design.md), in plain words. Every use case below names what ran for real and
what is only designed.*

## The overview

**The problem.** Agents already write more code than people can read. Reviewing takes longer than writing,
large pull requests get approved unread, and nobody can tell who is accountable for code an agent wrote.
Writing faster makes all of it worse. The bottleneck is no longer writing code. It is trusting it.

**The idea.** Finance already has the rule: the person who enters a payment does not approve it. Four Eyes
applies it to code: **nobody, human or agent, checks their own work.**

**How it works, in five words:**

| Word | What it is |
|---|---|
| **Issue** | A person writes what and why, with one example. That is where work starts. |
| **Blind tester** | An agent that writes tests from the issue alone, in a copy of the repo with no code in it. It cannot copy the author's mistakes because it never sees them. |
| **Gate** | One check in CI on every pull request: all tests, bugs planted into the changed lines to see which tests catch them, security scan, the code run in a sandbox. Code decides, not a model's opinion. |
| **Question** | What only a person can decide comes back as one to three questions on the pull request. The answer is one sentence. |
| **Approval** | A different person approves the merge. Then the team's own pipeline deploys, as today. |

**What it is not.** Not a new IDE, chat or portal. Not a deploy system: it ends at an approved merge. Not a
mandate: it starts by only reporting, and nobody has to change how they write code.

**Does it work?** Measured, not "looks right":

| | Result |
|---|---|
| Bugs planted by an adversary agent, caught by the author's own tests | 5 of 15 |
| The same bugs, caught by the gate | **14 of 15** |
| Real 2026 bugs in an open-source library ([bench](bench.md)) fixed correctly | 9 of 10, and the gate stopped the wrong one with three questions |
| Plain Claude Code on real bugs ([humanize](silent.md), [babel](silent-babel.md) held out) | 1 wrong fix caught; 4 correct fixes flagged with questions they did not need (2 + 2) |
| Cost per change, hermetic agents | $0.52 to $0.81, 2 to 12 minutes |

The last real-code row is the honest one: planted bugs are caught reliably, real-world catches are still a
small sample, and the false alarm rate is the number the pilot has to bring down.

---

## Use cases

Each one starts from what a person told us in the brief.

### 1. The senior engineer: "Reviewing it takes me longer than writing it"

**Today:** reads 400 lines of agent code to trust it, and still worries about broken invariants in order
handling.

**With Four Eyes:** keeps writing money code by hand, as today. Every pull request, theirs or an agent's, gets
blind tests and the gate. The invariants of order handling are *protected tests*: owned by people, no agent may
edit them, and the gate blocks any change that breaks one. Instead of reading every line, they answer the few
questions only a person can decide.

**Ran for real:** on a professional's repo ([pandas_market_calendars](https://github.com/rsheftel/pandas_market_calendars)),
the gate caught a flaw in a hand-written test (green alone, red in the full suite) and asked the right
question: which calendars does the guarantee cover? On python-humanize #479 it stopped a wrong fix with three
questions instead of a diff.

### 2. The early adopter: many large pull requests, tests from the same agent

**Today:** ships fast. The tests come from the agent that wrote the code, so they share its blind spots, and
reviewers approve without reading.

**With Four Eyes:** keeps the speed. The author's own tests are measured but never counted. The tests that count
come from the blind tester. Rubber-stamping becomes visible, because the report says what the author's tests
missed.

**Ran for real:** the eval above. The author's tests caught 5 of 15 planted bugs, the blind tester 14 to 15.

### 3. The team lead: "When someone leaves, their setup leaves with them"

**Today:** half the team runs agents, each with their own prompts. No way to tell whether anyone is faster.

**With Four Eyes:** the setup lives in the repo, not in people's heads. The `four-eyes` plugin arrives with the
repo (one Enter in Claude Code), and `factory.yaml` holds the team's rules, owners and risk tiers. Company
standards (money handling, the design system) are versioned once for every repo, so none drifts. Each gate
report records cost, catches and time per change, and `foureyes summary` adds them up for the team, never per
person.

**Ran for real:** `/four-eyes:setup` on pandas_market_calendars kept the team's CODEOWNERS, CI and AGENTS.md,
turned four promises into protected tests, and found a real bug on the way.

### 4. The compliance and security lead: "When an agent writes the code, who is the author?"

**Today:** every production change needs an audit trail and an approver who is not the author. With agents,
nobody can say who that is.

**With Four Eyes:**
- **Author:** every step is a commit by its role (`author agent`, `tester agent`), with `Requested-by` naming the
  person who asked. That person is accountable for the intent. A different person approves (CODEOWNERS on money paths).
- **Audit:** ask *"why does line 64 exist and who decided?"* and `why` returns the commit, the person who asked,
  their decision in the spec, the tests that fail if the line breaks, and the approvals.
- **Vulnerabilities:** Semgrep with rules pinned to one commit on the changed lines, pip-audit on new dependencies.
  The same code always gives the same findings.
- **Secrets:** a hook stops an agent from writing a key, gitleaks runs on every pull request, and the change's
  tests run with no secrets in their environment.
- **A change cannot change its own rules:** the gate reads its rules (and in the factory's own repo, its own
  code) from main, never from the pull request.

**Ran for real:** all of the above, in CI on the factory's own pull requests. A planted `shell=True` was blocked at
the exact line. **Not shown:** a second person approving. The prototype has one person, so branch protection is
off. That part is CODEOWNERS plus branch protection, which GitHub already does.

### 5. The platform engineer: "No sandbox, no record, no view of cost"

**Today:** agents run on laptops with the engineer's own credentials.

**With Four Eyes:** the code of a change runs in Anthropic's Sandbox Runtime: no network, no home folder, no
secrets. Each agent gets only the tools `factory.yaml` names, nothing from the laptop it runs on. The report
says what it cost. In CI the report is posted by the CI bot, never by an engineer's account.

**Ran for real:** the sandbox, on Linux in CI and on a Mac. Hermetic agents made the same fix five times
cheaper (the author had loaded 339 tools from 11 servers). **Designed, not built:** OIDC instead of an API key, and
cost in Grafana.

### 6. The engineer with long tasks: "The next session starts from scratch"

**With Four Eyes:** the autopilot commits every step, so any session or person continues from the branch.
Setup adds to `CLAUDE.md`: small pull requests along the way and progress written down. **Not rebuilt:** the
long-task harness itself is Claude Code's.

This is the thinnest use case, on purpose. The factory makes long work safer to hand over, not longer.

### 7. The operations analyst: a weekend tool that five colleagues depend on

**Today:** a reconciliation script on a laptop, a production export with client data, a password in the code,
and nobody in engineering knows it exists.

**With Four Eyes:** the analyst does not become an engineer. They run `/four-eyes:setup` in the tool's folder.
It explains in plain language what is risky (the password, client data on a laptop, no tests), then asks what
the tool must always promise, for example *"every row is either matched or flagged"*. That promise becomes a
protected test, the same gate as engineers' code, and engineering learns the tool exists because it arrives as
a pull request.

**Ran for real:** on a made-up tool ([payout-recon](https://github.com/Juicyscoop88/payout-recon)). Setup found
the password, the client data, and a planted bug on its own: a bank row missing from the export was neither
matched nor flagged, so a payout could vanish without a trace. **Designed, not built:** a template app with the
way to production already in it (hosting, masked read-only data, an engineer's approval).

---

## One change, end to end

The run we show live. A person writes, after an incident:

> *The venue gateway redelivered execution reports after a reconnect and some fills were applied twice.
> Applying the same execution twice must not change the order a second time.*

1. **Plan:** the author agent writes the task and the interface.
2. **Blind tests:** the tester writes tests from the issue alone, without seeing any code.
3. **Code:** the author implements until everything is green.
4. **Gate:** faults planted in the changed lines. The tester's tests caught 6 of 6, the author's own 5.
5. **Review:** the reviewer proposed a new protected rule on its own: *an execution is applied at most once.*
6. **Decide:** a person answers the questions in one sentence each.
7. **Merge:** another person approves. Then the team's own pipeline.

3.8 minutes, $0.81. From issue to a pull request a person can trust by answering questions instead of reading
the diff.

## Where it stops, honestly

- 15 planted bugs is a small sample, and the adversary is also Claude.
- On real code: one wrong fix caught, four correct ones flagged with questions they did not need. The catch
  blocked on the score floor, not on a failing test.
- Python only today. The design does not depend on it, and TypeScript is next.
- Approval by a second person is designed and uses GitHub's own branch protection, but the prototype never
  showed it, because it had one person.
- It ends at an approved merge. Deploying stays the team's.
