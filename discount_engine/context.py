from decimal import Decimal
from typing import List, Optional

from .models import Order, AppliedDiscount
from .rounding import round_money


class DiscountContext:
    """Единственный изменяемый объект одного расчёта."""

    def __init__(self, order: Order) -> None:
        self.order: Order = order
        self.items_total: Decimal = sum(
            (round_money(item.total) for item in order.items), Decimal("0.00")
        )
        self.delivery_cost: Decimal = round_money(order.delivery_cost)
        self.applied_discounts: List[AppliedDiscount] = []
        self.promo_code: Optional[str] = order.promo_code
        self.promo_applied: bool = False

    # ---- мутаторы ----
    def apply_items_discount(self, amount: Decimal) -> Decimal:
        """Уменьшает сумму товаров, не опуская её ниже нуля. Возвращает фактическую сумму скидки."""
        if amount <= 0:
            return Decimal("0.00")
        actual = min(amount, self.items_total)
        self.items_total -= actual
        return actual

    def apply_delivery_discount(self, amount: Decimal) -> Decimal:
        if amount <= 0:
            return Decimal("0.00")
        actual = min(amount, self.delivery_cost)
        self.delivery_cost -= actual
        return actual

    # ---- копия для симуляции ----
    def clone_for_simulation(self) -> "DiscountContext":
        clone = DiscountContext.__new__(DiscountContext)
        clone.order = self.order
        clone.items_total = self.items_total
        clone.delivery_cost = self.delivery_cost
        clone.applied_discounts = list(self.applied_discounts)
        clone.promo_code = self.promo_code
        clone.promo_applied = self.promo_applied
        return clone