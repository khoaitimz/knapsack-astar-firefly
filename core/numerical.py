"""Numerical contract v2 primitives; no solver or reporting policy dependencies."""
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import math
import re

CONTRACT_VERSION = "knapsack-binary64-exact-v2"
MAX_FINITE_EXACT = Fraction((2**53 - 1) * 2**971)
_DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z")


def round_binary64(value: Fraction) -> float:
    """RN64 of a nonnegative rational, including ties and overflow.

    Fraction.__float__ performs correctly rounded integer-ratio conversion.
    It raises OverflowError where binary64 RN requires positive infinity.
    """
    if type(value) is not Fraction or value < 0:
        raise ValueError("round_binary64 requires a nonnegative Fraction")
    try:
        return float(value)
    except OverflowError:
        return math.inf


def normalize_number(value: object, name: str, *, positive: bool = False) -> float:
    """Normalize supported exact inputs once to finite built-in binary64."""
    if type(value) not in (float, int, Decimal, Fraction, str):
        raise ValueError(f"{name}: unsupported numeric type")
    if type(value) is str:
        text = value.strip(" \t\n\r\v\f")
        if not _DECIMAL.fullmatch(text):
            raise ValueError(f"{name}: invalid decimal syntax")
        try:
            value = Decimal(text)
        except InvalidOperation as exc:
            raise ValueError(f"{name}: invalid decimal input") from exc
    if type(value) is Decimal and not value.is_finite():
        raise ValueError(f"{name}: nonfinite input")
    if type(value) is float and not math.isfinite(value):
        raise ValueError(f"{name}: nonfinite input")
    rational = Fraction(value)
    if rational < 0 or (positive and rational == 0):
        raise ValueError(f"{name}: invalid sign")
    result = round_binary64(rational)
    if not math.isfinite(result) or (positive and result == 0):
        raise ValueError(f"{name}: outside finite positive range" if positive else f"{name}: overflow")
    return 0.0 if result == 0 else result
