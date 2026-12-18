from datetime import date
from decimal import Decimal

from discount_engine import (
    Product, CartItem, Customer, Order,
    PricingEngine, build_strategies_from_config,
)


def make_order(items, promo=None, delivery=Decimal("100.00"),
               is_first=False, last_purchase=None, created=date(2025, 5, 1)):
    return Order(
        id="o",
        customer=Customer("c", last_purchase, is_first),
        items=items,
        promo_code=promo,
        created_at=created,
        delivery_cost=delivery,
    )


def test_three_for_two_then_percent():
    book = Product("b", "Book", Decimal("100.00"), "Книги")
    order = make_order([CartItem(book, 3)], delivery=Decimal("0.00"))
    config = [
        {"type": "threeForTwo", "category": "Книги"},
        {"type": "percent", "value": 10, "name": "10%"},
    ]
    result = PricingEngine(build_strategies_from_config(config)).calculate(order)
    # 3*100=300 → tft -100 → 200 → 10% -20 → 180
    assert result.base_total == Decimal("300.00")
    assert result.final_total == Decimal("180.00")
    names = [d.name for d in result.applied_discounts]
    assert names == ["3 по цене 2", "10%"]


def test_promo_percent_beats_regular_percent():
    order = make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)],
        promo="BIG", delivery=Decimal("0.00"),
    )
    config = [
        {"type": "percent", "value": 10, "name": "Regular 10%"},
        {"type": "promo", "code": "BIG", "kind": "percent", "value": 15,
         "active": True, "name": "Promo 15%"},
    ]
    result = PricingEngine(build_strategies_from_config(config)).calculate(order)
    assert result.final_total == Decimal("850.00")
    assert [d.name for d in result.applied_discounts] == ["Promo 15%"]


def test_regular_percent_beats_promo():
    order = make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)],
        promo="SMALL", delivery=Decimal("0.00"),
    )
    config = [
        {"type": "percent", "value": 20, "name": "Regular 20%"},
        {"type": "promo", "code": "SMALL", "kind": "percent", "value": 10,
         "active": True, "name": "Promo 10%"},
    ]
    result = PricingEngine(build_strategies_from_config(config)).calculate(order)
    assert result.final_total == Decimal("800.00")
    assert [d.name for d in result.applied_discounts] == ["Regular 20%"]


def test_promo_wins_on_tie():
    order = make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)],
        promo="EQ", delivery=Decimal("0.00"),
    )
    config = [
        {"type": "percent", "value": 10, "name": "Regular 10%"},
        {"type": "promo", "code": "EQ", "kind": "percent", "value": 10,
         "active": True, "name": "Promo 10%"},
    ]
    result = PricingEngine(build_strategies_from_config(config)).calculate(order)
    assert [d.name for d in result.applied_discounts] == ["Promo 10%"]


def test_loyalty_and_first_order_combine_with_promo_winner():
    order = make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)],
        promo="PROMO", delivery=Decimal("0.00"),
        is_first=True, last_purchase=date(2025, 4, 20),
    )
    config = [
        {"type": "percent", "value": 10, "name": "Regular 10%"},
        {"type": "promo", "code": "PROMO", "kind": "percent", "value": 15,
         "active": True, "name": "Promo 15%"},
        {"type": "loyalty", "percent": 5, "days": 30, "name": "Лояльность"},
        {"type": "firstOrder", "percent": 10, "name": "Первый заказ"},
    ]
    result = PricingEngine(build_strategies_from_config(config)).calculate(order)
    # 1000 → promo -150 → 850 → loyalty -42.50 → 807.50 → first -80.75 → 726.75
    assert result.final_total == Decimal("726.75")


def test_fixed_promo_does_not_conflict():
    order = make_order(
        [CartItem(Product("p", "P", Decimal("1000.00"), "X"), 1)],
        promo="FIX", delivery=Decimal("0.00"),
    )
    config = [
        {"type": "percent", "value": 10, "name": "Regular 10%"},
        {"type": "promo", "code": "FIX", "kind": "fixed", "value": 200,
         "active": True, "name": "Promo fixed 200"},
    ]
    result = PricingEngine(build_strategies_from_config(config)).calculate(order)
    # 1000 → 10% -100 → 900 → fixed promo -200 → 700
    assert result.final_total == Decimal("700.00")
    assert [d.name for d in result.applied_discounts] == ["Regular 10%", "Promo fixed 200"]


def test_big_fixed_does_not_go_negative():
    order = make_order(
        [CartItem(Product("p", "P", Decimal("100.00"), "X"), 1)],
        delivery=Decimal("50.00"),
    )
    config = [
        {"type": "fixed", "value": 100000, "threshold": 0, "name": "Huge"},
    ]
    result = PricingEngine(build_strategies_from_config(config)).calculate(order)
    assert result.final_total == Decimal("50.00")  # товары обнулились, доставка осталась


def test_all_compatible_discounts():
    book = Product("b", "Book", Decimal("400.00"), "Книги")
    order = make_order(
        [CartItem(book, 3)],
        promo="SALE10", delivery=Decimal("200.00"),
        is_first=True, last_purchase=date(2025, 4, 20),
    )
    config = [
        {"type": "threeForTwo", "category": "Книги", "name": "3 по 2"},
        {"type": "percent", "value": 5, "name": "5%"},
        {"type": "fixed", "value": 50, "threshold": 100, "name": "50 руб."},
        {"type": "loyalty", "percent": 5, "days": 30, "name": "Лояльность"},
        {"type": "freeDelivery", "threshold": 100, "name": "Free delivery"},
        {"type": "firstOrder", "percent": 10, "name": "Первый заказ"},
        {"type": "promo", "code": "SALE10", "kind": "percent", "value": 10,
         "active": True, "name": "Промо 10%"},
    ]
    result = PricingEngine(build_strategies_from_config(config)).calculate(order)
    # items 1200 → tft -400 → 800 → promo 10% vs regular 5% → promo -80 → 720
    # → loyalty -36 → 684 → first -68.40 → 615.60 → fixed -50 → 565.60
    # delivery 200 → items 565.60 > 100 → free → 0
    assert result.final_total == Decimal("565.60")
    names = [d.name for d in result.applied_discounts]
    assert names == ["3 по 2", "Промо 10%", "Лояльность", "Первый заказ", "50 руб.", "Free delivery"]


def test_empty_cart():
    order = make_order([], delivery=Decimal("100.00"))
    result = PricingEngine(build_strategies_from_config([
        {"type": "percent", "value": 10, "name": "10%"},
        {"type": "freeDelivery", "threshold": 0, "name": "Free"},
    ])).calculate(order)
    assert result.base_total == Decimal("100.00")
    # доставка: items=0 не строго > 0 → не применяется
    assert result.final_total == Decimal("100.00")
    assert result.applied_discounts == []