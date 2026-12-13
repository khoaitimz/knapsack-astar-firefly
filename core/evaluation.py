"""Evaluation, repair, and bounding functions for 0/1 Knapsack solutions.

Responsible member: TV1
This module provides:
- evaluate_binary_solution: calculates total value, weight, and feasibility.
- repair_solution: repairs infeasible binary solutions (used by Firefly Algorithm).
- compute_upper_bound: calculates fractional relaxation upper bound gain (used by A*).
"""

from __future__ import annotations

from collections.abc import Iterable
from fractions import Fraction
import math
import sys

from dataclasses import dataclass
from core.numerical import CONTRACT_VERSION, MAX_FINITE_EXACT, round_binary64
from core.knapsack import Item, KnapsackProblem, require_problem


@dataclass(frozen=True)
class ExactEvaluation:
    """Authoritative v2 evaluation; projections never determine objective order.

    A weight projection may be infinity for an infeasible vector. Unlike a
    solver result, this object must also describe arbitrary infeasible vectors.
    """

    objective_exact: Fraction
    weight_exact: Fraction
    is_feasible: bool
    contract_version: str = CONTRACT_VERSION

    @property
    def objective_range(self) -> str:
        return "finite" if self.objective_exact <= MAX_FINITE_EXACT else "out_of_range"

    @property
    def total_value(self) -> float | None:
        return round_binary64(self.objective_exact) if self.objective_range == "finite" else None

    @property
    def total_weight(self) -> float | None:
        rounded = round_binary64(self.weight_exact)
        return rounded if math.isfinite(rounded) else None


def evaluate_binary_solution_exact(
    problem: KnapsackProblem,
    binary_vector: list[int] | tuple[int, ...],
) -> ExactEvaluation:
    """Exact sums of normalized binary64; feasibility is RN64(weight) <= C."""
    _validate_binary_vector(problem, binary_vector)
    selected = [item for bit, item in zip(binary_vector, problem.items) if bit]
    value = sum((Fraction(item.value) for item in selected), Fraction(0))
    weight = sum((Fraction(item.weight) for item in selected), Fraction(0))
    return ExactEvaluation(value, weight, round_binary64(weight) <= problem.capacity)


def _sum_nonnegative(values: Iterable[float]) -> float:
    """Sum without losing small terms; overflow of non-negative terms is infinity."""
    try:
        return math.fsum(values)
    except OverflowError:
        return math.inf


def density_sort_key(item: Item) -> Fraction:
    """Exact density for ordering; never collapses distinct ratios to inf or 0."""
    return item.density_ratio


def finite_search_capacity(capacity: float, n_items: int) -> float:
    """Finite capacity used internally by A* so sequential weight adds cannot
    discard a selection that core would accept via ``math.fsum``.

    Adds at most ``n_items * ulp(capacity)`` without leaving the finite range.
    Does not change the published feasibility rule (original capacity, fsum).
    """
    if type(n_items) is not int or n_items < 0:
        raise ValueError(f"n_items must be a non-negative int, got {n_items!r}")
    try:
        valid = not isinstance(capacity, bool) and math.isfinite(capacity) and capacity > 0.0
    except (TypeError, ValueError, OverflowError):
        valid = False
    if not valid:
        raise ValueError(f"capacity must be a positive finite number, got {capacity!r}")
    if n_items == 0:
        return capacity
    margin = n_items * math.ulp(capacity)
    if not math.isfinite(margin):
        return sys.float_info.max
    room = sys.float_info.max - capacity
    if margin > room:
        return sys.float_info.max
    return capacity + margin


def _fraction_to_float_up(quantity: Fraction) -> float:
    """Smallest finite float >= quantity, or +inf if that exceeds the float range."""
    if quantity <= 0:
        return 0.0
    try:
        nearest = float(quantity)
    except OverflowError:
        return math.inf
    if not math.isfinite(nearest):
        return math.inf
    if Fraction(nearest) < quantity:
        return math.nextafter(nearest, math.inf)
    return nearest


def evaluate_binary_solution(
    problem: KnapsackProblem,
    binary_vector: list[int] | tuple[int, ...],
) -> tuple[float, float, bool]:
    """Evaluates a binary selection vector against a knapsack instance.

    Args:
        problem: KnapsackProblem instance.
        binary_vector: List or tuple of integer 0s and 1s; bools are not bits.

    Returns:
        A tuple of (total_value, total_weight, is_feasible). Totals use accurate
        summation; a total exceeding the float range is positive infinity.

    Raises:
        ValueError: If problem is not a KnapsackProblem, or vector type, length,
            or integer bits are invalid.
    """
    _validate_binary_vector(problem, binary_vector)
    selected = [item for bit, item in zip(binary_vector, problem.items) if bit == 1]
    total_value = _sum_nonnegative(item.value for item in selected)
    total_weight = _sum_nonnegative(item.weight for item in selected)
    is_feasible = total_weight <= problem.capacity
    return total_value, total_weight, is_feasible


