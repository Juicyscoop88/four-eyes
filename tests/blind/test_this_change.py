# Four Eyes tester: spec 127e340e5f75 sig 20b6e8359d84ef4df5f049fe02750bc7
"""Blind tests for #16: reject dust fills (minimum fill size on an order)."""

from decimal import Decimal

import pytest

from orders import Order, OrderRejected, OrderStatus, Side, apply_fill, cancel, check_min_fill

D = Decimal


def make(qty="10", min_fill=None, side=Side.BUY, limit="100"):
    return Order(id="o-1", side=side, qty=D(qty), limit_price=D(limit), min_fill_qty=None if min_fill is None else D(min_fill))


def assert_untouched(order, status, fills):
    assert order.status is status
    assert order.fills == fills


def test_default_min_fill_is_none():
    """Interface/A2: min_fill_qty is optional and None by default."""
    order = Order(id="o-1", side=Side.BUY, qty=D("10"), limit_price=D("100"))
    assert order.min_fill_qty is None


def test_no_minimum_accepts_tiny_fill():
    """A2: a minimum of None means no minimum; behavior is unchanged for existing orders."""
    order = make(min_fill=None)
    apply_fill(order, D("0.001"), D("100"))
    assert order.filled_qty == D("0.001")
    assert order.status is OrderStatus.PARTIALLY_FILLED
    check_min_fill(make(), D("0.001"))  # must not raise


def test_example_fill_below_minimum_rejected_order_untouched():
    """Example + A6: order 10, min 2, a fill of 1 is rejected with a readable reason; order untouched."""
    order = make(min_fill="2")
    with pytest.raises(OrderRejected) as exc:
        apply_fill(order, D("1"), D("100"))
    assert str(exc.value).strip()
    assert_untouched(order, OrderStatus.NEW, [])


def test_example_last_piece_equal_to_remaining_accepted():
    """Example: after fills of 4 and 5, a fill of 1 is accepted because it is exactly what remains."""
    order = make(min_fill="2")
    apply_fill(order, D("4"), D("100"))
    apply_fill(order, D("5"), D("100"))
    apply_fill(order, D("1"), D("100"))
    assert order.filled_qty == D("10")
    assert order.remaining_qty == D("0")
    assert order.status is OrderStatus.FILLED


def test_fill_equal_to_minimum_accepted():
    """A1: a fill exactly equal to the minimum fill size is accepted."""
    order = make(min_fill="2")
    apply_fill(order, D("2"), D("100"))
    assert order.filled_qty == D("2")
    assert order.status is OrderStatus.PARTIALLY_FILLED
    check_min_fill(make(min_fill="2"), D("2"))  # must not raise


def test_fill_just_below_minimum_rejected():
    """A1: only a fill strictly smaller than the minimum is rejected (one tick below)."""
    order = make(min_fill="2")
    with pytest.raises(OrderRejected):
        apply_fill(order, D("1.99"), D("100"))
    assert_untouched(order, OrderStatus.NEW, [])
    with pytest.raises(OrderRejected):
        check_min_fill(make(min_fill="2"), D("1.99"))


def test_fill_just_above_minimum_accepted():
    """A1: a fill above the minimum is accepted."""
    order = make(min_fill="2")
    apply_fill(order, D("2.01"), D("100"))
    assert order.filled_qty == D("2.01")


def test_dust_rejected_on_partially_filled_order_leaves_it_untouched():
    """A6: a dust fill on a partially filled order adds no fill and keeps PARTIALLY_FILLED."""
    order = make(min_fill="2")
    apply_fill(order, D("4"), D("100"))
    fills = list(order.fills)
    with pytest.raises(OrderRejected):
        apply_fill(order, D("1"), D("100"))
    assert_untouched(order, OrderStatus.PARTIALLY_FILLED, fills)
    assert order.filled_qty == D("4")


