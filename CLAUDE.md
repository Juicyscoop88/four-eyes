# Four Eyes: case study for FTMO & OANDA

Case study for the AI Engineer role at FTMO & OANDA: design a software factory and build a working piece of
it. The brief itself is not included. The design: [docs/design.md](docs/design.md).

## The idea in one line

**Four eyes for agents.** We do not change how anyone writes code. We change what every change must prove
before it merges, and nobody, human or agent, checks their own work.

## The minimal system

1. **One rule:** author, tester and reviewer are always different contexts.
   - author writes the code (person or agent);
   - tester sees only the spec, the protected tests and the signatures, never the code or the author's chat;
   - reviewer sees the spec and the diff, never the author's chat.
2. **One place:** the pull request. The factory ends at an approved merge; deploy stays the team's.
3. **One file per repo:** `factory.yaml`: owned paths, protected tests, standards, suites, risk tiers, models.

Everything else is what teams already have: GitHub (or GitLab), Claude Code, Claude on a cloud account,
Grafana. We do not build what exists.

## Three parts, each once

1. **The rule:** `foureyes check` in CI. The verdict is code over the tests in the branch; models write tests
   and questions. The one model judgment that can block is a reviewer's finding marked as a block.
2. **The path:** `foureyes autopilot`: issue → plan → blind tests → code → gate → its own gaps closed → pull
   request with questions for a person. From an issue label in CI, or `/ship` on a laptop.
3. **The guide:** plugin `four-eyes`, arrives with the repo: hooks, `/four-eyes:setup`, `/four-eyes:ship`, and
   the MCP with `rules_for` and `why`. MCP is for people and agents in Claude; the CLI only for what has no
   chat (CI, the eval).

**A decision is a sentence in the spec.** When the gate asks a question, the answer is one sentence in the pull
request description; the gate runs again and the tester checks it. `/decide` is only for the autopilot's own
pull requests, where no person writes the code.

Nothing exists twice. Before adding a surface, ask whether an existing one already does it.

## This repo

```
factory.yaml             the one file per repo
invariants/orders.yaml   named rules of the sample domain (optional: a folder of protected tests is enough)
standards/               what only this repo does its own way (optimistic UI)
src/orders/              synthetic order handling: the code the factory protects
tests/invariants/        protected tests (owned by people)
tests/blind/             the tester's tests, written without seeing the code
tests/unit/              the author's own tests (measured, never counted)
tests/foureyes/          tests of the factory itself
tools/foureyes/          the CLI `foureyes`: the gate, autopilot, roles, MCP, eval; company standards (owned)
plugin/                  the Claude Code plugin: hooks, skills, MCP config (owned)
issues/                  issues as people write them
bench/                   bugs from open-source repos for the bench, with the maintainers' tests hidden
.factory/                per task: the task, progress, runs and reports
.github/                 workflows gate, autopilot, decide, calibrate; CODEOWNERS
docs/                    design, eval, bench, build log, try-it (the person's; agents leave it alone)
```

Run: `uv sync`, `uv run pytest`. Remote: public GitHub repo `Juicyscoop88/four-eyes`.

## Rules

- **Public or synthetic data only.** Nothing from FTMO, OANDA or any employer.
- **Keep it small.** A narrow thing that works and is honest about its limits.
- **Build log:** every working session adds an entry to [docs/build-log.md](docs/build-log.md): what was
  delegated, reviewed, written by hand, what went wrong, time spent. The brief requires it.
- **Mostly by directing agents.** Note in the build log what was written by hand.
- Everything in English. Never an em dash.
- Protected tests and the rules they hold are changed only by a person.
