from decimal import Decimal, ROUND_HALF_EVEN

_TWO_PLACES = Decimal("0.01")


def round_money(value: Decimal) -> Decimal:
    """Банковское округление (round half to even) до копеек."""
    return Decimal(value).quantize(_TWO_PLACES, rounding=ROUND_HALF_EVEN)