# Changelog: upgrading between versions

For someone who tried an earlier version. A new install needs none of this.

## From ftmo-factory (v0.3.3) to four-eyes (v0.3.4)

The plugin is now called `four-eyes`, its commands `/four-eyes:setup` and `/four-eyes:ship`. In Claude Code:
`claude plugin uninstall ftmo-factory@ftmo-factory`, `claude plugin marketplace remove ftmo-factory`, then
`claude plugin marketplace add Juicyscoop88/four-eyes` and `claude plugin install four-eyes@four-eyes`, and restart.
A repo set up before: in `.claude/settings.json` rename `ftmo-factory` to `four-eyes` (marketplace and plugin),
rename `.github/workflows/ftmo-factory.yml` and `.github/ISSUE_TEMPLATE/ftmo-factory.yml` to `four-eyes.yml`, and
move the workflow pins to `@v0.3.4`.

Since v0.3.3 the gate reports tests that already fail on the base branch instead of blocking on them (a failing
invariant still blocks), and each injected fault runs only the tests the gate counts, in parallel: on a repo with
1700 tests the gate went from about 26 minutes to 2. Since v0.3.4 a change written by hand gets blind tests at the
gate, and setup fits a mature repo (it keeps the team's agent rules possible and can correct its own draft).

## From v0.3.4 to v0.3.5

`/four-eyes:ship` shapes the issue with you before the factory starts: what, why, one example with numbers and
the expected outcome, and up to three open questions with the answer it would assume. Nothing to change in a
repo but the workflow pins (`@v0.3.5`).

## From v0.3.5 to v0.3.6

`/four-eyes:ship` starts only on a hand-over ("let the factory build it", "ship"). Asked to write or fix code,
Claude does it with you as usual and offers the hand-over once for a larger change. Move the pins to `@v0.3.6`.
The MCP server is now called `four-eyes`, like everything else: in `factory.yaml` write `mcp: [four-eyes]`
where it said `mcp: [factory]`.

## From v0.3.6 to v0.3.7

`status` is gone from the MCP (pins to `@v0.3.7`): nobody used it, the branch and the pull request already say where a change stands.

## From v0.3.7 to v0.3.8

- `foureyes summary --days 7`: the team's last days from the gate reports on the pull requests (changes,
  merged, stopped, faults caught, decisions asked, cost, time to merge). Per repo and team, never per person.
- In a folder without Four Eyes, Claude offers `/four-eyes:setup` once when what you build will be used by others.
- Setup appends a short "Working with agents here" section to `CLAUDE.md`: small pull requests along the way,
  progress written down, the gate as the check.
- Pins to `@v0.3.8`.

## From v0.3.8 to v0.3.9

A tool someone built outside the company's GitHub gets adopted by engineering. The company names its adopters
once, in the factory (`tools/foureyes/company/company.yaml`, printed by `foureyes company`): its organisation,
who adopts self-built tools, where requests go. Setup no longer asks the builder who approves; it asks for
their lead (the business owner), prepares everything locally, and with their yes files one adoption request.
The adopters create the repo; the next session pushes the branch and opens the pull request. Pins to `@v0.3.9`.

## From v0.3.9 to v0.3.10

Protected tests instead of invariants: in `factory.yaml` the suite `protected: tests/protected` (or keep
`invariants:`, both work), and `tests/protected/**` under `owned`. No YAML or ids needed: a protected test is an
ordinary test that people own, a failing one always blocks, and no agent edits it. Setup proposes the rules
itself from what the tool does and asks only to confirm. Pins to `@v0.3.10`.

## From v0.3.10 to v0.3.11

Cleanup, no change in behavior: one name inside and out (the `protected` suite, named `rules:`; a factory.yaml
with `invariants:` still works), the report in its own module, the CLI as a table of commands. Fixed: the
autopilot's run record referred to an undefined proposal. Pins to `@v0.3.11`.

## From v0.3.11 to v0.3.12

