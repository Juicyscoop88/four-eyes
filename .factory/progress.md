# Progress

## Done
- Task `reject-dust-fills`: spec, interface and assumptions A1-A8 in `.factory/tasks/reject-dust-fills.md`.
- Stubs: `Order.min_fill_qty` field, `check_min_fill` (raises NotImplementedError), exported.

- Implemented `check_min_fill`, called in `apply_fill` after the other checks, before any state change. Unit tests added. `uv run pytest` green (63).

## Next
- Review and gate.

## Open questions
- Person to confirm or change assumptions A1-A8.