def test_below_minimum_but_not_equal_to_remaining_rejected():
    """A5: the exception is only qty == remaining_qty; a dust fill smaller than the remainder is rejected."""
    order = make(min_fill="2")
    apply_fill(order, D("4"), D("100"))
    apply_fill(order, D("4.5"), D("100"))  # remaining 1.5, below the minimum
    with pytest.raises(OrderRejected):
        apply_fill(order, D("1"), D("100"))
    assert order.filled_qty == D("8.5")
    apply_fill(order, D("1.5"), D("100"))
    assert order.status is OrderStatus.FILLED


def test_minimum_above_order_qty_only_full_fill_passes():
    """A4: a minimum larger than the order quantity is allowed; only a fill of exactly the remaining passes."""
    order = make(qty="10", min_fill="50")
    with pytest.raises(OrderRejected):
        apply_fill(order, D("9"), D("100"))
    assert_untouched(order, OrderStatus.NEW, [])
    apply_fill(order, D("10"), D("100"))
    assert order.status is OrderStatus.FILLED


@pytest.mark.parametrize("bad_min", ["0", "-1"])
def test_non_positive_minimum_rejected_by_apply_fill(bad_min):
    """A3: a minimum fill size that is zero or negative is invalid; apply_fill rejects and leaves the order untouched."""
    order = make(min_fill=bad_min)
    with pytest.raises(OrderRejected):
        apply_fill(order, D("5"), D("100"))
    assert_untouched(order, OrderStatus.NEW, [])


def test_overfill_still_rejected_with_minimum():
    """A7/ORD-1: an overfill above the minimum is still rejected; the minimum check does not loosen it."""
    order = make(qty="10", min_fill="2")
    apply_fill(order, D("4"), D("100"))
    with pytest.raises(OrderRejected):
        apply_fill(order, D("7"), D("100"))
    assert order.filled_qty == D("4")


def test_limit_breach_still_rejected_with_minimum():
    """A7/ORD-2: a fill above the minimum but beyond the limit price is still rejected."""
    buy = make(min_fill="2", side=Side.BUY, limit="100")
    with pytest.raises(OrderRejected):
        apply_fill(buy, D("5"), D("100.5"))
    assert_untouched(buy, OrderStatus.NEW, [])
    sell = make(min_fill="2", side=Side.SELL, limit="100")
    with pytest.raises(OrderRejected):
        apply_fill(sell, D("5"), D("99.5"))
    assert_untouched(sell, OrderStatus.NEW, [])


def test_non_positive_qty_still_rejected_with_minimum():
    """A7: a non-positive quantity is still rejected when a minimum is set."""
    order = make(min_fill="2")
    for q in (D("0"), D("-3")):
        with pytest.raises(OrderRejected):
            apply_fill(order, q, D("100"))
    assert_untouched(order, OrderStatus.NEW, [])


def test_terminal_order_still_rejected_even_for_remaining_sized_fill():
    """A7/ORD-3: a canceled order rejects a fill even if it would pass the minimum check."""
    order = make(min_fill="2")
    apply_fill(order, D("4"), D("100"))
    cancel(order)
    fills = list(order.fills)
    with pytest.raises(OrderRejected):
        apply_fill(order, D("6"), D("100"))
    assert_untouched(order, OrderStatus.CANCELED, fills)


def test_check_min_fill_does_not_change_order():
    """Interface: check_min_fill only raises or returns None; it never changes the order."""
    order = make(min_fill="2")
    assert check_min_fill(order, D("3")) is None
    with pytest.raises(OrderRejected):
        check_min_fill(order, D("1"))
    assert_untouched(order, OrderStatus.NEW, [])
    assert order.min_fill_qty == D("2")


def test_open_check_min_fill_rejects_non_positive_minimum():
    """Should check_min_fill itself reject a zero minimum, or is A3 only enforced inside apply_fill?"""
    with pytest.raises(OrderRejected):
        check_min_fill(make(min_fill="0"), D("5"))
