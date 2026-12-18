from datetime import date
from decimal import Decimal

import pytest

from discount_engine import (
    Product, CartItem, Customer, Order,
    DiscountContext,
    PercentDiscount, FixedDiscount, ThreeForTwoDiscount,
    PromoCodeDiscount, LoyaltyDiscount, FreeDeliveryDiscount,
    FirstOrderDiscount, round_money,
)


def make_order(items=None, promo=None, delivery=Decimal("100.00"),
               is_first=False, last_purchase=None, created=date(2025, 5, 1)):
    if items is None:
        items = [CartItem(Product("p", "Prod", Decimal("100.00"), "Книги"), 1)]
    return Order(
        id="o1",
        customer=Customer("c1", last_purchase, is_first),
        items=items,
        promo_code=promo,
        created_at=created,
        delivery_cost=delivery,
    )


def test_percent_positive():
    ctx = DiscountContext(make_order([CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)]))
    applied = PercentDiscount(Decimal("10"), "10%").apply(ctx)
    assert applied is not None
    assert applied.amount == Decimal("100.00")
    assert ctx.items_total == Decimal("900.00")


def test_percent_not_applied_empty_cart():
    ctx = DiscountContext(make_order(items=[]))
    assert PercentDiscount(Decimal("10"), "10%").apply(ctx) is None


def test_fixed_positive():
    ctx = DiscountContext(make_order([CartItem(Product("p", "P", Decimal("3000.00"), "X"), 1)]))
    applied = FixedDiscount(Decimal("500"), Decimal("3000"), "500").apply(ctx)
    assert applied is not None
    assert applied.amount == Decimal("500.00")


def test_fixed_below_threshold():
    ctx = DiscountContext(make_order([CartItem(Product("p", "P", Decimal("2999.99"), "X"), 1)]))
    assert FixedDiscount(Decimal("500"), Decimal("3000"), "500").apply(ctx) is None


def test_three_for_two_positive():
    p = Product("b", "Book", Decimal("100.00"), "Книги")
    ctx = DiscountContext(make_order([CartItem(p, 3)]))
    applied = ThreeForTwoDiscount("Книги").apply(ctx)
    assert applied is not None
    assert applied.amount == Decimal("100.00")
    assert ctx.items_total == Decimal("200.00")


def test_three_for_two_not_enough_units():
    p = Product("b", "Book", Decimal("100.00"), "Книги")
    ctx = DiscountContext(make_order([CartItem(p, 2)]))
    assert ThreeForTwoDiscount("Книги").apply(ctx) is None


def test_promo_percent_positive():
    ctx = DiscountContext(make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)], promo="SALE"
    ))
    applied = PromoCodeDiscount("SALE", "percent", Decimal("15"), active=True).apply(ctx)
    assert applied is not None
    assert applied.amount == Decimal("150.00")
    assert ctx.promo_applied


def test_promo_wrong_code():
    ctx = DiscountContext(make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)], promo="OTHER"
    ))
    assert PromoCodeDiscount("SALE", "percent", Decimal("15")).apply(ctx) is None


def test_promo_expired():
    ctx = DiscountContext(make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)],
        promo="SALE", created=date(2025, 5, 2),
    ))
    d = PromoCodeDiscount("SALE", "percent", Decimal("15"),
                          expires_at=date(2025, 5, 1))
    assert d.apply(ctx) is None


def test_promo_expires_inclusive():
    ctx = DiscountContext(make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)],
        promo="SALE", created=date(2025, 5, 1),
    ))
    d = PromoCodeDiscount("SALE", "percent", Decimal("15"),
                          expires_at=date(2025, 5, 1))
    assert d.apply(ctx) is not None


def test_loyalty_positive():
    ctx = DiscountContext(make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)],
        last_purchase=date(2025, 4, 10), created=date(2025, 5, 1),
    ))
    applied = LoyaltyDiscount(Decimal("5"), 30).apply(ctx)
    assert applied is not None
    assert applied.amount == Decimal("50.00")


def test_loyalty_exactly_30_days():
    ctx = DiscountContext(make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)],
        last_purchase=date(2025, 4, 1), created=date(2025, 5, 1),  # 30 дней
    ))
    assert LoyaltyDiscount(Decimal("5"), 30).apply(ctx) is not None


def test_loyalty_31_days_not_applied():
    ctx = DiscountContext(make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)],
        last_purchase=date(2025, 3, 31), created=date(2025, 5, 1),  # 31 день
    ))
    assert LoyaltyDiscount(Decimal("5"), 30).apply(ctx) is None


def test_loyalty_future_date_invalid():
    ctx = DiscountContext(make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)],
        last_purchase=date(2025, 5, 2), created=date(2025, 5, 1),
    ))
    assert LoyaltyDiscount(Decimal("5"), 30).apply(ctx) is None


def test_free_delivery_strict_greater():
    ctx = DiscountContext(make_order(
        [CartItem(Product("p", "P", Decimal("5000.00"), "X"), 1)],
        delivery=Decimal("300.00"),
    ))
    assert FreeDeliveryDiscount(Decimal("5000")).apply(ctx) is None


def test_free_delivery_applied():
    ctx = DiscountContext(make_order(
        [CartItem(Product("p", "P", Decimal("5000.01"), "X"), 1)],
        delivery=Decimal("300.00"),
    ))
    applied = FreeDeliveryDiscount(Decimal("5000")).apply(ctx)
    assert applied is not None
    assert applied.amount == Decimal("300.00")
    assert ctx.delivery_cost == Decimal("0.00")


def test_first_order_positive():
    ctx = DiscountContext(make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)],
        is_first=True,
    ))
    applied = FirstOrderDiscount(Decimal("10")).apply(ctx)
    assert applied is not None
    assert applied.amount == Decimal("100.00")


def test_first_order_not_applied():
    ctx = DiscountContext(make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)],
        is_first=False,
    ))
    assert FirstOrderDiscount(Decimal("10")).apply(ctx) is None