from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal
from typing import Optional

from .context import DiscountContext
from .models import AppliedDiscount
from .rounding import round_money

# Стадии применения (порядок):
# 1) quantity  — «3 по цене 2»
# 2) percent   — все процентные (обычная, промо-процент, лояльность, первый заказ)
# 3) fixed     — фиксированные (обычная фикс., фикс. промокод)
# 4) delivery  — бесплатная доставка


class Discount(ABC):
    """Единый контракт стратегии скидки."""

    @property
    @abstractmethod
    def name(self) -> str:
        ...

    @property
    @abstractmethod
    def stage(self) -> str:
        """'quantity' | 'percent' | 'fixed' | 'delivery'."""

    @property
    def percent_role(self) -> Optional[str]:
        """Для stage=='percent': 'regular' | 'promo' | 'additive' | None."""
        return None

    @abstractmethod
    def apply(self, context: DiscountContext) -> Optional[AppliedDiscount]:
        """Вернуть AppliedDiscount, если скидка применилась; иначе None."""


# ---------- 1. Процентная ----------
class PercentDiscount(Discount):
    def __init__(self, percent: Decimal, name: str = "Процентная скидка") -> None:
        if percent < 0:
            raise ValueError("percent must be >= 0")
        self._percent = Decimal(percent)
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    @property
    def stage(self) -> str:
        return "percent"

    @property
    def percent_role(self) -> Optional[str]:
        return "regular"

    def apply(self, context: DiscountContext) -> Optional[AppliedDiscount]:
        raw = context.items_total * self._percent / Decimal("100")
        amount = round_money(raw)
        if amount <= 0:
            return None
        actual = context.apply_items_discount(amount)
        if actual <= 0:
            return None
        return AppliedDiscount(
            name=self._name,
            amount=round_money(actual),
            reason=f"{self._percent}% от суммы товаров",
        )


# ---------- 2. Фиксированная ----------
class FixedDiscount(Discount):
    def __init__(self, value: Decimal, threshold: Decimal, name: str = "Фиксированная скидка") -> None:
        if value < 0 or threshold < 0:
            raise ValueError("value and threshold must be >= 0")
        self._value = Decimal(value)
        self._threshold = Decimal(threshold)
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    @property
    def stage(self) -> str:
        return "fixed"

    def apply(self, context: DiscountContext) -> Optional[AppliedDiscount]:
        if context.items_total < self._threshold:
            return None
        actual = context.apply_items_discount(self._value)
        if actual <= 0:
            return None
        return AppliedDiscount(
            name=self._name,
            amount=round_money(actual),
            reason=f"Фиксированная скидка {self._value} при сумме от {self._threshold}",
        )


# ---------- 3. 3 по цене 2 ----------
class ThreeForTwoDiscount(Discount):
    def __init__(self, category: str, name: str = "3 по цене 2") -> None:
        self._category = category
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    @property
    def stage(self) -> str:
        return "quantity"

    def apply(self, context: DiscountContext) -> Optional[AppliedDiscount]:
        units = []
        for item in context.order.items:
            if item.product.category == self._category:
                units.extend([item.product.base_price] * item.quantity)

        if not units:
            return None
        total_units = len(units)
        free_count = total_units // 3
        if free_count == 0:
            return None

        units.sort()
        free_units = units[:free_count]
        amount = round_money(sum(free_units, Decimal("0.00")))
        if amount <= 0:
            return None

        actual = context.apply_items_discount(amount)
        if actual <= 0:
            return None

        return AppliedDiscount(
            name=self._name,
            amount=round_money(actual),
            reason=f"Категория {self._category}: {total_units} единиц, {free_count} бесплатно",
        )


