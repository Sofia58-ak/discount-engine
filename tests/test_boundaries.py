from datetime import date
from decimal import Decimal

from discount_engine import (
    Product, CartItem, Customer, Order,
    PricingEngine, build_strategies_from_config, round_money,
)


def make_order(items, promo=None, delivery=Decimal("0.00"),
               is_first=False, last_purchase=None, created=date(2025, 5, 1)):
    return Order("o", Customer("c", last_purchase, is_first),
                 items, promo, created, delivery)


def test_rounding_half_to_even():
    # 2.5% от 1.00 = 0.025 → 0.02 (чётное)
    assert round_money(Decimal("0.025")) == Decimal("0.02")
    # 3.5% от 1.00 = 0.035 → 0.04
    assert round_money(Decimal("0.035")) == Decimal("0.04")
    # 0.005 → 0.00
    assert round_money(Decimal("0.005")) == Decimal("0.00")


def test_rounding_in_engine():
    order = make_order(
        [CartItem(Product("p", "P", Decimal("1.00"), "X"), 1)],
        delivery=Decimal("0.00"),
    )
    config = [{"type": "percent", "value": Decimal("2.5"), "name": "2.5%"}]
    result = PricingEngine(build_strategies_from_config(config)).calculate(order)
    assert result.applied_discounts[0].amount == Decimal("0.02")
    assert result.final_total == Decimal("0.98")


def test_fixed_threshold_boundary_equal():
    order = make_order(
        [CartItem(Product("p", "P", Decimal("3000.00"), "X"), 1)],
    )
    config = [{"type": "fixed", "value": 500, "threshold": 3000, "name": "500"}]
    result = PricingEngine(build_strategies_from_config(config)).calculate(order)
    assert result.final_total == Decimal("2500.00")


def test_fixed_threshold_boundary_below():
    order = make_order(
        [CartItem(Product("p", "P", Decimal("2999.99"), "X"), 1)],
    )
    config = [{"type": "fixed", "value": 500, "threshold": 3000, "name": "500"}]
    result = PricingEngine(build_strategies_from_config(config)).calculate(order)
    assert result.applied_discounts == []
    assert result.final_total == Decimal("2999.99")


def test_loyalty_boundary_30_days():
    order = make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)],
        last_purchase=date(2025, 4, 1), created=date(2025, 5, 1),
    )
    config = [{"type": "loyalty", "percent": 5, "days": 30, "name": "L"}]
    result = PricingEngine(build_strategies_from_config(config)).calculate(order)
    assert len(result.applied_discounts) == 1


def test_promo_expiry_boundary():
    order = make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)],
        promo="X", created=date(2025, 5, 1),
    )
    config = [{"type": "promo", "code": "X", "kind": "percent", "value": 10,
               "expires_at": date(2025, 5, 1), "active": True}]
    result = PricingEngine(build_strategies_from_config(config)).calculate(order)
    assert len(result.applied_discounts) == 1


def test_free_delivery_boundary_equal_not_applied():
    order = make_order(
        [CartItem(Product("p", "P", Decimal("5000.00"), "X"), 1)],
        delivery=Decimal("100.00"),
    )
    config = [{"type": "freeDelivery", "threshold": 5000, "name": "F"}]
    result = PricingEngine(build_strategies_from_config(config)).calculate(order)
    assert result.applied_discounts == []
    assert result.final_total == Decimal("5100.00")


def test_free_delivery_boundary_strictly_greater():
    order = make_order(
        [CartItem(Product("p", "P", Decimal("5000.01"), "X"), 1)],
        delivery=Decimal("100.00"),
    )
    config = [{"type": "freeDelivery", "threshold": 5000, "name": "F"}]
    result = PricingEngine(build_strategies_from_config(config)).calculate(order)
    assert len(result.applied_discounts) == 1
    assert result.final_total == Decimal("5000.01")