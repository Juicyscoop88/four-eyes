# Four Eyes: a software factory prototype

*A case study designed for FTMO & OANDA as part of a job application. Not affiliated with or endorsed by FTMO or OANDA.
Everything here runs on public or made-up data.*

> **People write issues. The factory does the rest, and nobody, human or agent, checks their own work.**

Overview and use cases: [docs/overview.md](docs/overview.md) · Try it: [docs/try-it.md](docs/try-it.md) · Design: [docs/design.md](docs/design.md) · Eval: [docs/eval.md](docs/eval.md) · Bench: [docs/bench.md](docs/bench.md) · Build log: [docs/build-log.md](docs/build-log.md)

## Three parts, each once

| Part | What | Where it runs |
|---|---|---|
| **The rule** | `foureyes check`: all suites, a failing protected test named in words, faults injected into the changed lines and counted per suite (the author's own tests are measured, never counted), the reviewer's questions. The verdict is code over the tests in the branch: the gate's blind tests are written once per spec and committed, so the same branch gets the same verdict. | CI, on every pull request |
| **The path** | `foureyes autopilot`: issue → plan → blind tests → code → gate → its own gaps closed → pull request with questions for a person. Every step is a commit by its role. | CI (issue label) or a laptop (`/ship`) |
| **The guide** | Plugin `four-eyes`, arrives with the repo: hooks (no edits to owned files, no secrets, not done while a protected test fails), `/setup`, `/ship`, and the factory's MCP: `rules_for(path)` (owners, tier, protected tests, standards) and `why(path, line)` (issue, who asked, decisions, the tests that pin the line, approval). | Claude Code |

The roles, and what each may see:

| Role | Model | Sees | Never sees |
|---|---|---|---|
| author | Sonnet | the repo, under the hooks; `rules_for` | owned files as writable |
| tester | Opus (any model: isolation does the work, see the eval) | spec, protected tests, signatures | the implementation, the author's tests and chat |
| reviewer | Sonnet | spec, diff, protected tests, the gate's numbers; asks the person's questions (general bug review is Anthropic's `code-review`) | the author's conversation |

The tester is not a Claude Code subagent: a subagent shares the author's workspace. It runs in a copy of the
repo where every function body is `raise NotImplementedError`.

## On GitHub

| Workflow | When | What |
|---|---|---|
| `gate` | every pull request, and again when its description changes | the gate with the reviewer and gitleaks; the report and its questions as a comment by the CI bot. Bugs and CLAUDE.md: Anthropic's `code-review` plugin, inline comments (not rebuilt) |
| `autopilot` | an issue is labeled `autopilot` | the whole path, then a pull request |
| `calibrate` | weekly | an adversary plants bugs in open factory pull requests; what the blind tests catch says how far they can be trusted |
| `decide` | on the autopilot's own pull requests, `/decide 1 reject` | the answer becomes a test, then code (no person writes code there) |

**A decision is a sentence in the spec.** The gate's questions are answered in one sentence in the pull
request description (in Claude Code: just say it). The gate runs again and the tester checks the answer.

Real run: [issue #16](https://github.com/Juicyscoop88/four-eyes/issues/16) → [PR #17](https://github.com/Juicyscoop88/four-eyes/pull/17) (about 5 min, the gate passed in CI). On other repos:
[payout-recon#1](https://github.com/Juicyscoop88/payout-recon/pull/1) (an analyst's tool),
[market-calendars-test#2](https://github.com/Juicyscoop88/market-calendars-test/pull/2) (an agent's pull request).
The gate is a command, so any CI runs it. Secret: `ANTHROPIC_API_KEY`, spend-limited (OIDC to a cloud is the
production design: no long-lived key).

## Run it locally

```bash
uv sync
uv run pytest                                  # the sample domain, protected tests, the gate's own tests
                                               # (blind tests live on the factory/* branches and in pull requests)
uv run foureyes autopilot issues/average-price.md  # the whole path on a branch (needs `claude` signed in)
uv run foureyes eval amend-quantity duplicate-fills average-price   # plant bugs, see what catches them
```

`factory.yaml` is the one file per repo: owned paths, protected tests, standards, test suites, risk tiers, models.

## Limits

- 15 planted bugs is a small sample, and the adversary is also Claude.
- Hooks cover Claude Code's file tools; a shell command is stopped only by the gate in CI.
- Mutation scores saturate; planted bugs, not mutation, tell a good tester from a weak one.
- The reviewer misses things. It narrows a person's attention; approval stays human.
- Not built: OIDC, the paved road for non-engineers, a hosted MCP across repos.
- **This repo had one person.** Its pull requests were merged by their author, with no second approver. Until
  v0.3.19 the gate also blocked every change to owned files ("owner approval required") and nothing could clear
  it, so they show red. Now the gate reports owned files and CODEOWNERS with branch protection enforces the approval. Branch
  protection is off here on purpose: with one person, a required approval by someone else could never be given.

Data is synthetic. Built mainly by directing Claude Code.
