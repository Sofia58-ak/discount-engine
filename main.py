from datetime import date
from decimal import Decimal

from discount_engine import (
    Product, CartItem, Customer, Order,
    PricingEngine, build_strategies_from_config,
)


def main() -> None:
    book1 = Product(id="1", name="Книга A", base_price=Decimal("400.00"), category="Книги")
    book2 = Product(id="2", name="Книга B", base_price=Decimal("600.00"), category="Книги")
    mug = Product(id="3", name="Кружка", base_price=Decimal("250.00"), category="Посуда")

    order = Order(
        id="ORD-1",
        customer=Customer(
            id="C-1",
            last_purchase_date=date(2025, 4, 10),
            is_first_order=False,
        ),
        items=[
            CartItem(book1, 2),
            CartItem(book2, 1),
            CartItem(mug, 4),
        ],
        promo_code="SALE10",
        created_at=date(2025, 5, 1),
        delivery_cost=Decimal("350.00"),
    )

    config = [
        {"type": "threeForTwo", "category": "Книги", "name": "3 по цене 2 (Книги)"},
        {"type": "percent", "value": 10, "name": "Осенняя распродажа"},
        {"type": "fixed", "value": 500, "threshold": 3000, "name": "500 руб. от 3000"},
        {"type": "loyalty", "percent": 5, "days": 30, "name": "Лояльность"},
        {"type": "freeDelivery", "threshold": 2000, "name": "Бесплатная доставка"},
        {"type": "firstOrder", "percent": 10, "name": "Первый заказ"},
        {
            "type": "promo", "code": "SALE10", "kind": "percent",
            "value": 15, "expires_at": date(2025, 12, 31), "active": True,
            "name": "Промокод SALE10 (15%)",
        },
    ]

    strategies = build_strategies_from_config(config)
    engine = PricingEngine(strategies)
    result = engine.calculate(order)

    print(f"Base total:    {result.base_total}")
    print(f"Final total:   {result.final_total}")
    print("Applied discounts:")
    for d in result.applied_discounts:
        print(f"  - {d.name}: -{d.amount} ({d.reason})")


if __name__ == "__main__":
    main()