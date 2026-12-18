from decimal import Decimal
from typing import List

from .context import DiscountContext
from .discounts import Discount
from .models import Order, PricingResult
from .rounding import round_money


class PricingEngine:
    """
    Ядро расчёта. Работает только с абстракцией Discount и DiscountContext.
    Никаких isinstance — только свойства stage / percent_role.
    """

    def __init__(self, strategies: List[Discount]) -> None:
        self._strategies = list(strategies)

    def calculate(self, order: Order) -> PricingResult:
        context = DiscountContext(order)
        base_total = round_money(context.items_total + context.delivery_cost)

        # Стадия 1: «3 по цене 2»
        self._run_stage("quantity", context)

        # Стадия 2: процентные (с конфликтом regular vs promo)
        self._run_percent_stage(context)

        # Стадия 3: фиксированные
        self._run_stage("fixed", context)

        # Стадия 4: бесплатная доставка
        self._run_stage("delivery", context)

        final_total = round_money(context.items_total + context.delivery_cost)
        return PricingResult(
            base_total=base_total,
            applied_discounts=context.applied_discounts,
            final_total=final_total,
        )

    # ---- helpers ----
    def _try_apply(self, discount: Discount, context: DiscountContext) -> None:
        applied = discount.apply(context)
        if applied is not None and applied.amount > 0:
            context.applied_discounts.append(applied)

    def _run_stage(self, stage: str, context: DiscountContext) -> None:
        for s in self._strategies:
            if s.stage == stage:
                self._try_apply(s, context)

    def _run_percent_stage(self, context: DiscountContext) -> None:
        percent_strategies = [s for s in self._strategies if s.stage == "percent"]
        regular = [s for s in percent_strategies if s.percent_role == "regular"]
        promo = [s for s in percent_strategies if s.percent_role == "promo"]
        additive = [s for s in percent_strategies if s.percent_role == "additive"]

        winner_group: List[Discount] = []
        if regular and promo:
            regular_benefit = self._simulate_benefit(regular, context)
            promo_benefit = self._simulate_benefit(promo, context)
            # при равенстве выбираем промокод
            winner_group = promo if promo_benefit >= regular_benefit else regular
        elif regular:
            winner_group = regular
        elif promo:
            winner_group = promo

        for s in winner_group:
            self._try_apply(s, context)

        # Лояльность и первый заказ всегда комбинируются с победителем
        for s in additive:
            self._try_apply(s, context)

    def _simulate_benefit(self, strategies: List[Discount], context: DiscountContext) -> Decimal:
        sim = context.clone_for_simulation()
        total = Decimal("0.00")
        for s in strategies:
            applied = s.apply(sim)
            if applied is not None and applied.amount > 0:
                total += applied.amount
                sim.applied_discounts.append(applied)
        return round_money(total)