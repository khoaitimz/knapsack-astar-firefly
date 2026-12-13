"""Test-only contract-v2 oracle. No production imports or float summation.

Fraction supplies integer rational arithmetic; RN64 uses integer divmod only.
These helpers model the proposed contract, not the current solver API.
"""
from dataclasses import dataclass
from fractions import Fraction
from itertools import product


INFINITY_BITS = 0x7FF0000000000000
MAX_BITS = 0x7FEFFFFFFFFFFFFF


def power2(exponent):
    return Fraction(1 << exponent) if exponent >= 0 else Fraction(1, 1 << -exponent)


def exact64(value):
    if type(value) is not float:
        raise ValueError("oracle requires normalized built-in float")
    numerator, denominator = value.as_integer_ratio()
    return Fraction(numerator, denominator)


def exact_sum(values):
    """Accumulate as integers at a common denominator, without Fraction summation."""
    numerator, denominator = 0, 1
    for value in values:
        n, d = value.as_integer_ratio()
        common = max(denominator, d)  # binary64 denominators are powers of two
        numerator = numerator * (common // denominator) + n * (common // d)
        denominator = common
    return Fraction(numerator, denominator)


@dataclass(frozen=True)
class Rounded:
    bits: int
    classification: str


def rn64(value):
    """Nonnegative rational -> binary64 bits, including overflow and even ties."""
    value = Fraction(value)
    if value < 0:
        raise ValueError("nonnegative oracle only")
    if not value:
        return Rounded(0, "zero")
    p, q = value.numerator, value.denominator
    exponent = p.bit_length() - q.bit_length()
    if (p < q << exponent) if exponent >= 0 else (p << -exponent < q):
        exponent -= 1
    spacing = max(exponent - 52, -1074)
    a, b = (p, q << spacing) if spacing >= 0 else (p << -spacing, q)
    coefficient, remainder = divmod(a, b)
    if 2 * remainder > b or (2 * remainder == b and coefficient & 1):
        coefficient += 1
    if coefficient == 0:
        return Rounded(0, "zero")
    if spacing == -1074 and coefficient < 1 << 52:
        return Rounded(coefficient, "subnormal")
    if coefficient == 1 << 53:
        coefficient >>= 1
        spacing += 1
    exponent = spacing + 52
    if exponent > 1023:
        return Rounded(INFINITY_BITS, "infinity")
    bits = ((exponent + 1023) << 52) | (coefficient - (1 << 52))
    return Rounded(bits, "normal")


@dataclass(frozen=True)
class Problem:
    values: tuple[float, ...]
    weights: tuple[float, ...]
    capacity: float

    def __post_init__(self):
        if not self.values or len(self.values) != len(self.weights):
            raise ValueError("nonempty matching tuples required")
        if any(exact64(v) < 0 for v in self.values):
            raise ValueError("negative value")
        if any(exact64(w) <= 0 for w in self.weights) or exact64(self.capacity) <= 0:
            raise ValueError("positive weights and capacity required")

    @property
    def envelope(self):
        bits = rn64(exact64(self.capacity)).bits
        field = (bits >> 52) & 0x7FF
        spacing = -1074 if field == 0 else field - 1023 - 52
        return exact64(self.capacity) + power2(spacing - 1)


def evaluate(problem, bits):
    if len(bits) != len(problem.values) or any(type(b) is not int or b not in (0, 1) for b in bits):
        raise ValueError("invalid vector")
    value = exact_sum(v for v, b in zip(problem.values, bits) if b)
    weight = exact_sum(w for w, b in zip(problem.weights, bits) if b)
    feasible = rn64(weight).bits <= rn64(exact64(problem.capacity)).bits
    return value, weight, feasible


@dataclass(frozen=True)
class Exhaustive:
    optimum: Fraction
    optimal_vectors: tuple
    feasible_count: int


def completions(problem, prefix=()):
    if len(prefix) > len(problem.values):
        raise ValueError("prefix too long")
    for tail in product((0, 1), repeat=len(problem.values) - len(prefix)):
        bits = tuple(prefix) + tail
        value, weight, feasible = evaluate(problem, bits)
        if feasible:
            yield bits, value, weight


def exhaustive(problem):
    feasible = list(completions(problem))
    best = max(value for _, value, _ in feasible)
    return Exhaustive(best, tuple(bits for bits, value, _ in feasible if value == best), len(feasible))


@dataclass(frozen=True)
class Bound:
    upper: Fraction
    g: Fraction
    h: Fraction
    f: Fraction


def fractional_bound(problem, prefix=()):
    """Model bound in original-index decision order; None means Wp > envelope.

    Tests validate it against enumerated completions, not against itself.
    """
    selected = tuple(prefix) + (0,) * (len(problem.values) - len(prefix))
    value, weight, _ = evaluate(problem, selected)
    residual = problem.envelope - weight
    if residual < 0:
        return None
    remaining = range(len(prefix), len(problem.values))
    order = sorted(remaining, key=lambda i: (-exact64(problem.values[i]) / exact64(problem.weights[i]), i))
    gain = Fraction(0)
    for i in order:
        w, v = exact64(problem.weights[i]), exact64(problem.values[i])
        taken = min(w, residual)
        gain += v * taken / w
        residual -= taken
        if not residual:
            break
    all_value = exact_sum(problem.values)
    suffix = exact_sum(problem.values[len(prefix):])
    g = all_value - value - suffix
    h = suffix - gain
    return Bound(value + gain, g, h, g + h)


def proof_condition(bounds, incumbent):
    """Proof condition only; no inference from a producer's status string."""
    bounds = tuple(bounds)
    if not bounds:
        return "frontier_exhausted"
    if max(bounds) <= incumbent:
        return "bound_closed"
    return None


def termination_reason(bounds, incumbent, resource_limit=False):
    proven = proof_condition(bounds, incumbent)
    if proven:
        return proven  # explicit proof takes precedence over a coincident limit
    return "resource_limit" if resource_limit else "continue"


# Intentionally not an executable expected policy for Firefly movement.
OPEN_DECISIONS = ("Firefly nonfinite movement policy",)
