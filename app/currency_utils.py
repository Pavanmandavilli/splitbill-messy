import re


def parse_amount(value):
    """Convert a two-decimal rupee string to paise."""
    if not isinstance(value, str) or re.fullmatch(r"[0-9]+\.[0-9]{2}", value) is None:
        raise ValueError("Use a rupee string with two decimal places")
    return int(value.replace(".", ""))


def format_paise(value):
    sign = "-" if value < 0 else ""
    rupees, paise = divmod(abs(value), 100)
    return f"{sign}{rupees}.{paise:02d}"


def to_float(value):
    if isinstance(value, str):
        value = value.strip().replace("Rs", "").replace("₹", "")
    return float(value)


def round_rupees(value):
    return round(to_float(value), 2)


def as_money(value):
    # Sometimes a string, sometimes a float. Callers guess.
    if isinstance(value, str):
        return f"{round_rupees(value):.2f}"
    return round(value, 2)
