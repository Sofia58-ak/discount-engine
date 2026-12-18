from datetime import date
from decimal import Decimal
from typing import Any, Callable, Dict, List

from .discounts import (
    Discount,
    PercentDiscount,
    FixedDiscount,
    ThreeForTwoDiscount,
    PromoCodeDiscount,
    LoyaltyDiscount,
    FreeDeliveryDiscount,
    FirstOrderDiscount,
)


def _to_decimal(value: Any) -> Decimal:
    return Decimal(str(value))


class DiscountFactory:
    """Синглтон-фабрика с реестром создателей стратегий."""

    _instance: "DiscountFactory | None" = None

    def __new__(cls) -> "DiscountFactory":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._creators = {}
            cls._instance._register_defaults()
        return cls._instance

    def _register_defaults(self) -> None:
        self._creators: Dict[str, Callable[[Dict[str, Any]], Discount]] = {
            "percent": lambda c: PercentDiscount(
                percent=_to_decimal(c["value"]),
                name=c.get("name", "Процентная скидка"),
            ),
            "fixed": lambda c: FixedDiscount(
                value=_to_decimal(c["value"]),
                threshold=_to_decimal(c["threshold"]),
                name=c.get("name", "Фиксированная скидка"),
            ),
            "threeForTwo": lambda c: ThreeForTwoDiscount(
                category=c["category"],
                name=c.get("name", "3 по цене 2"),
            ),
            "loyalty": lambda c: LoyaltyDiscount(
                percent=_to_decimal(c.get("percent", 5)),
                days=int(c.get("days", 30)),
                name=c.get("name", "Лояльность"),
            ),
            "freeDelivery": lambda c: FreeDeliveryDiscount(
                threshold=_to_decimal(c["threshold"]),
                name=c.get("name", "Бесплатная доставка"),
            ),
            "firstOrder": lambda c: FirstOrderDiscount(
                percent=_to_decimal(c.get("percent", 10)),
                name=c.get("name", "Первый заказ"),
            ),
            "promo": lambda c: PromoCodeDiscount(
                code=c["code"],
                kind=c["kind"],
                value=_to_decimal(c["value"]),
                expires_at=c.get("expires_at"),
                active=bool(c.get("active", True)),
                name=c.get("name", f"Промокод {c['code']}"),
            ),
        }

    # --- расширение для новых типов ---
    def register(self, type_name: str, creator: Callable[[Dict[str, Any]], Discount]) -> None:
        self._creators[type_name] = creator

    def create(self, type_name: str, config: Dict[str, Any]) -> Discount:
        if type_name not in self._creators:
            raise ValueError(f"Unknown discount type: {type_name!r}")
        return self._creators[type_name](config)


def build_strategies_from_config(config_list: List[Dict[str, Any]]) -> List[Discount]:
    factory = DiscountFactory()
    return [factory.create(item["type"], item) for item in config_list]