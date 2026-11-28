"""Blind tests for 'Reject dust fills'. Written from the task and invariants/orders.yaml only."""

from decimal import Decimal

import pytest

from orders import Order, OrderRejected, OrderStatus, Side, apply_fill, cancel, check_min_fill

PRICE = Decimal("100")


def make(qty="10", min_fill=None, side=Side.BUY, limit=PRICE) -> Order:
    return Order(
        id="o-1",
        side=side,
        qty=Decimal(qty),
        limit_price=limit,
        min_fill_qty=None if min_fill is None else Decimal(min_fill),
    )


def snapshot(order: Order):
    return order.status, list(order.fills)


def test_default_min_fill_is_none():
    """Interface: min_fill_qty is optional, None by default."""
    order = Order(id="o-1", side=Side.BUY, qty=Decimal("10"), limit_price=PRICE)
    assert order.min_fill_qty is None


def test_no_minimum_accepts_tiny_fill():
    """A2: a minimum of None means no minimum; behavior is unchanged."""
    order = make("10")
    apply_fill(order, Decimal("0.001"), PRICE)
    assert order.filled_qty == Decimal("0.001")
    assert order.status is OrderStatus.PARTIALLY_FILLED
    check_min_fill(make("10"), Decimal("0.001"))  # must not raise


def test_example_fill_below_minimum_rejected():
    """Task example: order for 10, minimum 2, a fill of 1 is rejected."""
    order = make("10", "2")
    with pytest.raises(OrderRejected):
        apply_fill(order, Decimal("1"), PRICE)


def test_example_last_piece_accepted_after_4_and_5():
    """Task example: after fills of 4 and 5, a fill of 1 is accepted because it is exactly what remains."""
    order = make("10", "2")
    apply_fill(order, Decimal("4"), PRICE)
    apply_fill(order, Decimal("5"), PRICE)
    apply_fill(order, Decimal("1"), PRICE)
    assert order.filled_qty == Decimal("10")
    assert order.status is OrderStatus.FILLED
    assert [f.qty for f in order.fills] == [Decimal("4"), Decimal("5"), Decimal("1")]


def test_fill_equal_to_minimum_accepted():
    """A1: a fill exactly equal to the minimum fill size is accepted."""
    order = make("10", "2")
    apply_fill(order, Decimal("2"), PRICE)
    assert order.filled_qty == Decimal("2")
    assert order.status is OrderStatus.PARTIALLY_FILLED


def test_fill_just_below_minimum_rejected():
    """A1: only a fill strictly smaller than the minimum is rejected (one tick below)."""
    order = make("10", "2")
    with pytest.raises(OrderRejected):
        apply_fill(order, Decimal("1.99"), PRICE)


def test_fill_equal_to_minimum_with_other_exponent_accepted():
    """A1: equality is numeric, so 2.00 against a minimum of 2 is accepted."""
    order = make("10", "2")
    apply_fill(order, Decimal("2.00"), PRICE)
    assert order.filled_qty == Decimal("2")


def test_check_min_fill_direct():
    """Interface: check_min_fill returns None for a valid fill and raises OrderRejected for dust."""
    order = make("10", "2")
    assert check_min_fill(order, Decimal("2")) is None
    assert check_min_fill(order, Decimal("3")) is None
    assert check_min_fill(order, Decimal("10")) is None
    with pytest.raises(OrderRejected):
        check_min_fill(order, Decimal("1"))


def test_rejected_dust_leaves_partially_filled_order_untouched():
    """A6: a dust fill is rejected with a readable reason; no fill added, status unchanged (ORD-4)."""
    order = make("10", "2")
    apply_fill(order, Decimal("3"), PRICE)
    before = snapshot(order)
    with pytest.raises(OrderRejected) as exc:
        apply_fill(order, Decimal("1"), PRICE)
    assert str(exc.value).strip(), "rejection must carry a readable reason"
    assert snapshot(order) == before
    assert order.status is OrderStatus.PARTIALLY_FILLED
    assert order.filled_qty == Decimal("3")


def test_rejected_dust_on_new_order_stays_new():
    """A6 + ORD-4: a rejected dust fill on a fresh order leaves it NEW with no fills."""
    order = make("10", "2")
    with pytest.raises(OrderRejected):
        apply_fill(order, Decimal("0.5"), PRICE)
    assert order.status is OrderStatus.NEW
    assert order.fills == []


def test_remaining_below_minimum_only_exact_remaining_passes():
    """A5: when remaining is below the minimum, only exactly the remaining is accepted."""
    order = make("10", "4")
    apply_fill(order, Decimal("7"), PRICE)  # remaining 3 < min 4
    with pytest.raises(OrderRejected):
        apply_fill(order, Decimal("2"), PRICE)
    assert order.filled_qty == Decimal("7")
    apply_fill(order, Decimal("3"), PRICE)
    assert order.status is OrderStatus.FILLED


def test_minimum_larger_than_quantity_fills_only_in_one_go():
    """A4: a minimum above the order quantity is allowed; only a fill of the whole remaining passes."""
    order = make("10", "50")
    with pytest.raises(OrderRejected):
        apply_fill(order, Decimal("9"), PRICE)
    assert order.status is OrderStatus.NEW and order.fills == []
    apply_fill(order, Decimal("10"), PRICE)
    assert order.status is OrderStatus.FILLED


@pytest.mark.parametrize("bad_min", ["0", "-1", "-0.01"])
def test_non_positive_minimum_is_rejected(bad_min):
    """A3: a minimum fill size that is zero or negative is invalid; apply_fill rejects and changes nothing."""
    order = make("10", bad_min)
    with pytest.raises(OrderRejected):
        apply_fill(order, Decimal("5"), PRICE)
    assert order.status is OrderStatus.NEW and order.fills == []


