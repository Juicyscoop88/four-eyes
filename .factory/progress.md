# Progress

## Done
- Task `reject-dust-fills`: spec, interface and assumptions A1-A8 in `.factory/tasks/reject-dust-fills.md`.
- Stubs: `Order.min_fill_qty` field, `check_min_fill` (raises NotImplementedError), exported.

## Next
- Tester writes blind tests; then implement `check_min_fill` and call it in `apply_fill`.

## Open questions
- Person to confirm or change assumptions A1-A8.