# ---------- 4. Промокод ----------
class PromoCodeDiscount(Discount):
    """
    Универсальная стратегия промокода.
    kind: 'percent' | 'fixed'.
    """

    def __init__(
        self,
        code: str,
        kind: str,
        value: Decimal,
        expires_at: Optional[date] = None,
        active: bool = True,
        name: Optional[str] = None,
    ) -> None:
        if kind not in ("percent", "fixed"):
            raise ValueError("kind must be 'percent' or 'fixed'")
        self._code = code
        self._kind = kind
        self._value = Decimal(value)
        self._expires_at = expires_at
        self._active = active
        self._name = name or f"Промокод {code}"

    @property
    def name(self) -> str:
        return self._name

    @property
    def stage(self) -> str:
        return "percent" if self._kind == "percent" else "fixed"

    @property
    def percent_role(self) -> Optional[str]:
        return "promo" if self._kind == "percent" else None

    def _is_valid(self, context: DiscountContext) -> bool:
        if not self._active:
            return False
        if context.promo_code != self._code:
            return False
        if context.promo_applied:
            return False
        if self._expires_at is not None and context.order.created_at > self._expires_at:
            return False
        return True

    def apply(self, context: DiscountContext) -> Optional[AppliedDiscount]:
        if not self._is_valid(context):
            return None

        if self._kind == "percent":
            raw = context.items_total * self._value / Decimal("100")
            amount = round_money(raw)
        else:
            amount = round_money(self._value)

        if amount <= 0:
            return None

        actual = context.apply_items_discount(amount)
        if actual <= 0:
            return None

        context.promo_applied = True
        reason = (
            f"Промокод {self._code}: {self._value}%"
            if self._kind == "percent"
            else f"Промокод {self._code}: {self._value} руб."
        )
        return AppliedDiscount(name=self._name, amount=round_money(actual), reason=reason)


# ---------- 5. Лояльность ----------
class LoyaltyDiscount(Discount):
    def __init__(self, percent: Decimal, days: int, name: str = "Лояльность") -> None:
        if percent < 0 or days < 0:
            raise ValueError("percent and days must be >= 0")
        self._percent = Decimal(percent)
        self._days = days
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    @property
    def stage(self) -> str:
        return "percent"

    @property
    def percent_role(self) -> Optional[str]:
        return "additive"

    def apply(self, context: DiscountContext) -> Optional[AppliedDiscount]:
        last = context.order.customer.last_purchase_date
        if last is None:
            return None
        delta = (context.order.created_at - last).days
        if delta < 0 or delta > self._days:
            return None

        raw = context.items_total * self._percent / Decimal("100")
        amount = round_money(raw)
        if amount <= 0:
            return None
        actual = context.apply_items_discount(amount)
        if actual <= 0:
            return None
        return AppliedDiscount(
            name=self._name,
            amount=round_money(actual),
            reason=f"Последняя покупка была {delta} дней назад",
        )


# ---------- 6. Бесплатная доставка ----------
class FreeDeliveryDiscount(Discount):
    def __init__(self, threshold: Decimal, name: str = "Бесплатная доставка") -> None:
        if threshold < 0:
            raise ValueError("threshold must be >= 0")
        self._threshold = Decimal(threshold)
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    @property
    def stage(self) -> str:
        return "delivery"

    def apply(self, context: DiscountContext) -> Optional[AppliedDiscount]:
        if context.items_total <= self._threshold:
            return None
        if context.delivery_cost <= 0:
            return None
        amount = context.delivery_cost
        context.delivery_cost = Decimal("0.00")
        return AppliedDiscount(
            name=self._name,
            amount=round_money(amount),
            reason=f"Бесплатная доставка при сумме строго больше {self._threshold}",
        )


# ---------- 7. Первый заказ ----------
class FirstOrderDiscount(Discount):
    def __init__(self, percent: Decimal, name: str = "Первый заказ") -> None:
        if percent < 0:
            raise ValueError("percent must be >= 0")
        self._percent = Decimal(percent)
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    @property
    def stage(self) -> str:
        return "percent"

    @property
    def percent_role(self) -> Optional[str]:
        return "additive"

    def apply(self, context: DiscountContext) -> Optional[AppliedDiscount]:
        if not context.order.customer.is_first_order:
            return None
        raw = context.items_total * self._percent / Decimal("100")
        amount = round_money(raw)
        if amount <= 0:
            return None
        actual = context.apply_items_discount(amount)
        if actual <= 0:
            return None
        return AppliedDiscount(
            name=self._name,
            amount=round_money(actual),
            reason="Первый заказ клиента",
        )