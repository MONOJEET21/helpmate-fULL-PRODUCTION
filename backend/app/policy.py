from datetime import date
from decimal import Decimal


def eligible(born: date, today: date | None = None) -> bool:
    today = today or date.today()
    age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    return age >= 15


def total_paise(price, quantity: int) -> int:
    if type(quantity) is not int or not 1 <= quantity <= 1000:
        raise ValueError("Choose a quantity between 1 and 1000")
    unit = Decimal(str(price)) * 100
    if not unit.is_finite() or unit <= 0 or unit != unit.to_integral_value():
        raise ValueError("Listing needs a positive price in whole paise")
    total = unit * quantity
    if total > 99_999_999:
        raise ValueError("Order total exceeds the checkout limit")
    return int(total)


def driving_role(*values: str) -> bool:
    import re
    return any(re.search(r"\b(driver|drivers|driving|chauffeur|chauffeurs)\b", v or "", re.I) for v in values)
