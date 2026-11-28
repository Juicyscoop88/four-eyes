# Silent failures: plain Claude Code, then FourEyes on its fix

Plain Claude Code (the author's model, the issue only, may run the tests) fixed each bug and said it was done. The maintainers' hidden tests judged the fix; FourEyes checked the same change as any pull request.

| | Gate blocked | Gate passed |
|---|---|---|
| **Fix wrong** (hidden tests fail) | **1 stopped** | 0 missed |
| Fix right | 2 false alarm | 3 passed |

Plain Claude Code's fix was wrong in 1 of 6 bugs, and said done every time.

| Bug | Fix right | Gate | Why it blocked |
|---|---|---|---|
| #1246 compact-currency-thousand | yes | blocked | 6 of the tester's tests fail |
| #1288 js-crlf-lines | yes | blocked | 2 of the tester's tests fail |
| #1291 gmt-negative-fraction | yes | passed | - |
| #1428 catalog-context-identical | yes | passed | - |
| #1430 compact-plural-rounding | no | blocked | independent tests caught 0 of 1 injected faults, tier money needs 80% |
| #1483 message-compare-other | yes | passed | - |

Total cost $2.29.
