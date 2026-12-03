## Four Eyes gate

✅ **Passed.** A person approves the merge. Tier **money**.

### Decide only these

Answer each in one sentence in the pull request description, the spec (in Claude Code just say it): the gate runs again and the tester checks your answer. On a pull request the autopilot made, reply `/decide 1 keep` instead and it changes the code itself.

**1. Where should an invalid (zero or negative) minimum be rejected?**  
`src/orders/engine.py:35`: A3 says a zero or negative minimum is invalid, but the check lives in check_min_fill, which also runs on the happy path only when a minimum is set. A tester test (test_open_check_min_fill_rejects_invalid_minimum_directly) asks whether check_min_fill itself should raise. A test cannot settle which layer owns validation, and the invalid minimum is only caught at fill time, not at order creation.
- **keep**: check_min_fill raises on every fill call, so a bad order can never be filled but can still be created
- **construct**: also validate in Order.__post_init__ so a bad order cannot be created
- **apply_fill**: move the check into apply_fill only and make check_min_fill assume a valid minimum

**2. Is it acceptable that the min-fill check depends on earlier checks for overfill and non-positive qty, with the protected tests barely covering the new lines?**  
`src/orders/engine.py:20`: check_min_fill runs after the price checks and relies on earlier checks for non-positive qty and overfill. The gate shows protected tests caught only 1 of 8 injected faults, so the ordering and the interplay with ORD-1 to ORD-4 rest mostly on author and tester tests. A qty bigger than remaining that equals neither the minimum nor the remaining depends entirely on the earlier overfill check.
- **keep**: ordering as is, rely on the tester tests
- **protect**: promote the blind tests for A6/A7 into the protected suite
- **guard**: make check_min_fill self-contained by rejecting qty <= 0 or qty > remaining itself

**3. Should the final piece below the minimum always be accepted?**  
`src/orders/engine.py:36`: A5 compares qty to remaining_qty with Decimal equality, so the last piece is accepted however small. A minimum above the order quantity (A4) then forces a single full fill. These are business choices a trader may not expect, since a venue can then send dust as the final piece without a fee limit.
- **keep**: always accept qty == remaining, however small
- **floor**: also require a small absolute floor for the last piece
- **reject**: do not allow a minimum above the order quantity (A4)

> Adds an optional minimum fill size to Order and a check_min_fill call in apply_fill; the logic is small and matches A1-A8, but the gate shows weak protected coverage and one open design question needs a person.

<details><summary>The plan made 8 assumptions where the issue was silent. Change any with <code>/decide A3 what it should be</code></summary>

- **A1** A fill exactly equal to the minimum fill size is accepted; only a fill strictly smaller is rejected.
- **A2** A minimum fill size of `None` (the default) means no minimum: behavior is unchanged for every existing order.
- **A3** A minimum fill size that is zero or negative is invalid: `apply_fill` rejects with `OrderRejected`, since a limit that can never bind is most likely a mistake.
- **A4** A minimum larger than the order quantity is allowed. Then only a fill of exactly the remaining quantity can pass, so the order can only be filled in one go.
- **A5** "Exactly what remains" means `qty == order.remaining_qty` at the time of the fill, so the final piece of an order is always accepted, however small.
- **A6** A dust fill is rejected with `OrderRejected` and a readable reason; the order is left untouched (no fill added, status unchanged).
- **A7** The existing checks keep their meaning: a terminal order, a non-positive quantity, an overfill and a limit price breach are still rejected for their own reasons. The minimum fill check only decides among otherwise valid fills.
- **A8** The minimum is set when the order is created and is not changed afterwards; there is no setter or amend operation.

</details>

### Tests

37 tests ran, 0 failed.

### Do the tests prove anything?

8 small faults were injected into the changed lines, one at a time.

| Tests | Written by | Caught | Counts |
|---|---|---|---|
| author | whoever wrote the code | 4 of 8 | no, nobody checks their own work |
| tester | the tester, who never saw the code | 8 of 8 | yes |
| protected | people own them | 1 of 8 | yes |
| **tester + protected** | | **8 of 8** (100%, needs 80%) | |

### For the owners of the protected tests

The protected tests caught 1 of 8 faults in this change: they do not exercise it yet. The tester (blind) proposes an extension in `.factory/proposals/reject-dust-fills/tests/invariants/test_orders.py`. With it, the protected tests catch **1 of 8**, and it passes on the current code. Only an owner can accept it.

