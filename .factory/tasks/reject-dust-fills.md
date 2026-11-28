# Reject dust fills

Some venues send tiny partial fills that cost us more in fees than they are worth. Traders want to set a minimum fill size on an order (optional, none by default). A fill smaller than that is rejected, unless it is exactly what remains of the order.

Example: an order for 10 with a minimum fill of 2. A fill of 1 is rejected. After fills of 4 and 5, a fill of 1 is accepted, because it is exactly what remains.

## Interface

In `src/orders/model.py`, one new optional field at the end of `Order`:

```python
min_fill_qty: Decimal | None = None
```

In `src/orders/engine.py`, one new function, exported from `orders/__init__.py`:

```python
def check_min_fill(order: Order, qty: Decimal) -> None:
    """Raise OrderRejected if qty is below the order's minimum fill size and is not exactly the remaining quantity."""
```

`apply_fill(order, qty, price)` keeps its signature and calls `check_min_fill` among its checks, before any state change.

## Assumptions

- A1. A fill exactly equal to the minimum fill size is accepted; only a fill strictly smaller is rejected.
- A2. A minimum fill size of `None` (the default) means no minimum: behavior is unchanged for every existing order.
- A3. A minimum fill size that is zero or negative is invalid: `apply_fill` rejects with `OrderRejected`, since a limit that can never bind is most likely a mistake.
- A4. A minimum larger than the order quantity is allowed. Then only a fill of exactly the remaining quantity can pass, so the order can only be filled in one go.
- A5. "Exactly what remains" means `qty == order.remaining_qty` at the time of the fill, so the final piece of an order is always accepted, however small.
- A6. A dust fill is rejected with `OrderRejected` and a readable reason; the order is left untouched (no fill added, status unchanged).
- A7. The existing checks keep their meaning: a terminal order, a non-positive quantity, an overfill and a limit price breach are still rejected for their own reasons. The minimum fill check only decides among otherwise valid fills.
- A8. The minimum is set when the order is created and is not changed afterwards; there is no setter or amend operation.
