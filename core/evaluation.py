"""Evaluation, repair, and bounding functions for 0/1 Knapsack solutions.

Responsible member: TV1
This module provides:
- evaluate_binary_solution: calculates total value, weight, and feasibility.
- repair_solution: repairs infeasible binary solutions (used by Firefly Algorithm).
- compute_upper_bound: calculates fractional relaxation upper bound gain (used by A*).
"""

from __future__ import annotations

from collections.abc import Iterable
import math

from core.knapsack import KnapsackProblem


def _sum_nonnegative(values: Iterable[float]) -> float:
    """Sum without losing small terms; overflow of non-negative terms is infinity."""
    try:
        return math.fsum(values)
    except OverflowError:
        return math.inf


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
    if not isinstance(problem, KnapsackProblem):
        raise ValueError("problem must be a KnapsackProblem instance.")
    if not isinstance(binary_vector, (list, tuple)):
        raise ValueError("binary_vector must be a list or tuple of integer bits.")
    if len(binary_vector) != problem.num_items:
        raise ValueError(
            f"Binary vector length ({len(binary_vector)}) must match problem items ({problem.num_items})"
        )

    for bit in binary_vector:
        if type(bit) is not int or bit not in (0, 1):
            raise ValueError(f"Binary vector elements must be 0 or 1, encountered {bit!r}")

    selected = [item for bit, item in zip(binary_vector, problem.items) if bit == 1]
    total_value = _sum_nonnegative(item.value for item in selected)
    total_weight = _sum_nonnegative(item.weight for item in selected)
    is_feasible = total_weight <= problem.capacity
    return total_value, total_weight, is_feasible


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
        key=lambda idx: (problem[idx].density, -problem[idx].weight)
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
    if not isinstance(problem, KnapsackProblem):
        raise ValueError("problem must be a KnapsackProblem instance.")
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
                key=lambda idx: problem[idx].density,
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
            problem[left].density < problem[right].density
            for left, right in zip(sorted_indices, sorted_indices[1:])
        ):
            raise ValueError("sorted_indices must be sorted by descending density.")

    if remaining_capacity <= 0.0 or start_index == problem.num_items:
        return 0.0

    gains: list[float] = []
    rem_cap = remaining_capacity

    for k in range(start_index, len(sorted_indices)):
        item_idx = sorted_indices[k]
        item = problem[item_idx]

        if item.weight <= rem_cap:
            rem_cap -= item.weight
            gains.append(item.value)
            if rem_cap <= 0.0:
                break
        else:
            # Fractional take of the critical item
            gains.append((rem_cap / item.weight) * item.value)
            break

    return _sum_nonnegative(gains)