### Provenance

- change: `37c407cf2c..72cb6168fb`, 7 files
- requested by: Juicyscoop88; approver must be someone else
- agents that checked it: author (sonnet, $0.089), tester (opus, $0.170), author (sonnet, $0.073), reviewer (sonnet, $0.025), tester (opus, $0.076), tester (opus, $0.232), reviewer (sonnet, $0.033); total $0.698
- gate run: 2026-11-28 18:03 UTC

<!-- four-eyes-stats {"passed": true, "tier": "money", "files": 7, "tests_run": 37, "failures": 0, "preexisting": 0, "mutants": 8, "caught": 8, "cards": 11, "blind_written": false, "cost_usd": 0.6984} -->

<!-- four-eyes-cards [{"where": "src/orders/engine.py:35", "why": "A3 says a zero or negative minimum is invalid, but the check lives in check_min_fill, which also runs on the happy path only when a minimum is set. A tester test (test_open_check_min_fill_rejects_invalid_minimum_directly) asks whether check_min_fill itself should raise. A test cannot settle which layer owns validation, and the invalid minimum is only caught at fill time, not at order creation.", "question": "Where should an invalid (zero or negative) minimum be rejected?", "options": ["keep: check_min_fill raises on every fill call, so a bad order can never be filled but can still be created", "construct: also validate in Order.__post_init__ so a bad order cannot be created", "apply_fill: move the check into apply_fill only and make check_min_fill assume a valid minimum"], "id": "1"}, {"where": "src/orders/engine.py:20", "why": "check_min_fill runs after the price checks and relies on earlier checks for non-positive qty and overfill. The gate shows protected tests caught only 1 of 8 injected faults, so the ordering and the interplay with ORD-1 to ORD-4 rest mostly on author and tester tests. A qty bigger than remaining that equals neither the minimum nor the remaining depends entirely on the earlier overfill check.", "question": "Is it acceptable that the min-fill check depends on earlier checks for overfill and non-positive qty, with the protected tests barely covering the new lines?", "options": ["keep: ordering as is, rely on the tester tests", "protect: promote the blind tests for A6/A7 into the protected suite", "guard: make check_min_fill self-contained by rejecting qty <= 0 or qty > remaining itself"], "id": "2"}, {"where": "src/orders/engine.py:36", "why": "A5 compares qty to remaining_qty with Decimal equality, so the last piece is accepted however small. A minimum above the order quantity (A4) then forces a single full fill. These are business choices a trader may not expect, since a venue can then send dust as the final piece without a fee limit.", "question": "Should the final piece below the minimum always be accepted?", "options": ["keep: always accept qty == remaining, however small", "floor: also require a small absolute floor for the last piece", "reject: do not allow a minimum above the order quantity (A4)"], "id": "3"}, {"id": "A1", "question": "A fill exactly equal to the minimum fill size is accepted; only a fill strictly smaller is rejected.", "options": ["keep"]}, {"id": "A2", "question": "A minimum fill size of `None` (the default) means no minimum: behavior is unchanged for every existing order.", "options": ["keep"]}, {"id": "A3", "question": "A minimum fill size that is zero or negative is invalid: `apply_fill` rejects with `OrderRejected`, since a limit that can never bind is most likely a mistake.", "options": ["keep"]}, {"id": "A4", "question": "A minimum larger than the order quantity is allowed. Then only a fill of exactly the remaining quantity can pass, so the order can only be filled in one go.", "options": ["keep"]}, {"id": "A5", "question": "\"Exactly what remains\" means `qty == order.remaining_qty` at the time of the fill, so the final piece of an order is always accepted, however small.", "options": ["keep"]}, {"id": "A6", "question": "A dust fill is rejected with `OrderRejected` and a readable reason; the order is left untouched (no fill added, status unchanged).", "options": ["keep"]}, {"id": "A7", "question": "The existing checks keep their meaning: a terminal order, a non-positive quantity, an overfill and a limit price breach are still rejected for their own reasons. The minimum fill check only decides among otherwise valid fills.", "options": ["keep"]}, {"id": "A8", "question": "The minimum is set when the order is created and is not changed afterwards; there is no setter or amend operation.", "options": ["keep"]}] -->