Spec first. A change to risky code without a task (an empty or one-line pull request description) is blocked
with one line: write what, why and one example; the tester writes its tests from it. Docs and low-risk paths
are never asked. Setup no longer proposes protected tests: it leaves an empty `tests/protected/` where a lead or
senior moves a test once it matters. In the caller workflow add `types: [opened, synchronize, reopened, edited]`
to `pull_request`, so a spec added later reruns the gate. Pins to `@v0.3.12`.

## From v0.3.12 to v0.3.13

Found by running Anna's whole path for real (setup, adoption request, repo by the adopters, pull request, gate):
- Without `ANTHROPIC_API_KEY` the review job is skipped with a notice instead of failing.
- Without a tester the gate says why ("no independent tests yet: the tester needs the key"), not only "0 of 13".
- Setup asks a non-engineer at most who their lead is (and the design system for a screen); the money tier
  and the owned paths it decides itself, for the adopters to review.
- The key is best set once for the whole organisation. Pins to `@v0.3.13`.

## From v0.3.13 to v0.3.14

Found by running case 2 for real: a project installed with pip, with no `python` in factory.yaml, had its
suites run in the interpreter that runs foureyes (the plugin's own, without pytest or the project), so the
Stop hook and the gate saw "no report". Now the suites run in the repo's `.venv` if there is one, else the
`python` on PATH (in CI, the runner's). Pins to `@v0.3.14`.

## From v0.3.14 to v0.3.15

`/decide` works on any pull request, not only the autopilot's: its description is the task, the gate's last
comment the cards. An agent's JSON with a sentence around it is read instead of crashing. Pins to `@v0.3.15`.

## From v0.3.15 to v0.3.16

A decision is a spec update: the gate asks a person to answer each question in one sentence in the pull request
description (in Claude Code: just say it); the gate runs again and the tester checks it. `/decide` stays for
the autopilot's own pull requests. The CLAUDE.md section from setup says the same. Pins to `@v0.3.16`.

## From v0.3.16 to v0.3.17

The gate's tester is told where the source is (`source` in `factory.yaml`, not always `src/`), and when it writes no
tests the gate blocks with its own words instead of only "0 of 28". Pins to `@v0.3.17`.

## From v0.3.17 to v0.3.18

A failing blind test the gate wrote is shown in the report (*What the tester expected*): it exists only in the
gate's copy, so a person could not judge it before. Pins to `@v0.3.18`.

## From v0.3.18 to v0.3.19

The gate's blind tests for a change written by hand are written once per spec, get a round for what they
missed, and are committed to the pull request as the tester: the same branch gets the same verdict. The gate
no longer blocks owned files (a block that never cleared, even after the owner approved); it reports them, and
CODEOWNERS with branch protection enforces the approval. Setup offers branch protection. The workflow's gate
job needs `contents: write` (the template already grants it). Pins to `@v0.3.19`.

## From v0.3.19 to v0.3.20

A source that is itself a package (`babel/`, not `src/`) is imported from its parent: before, its modules could
shadow Python's own and pytest wrote no report. The reviewer reads the change without the factory's own records
(`.factory/`, `gate-report.md`). Pins to `@v0.3.20`.

## From v0.3.20 to v0.3.21

Only the factory's tester counts as the tester: its tests carry a signature made with a key only CI holds
(`FOUREYES_KEY`; the workflows pass the CI's API key). An unsigned or changed test in the tester's folder counts
as the author's. The pull request's tests run without the factory's secrets in their environment. Prompts go to
`claude` through stdin (a large diff overflowed the argument list). Pins to `@v0.3.21`.

## From v0.3.21 to v0.3.22

`sandbox: true` in factory.yaml runs the change's code (its tests, every injected fault) in Anthropic's Sandbox
Runtime: no network, no home folder, no secrets. The workflows install it when a repo asks for it and run on
Ubuntu 24.04 (26.04 refuses its nested user namespace). `sast: true` runs Semgrep with pinned rules on the changed
lines and pip-audit on new dependencies; a finding blocks on the strictest tier. Pins to `@v0.3.22`.