def test_non_positive_minimum_rejects_even_full_fill():
    """A3: an invalid minimum rejects in apply_fill, even for a fill of exactly the remaining quantity."""
    order = make("10", "0")
    with pytest.raises(OrderRejected):
        apply_fill(order, Decimal("10"), PRICE)
    assert order.status is OrderStatus.NEW and order.fills == []


def test_overfill_still_rejected_when_above_minimum():
    """A7 + ORD-1: a fill at or above the minimum that exceeds the remaining is still rejected."""
    order = make("10", "2")
    apply_fill(order, Decimal("6"), PRICE)
    before = snapshot(order)
    with pytest.raises(OrderRejected):
        apply_fill(order, Decimal("5"), PRICE)
    assert snapshot(order) == before
    assert order.filled_qty <= order.qty


@pytest.mark.parametrize("side,price", [(Side.BUY, Decimal("100.5")), (Side.SELL, Decimal("99.5"))])
def test_limit_breach_still_rejected_for_valid_size(side, price):
    """A7 + ORD-2: a fill of valid size (even exactly the remaining) is still rejected past the limit price."""
    order = make("10", "2", side=side)
    with pytest.raises(OrderRejected):
        apply_fill(order, Decimal("10"), price)
    assert order.status is OrderStatus.NEW and order.fills == []


@pytest.mark.parametrize("bad_qty", ["0", "-1"])
def test_non_positive_quantity_still_rejected(bad_qty):
    """A7: a non-positive fill quantity is still rejected, with or without a minimum."""
    for order in (make("10"), make("10", "2")):
        with pytest.raises(OrderRejected):
            apply_fill(order, Decimal(bad_qty), PRICE)
        assert order.status is OrderStatus.NEW and order.fills == []


def test_terminal_orders_still_rejected():
    """A7 + ORD-3: filled or canceled orders with a minimum never change again."""
    filled = make("10", "2")
    apply_fill(filled, Decimal("10"), PRICE)
    canceled = make("10", "2")
    apply_fill(canceled, Decimal("4"), PRICE)
    cancel(canceled)
    for order in (filled, canceled):
        before = snapshot(order)
        with pytest.raises(OrderRejected):
            apply_fill(order, Decimal("2"), PRICE)
        assert snapshot(order) == before


def test_minimum_of_one_accepts_fill_above_it():
    """A3: only zero or negative minimums are invalid; with minimum 1 a fill of 3 is accepted and recorded."""
    order = make("10", "1")
    apply_fill(order, Decimal("3"), PRICE)
    assert order.status is OrderStatus.PARTIALLY_FILLED
    assert order.filled_qty == Decimal("3")
    assert [(f.qty, f.price) for f in order.fills] == [(Decimal("3"), PRICE)]


def test_minimum_of_one_accepts_fill_equal_to_it():
    """A1 + A3: with minimum 1, a fill of exactly 1 is accepted (positive minimum is valid)."""
    order = make("10", "1")
    apply_fill(order, Decimal("1"), PRICE)
    assert order.status is OrderStatus.PARTIALLY_FILLED
    assert [f.qty for f in order.fills] == [Decimal("1")]
    assert check_min_fill(make("10", "1"), Decimal("1")) is None


def test_minimum_of_one_rejects_half_as_dust_and_leaves_order_untouched():
    """A1 + A6: with minimum 1, a fill of 0.5 is dust; rejected and the order is left untouched."""
    order = make("10", "1")
    apply_fill(order, Decimal("3"), PRICE)
    apply_fill(order, Decimal("1"), PRICE)
    before = snapshot(order)
    with pytest.raises(OrderRejected):
        apply_fill(order, Decimal("0.5"), PRICE)
    assert snapshot(order) == before
    assert order.filled_qty == Decimal("4")
    assert order.status is OrderStatus.PARTIALLY_FILLED


def test_minimum_of_one_dust_on_new_order_stays_new():
    """A6: with minimum 1, a fill of 0.5 on a fresh order is rejected; the order stays NEW with no fills."""
    order = make("10", "1")
    with pytest.raises(OrderRejected):
        apply_fill(order, Decimal("0.5"), PRICE)
    assert order.status is OrderStatus.NEW and order.fills == []


def test_fractional_minimum_accepts_fill_equal_to_it():
    """A1 + A3: a minimum of 0.5 is valid; a fill of 0.5 is accepted."""
    order = make("10", "0.5")
    apply_fill(order, Decimal("0.5"), PRICE)
    assert order.status is OrderStatus.PARTIALLY_FILLED
    assert [f.qty for f in order.fills] == [Decimal("0.5")]
    assert check_min_fill(make("10", "0.5"), Decimal("0.5")) is None


def test_fractional_minimum_rejects_fill_below_it():
    """A1 + A6: with minimum 0.5, a fill of 0.4 is dust; rejected and the order is unchanged."""
    order = make("10", "0.5")
    with pytest.raises(OrderRejected):
        apply_fill(order, Decimal("0.4"), PRICE)
    assert order.status is OrderStatus.NEW and order.fills == []
    with pytest.raises(OrderRejected):
        check_min_fill(make("10", "0.5"), Decimal("0.4"))


def test_open_check_min_fill_rejects_invalid_minimum_directly():
    """Should check_min_fill itself raise for a zero or negative minimum, or is that only apply_fill's job (A3)?"""
    with pytest.raises(OrderRejected):
        check_min_fill(make("10", "0"), Decimal("5"))