def _validate_binary_vector(problem, binary_vector) -> None:
    require_problem(problem)
    if not isinstance(binary_vector, (list, tuple)):
        raise ValueError("binary_vector must be a list or tuple of integer bits.")
    if len(binary_vector) != problem.num_items:
        raise ValueError(
            f"Binary vector length ({len(binary_vector)}) must match problem items ({problem.num_items})"
        )
    for bit in binary_vector:
        if type(bit) is not int or bit not in (0, 1):
            raise ValueError(f"Binary vector elements must be 0 or 1, encountered {bit!r}")


def repair_solution(
    problem: KnapsackProblem,
    binary_vector: list[int] | tuple[int, ...],
    strategy: str = "density_asc",
) -> list[int]:
    """Repairs an infeasible binary knapsack vector by dropping items until feasible.

    Args:
        problem: KnapsackProblem instance.
        binary_vector: Binary vector that may exceed knapsack capacity.
        strategy: Repair heuristic order. Currently supports 'density_asc'
            (drops items with the lowest value/weight ratio first). Ties drop
            heavier items first, then the lower original index.

    Returns:
        A new feasible binary vector (list[int]), leaving the input unchanged.
        This heuristic only removes items and does not guarantee optimality.

    Raises:
        ValueError: If vector length is invalid or an unsupported strategy is passed.
    """
    if strategy != "density_asc":
        raise ValueError(
            f"Unsupported repair strategy: {strategy!r}. Supported: ['density_asc']"
        )

    _, _, is_feasible = evaluate_binary_solution(problem, binary_vector)
    if is_feasible:
        return list(binary_vector)

    repaired = list(binary_vector)
    # Find active indices and sort by density ascending (lowest value/weight first)
    # Tie-break with higher weight first to shed capacity rapidly
    active_indices = [idx for idx, bit in enumerate(repaired) if bit == 1]
    active_indices.sort(
        key=lambda idx: (density_sort_key(problem[idx]), -problem[idx].weight)
    )

    # Find the shortest removal prefix whose remaining weight fits. Re-summing
    # suffixes avoids cancellation from subtracting a huge dropped weight, and
    # binary search keeps the overall cost O(n log n), including sorting.
    low, high = 0, len(active_indices)
    while low < high:
        middle = (low + high) // 2
        remaining_weight = _sum_nonnegative(
            problem[idx].weight for idx in active_indices[middle:]
        )
        if remaining_weight <= problem.capacity:
            high = middle
        else:
            low = middle + 1
    for idx in active_indices[:low]:
        repaired[idx] = 0

    return repaired


def compute_upper_bound(
    problem: KnapsackProblem,
    start_index: int,
    remaining_capacity: float,
    sorted_indices: tuple[int, ...] | None = None,
) -> float:
    """Computes the continuous fractional knapsack upper bound gain for remaining items.

    This function strictly computes the remaining fractional gain from `start_index`
    onward. It does NOT include current_value of previously selected items.

    Args:
        problem: KnapsackProblem instance.
        start_index: Position in sorted_indices from which to consider remaining items.
        remaining_capacity: Finite remaining capacity. Non-positive values give 0.
        sorted_indices: Tuple of item indices sorted in descending order of density.
            Must be a permutation of all indices; ties may use either order.
            If None, will be computed automatically, preserving index order for ties.

    Returns:
        remaining_fractional_gain: Maximum potential additional value obtainable
            from remaining items.

    Raises:
        ValueError: If problem, integer start_index, finite remaining_capacity,
            or the supplied permutation/order is invalid.
    """
    require_problem(problem)
    if type(start_index) is not int or not 0 <= start_index <= problem.num_items:
        raise ValueError(
            f"start_index must be between 0 and {problem.num_items}, got {start_index}"
        )

    try:
        valid_capacity = not isinstance(remaining_capacity, bool) and math.isfinite(remaining_capacity)
    except (TypeError, ValueError, OverflowError):
        valid_capacity = False
    if not valid_capacity:
        raise ValueError("remaining_capacity must be a finite number.")

    if sorted_indices is None:
        sorted_indices = tuple(
            sorted(
                range(problem.num_items),
                key=lambda idx: density_sort_key(problem[idx]),
                reverse=True,
            )
        )
    else:
        if (
            not isinstance(sorted_indices, tuple)
            or len(sorted_indices) != problem.num_items
            or any(type(idx) is not int for idx in sorted_indices)
            or set(sorted_indices) != set(range(problem.num_items))
        ):
            raise ValueError("sorted_indices must be a tuple containing each item index exactly once.")
        if any(
            density_sort_key(problem[left]) < density_sort_key(problem[right])
            for left, right in zip(sorted_indices, sorted_indices[1:])
        ):
            raise ValueError("sorted_indices must be sorted by descending density.")

    if remaining_capacity <= 0.0 or start_index == problem.num_items:
        return 0.0

    rem_cap = Fraction(remaining_capacity)
    gain = Fraction(0)

    for k in range(start_index, len(sorted_indices)):
        item = problem[sorted_indices[k]]
        weight = Fraction(item.weight)
        value = Fraction(item.value)
        if weight <= rem_cap:
            rem_cap -= weight
            gain += value
            if rem_cap <= 0:
                break
        else:
            gain += (rem_cap / weight) * value
            break

    return _fraction_to_float_up(gain)
