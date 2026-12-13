"""Exact branch-and-bound A* for knapsack-binary64-exact-v2.

For a partial state, g is skipped value, h is remaining value minus the
fractional gain. Thus f = V_all - U: min-f orders the largest exact upper
bound first. Only the clock and public projections use floating point.
"""
from __future__ import annotations

import heapq
import math
import time
from dataclasses import dataclass
from fractions import Fraction

from core.evaluation import evaluate_binary_solution_exact
from core.knapsack import KnapsackProblem, SolutionResult, require_int, require_problem, _validate_number
from core.numerical import CONTRACT_VERSION


@dataclass(frozen=True, slots=True)
class _AStarState:
    level: int
    current_weight: Fraction
    current_value: Fraction
    chosen_mask: int
    g_cost: Fraction
    h_cost: Fraction
    upper_bound: Fraction

    @property
    def f_cost(self) -> Fraction:
        return self.g_cost + self.h_cost


def _capacity_envelope(capacity: float) -> Fraction:
    # ulp is an exactly representable power of two, including at max finite.
    # Do not form the midpoint in binary64 (it may overflow or round down).
    return Fraction(capacity) + Fraction(math.ulp(capacity)) / 2


def _fractional_gain(
    values: tuple[Fraction, ...], weights: tuple[Fraction, ...],
    order: tuple[int, ...], level: int, remaining: Fraction,
) -> Fraction:
    """Exact fractional relaxation for a density-sorted suffix."""
    gain = Fraction(0)
    for index in order[level:]:
        if remaining <= 0:
            break
        amount = min(weights[index], remaining)
        gain += values[index] * amount / weights[index]
        remaining -= amount
    return gain


def solve_astar(
    problem: KnapsackProblem,
    time_limit_sec: float = 5.0,
    max_expanded_nodes: int = 100_000,
    *,
    stop_check: object | None = None,
) -> SolutionResult:
    """Return a v2 exact-objective incumbent and explicit termination metadata.

    Cancellation returns status feasible/reason cancelled, not time_limit.
    Limits are cooperative. A completed frontier/bound proof takes precedence
    over a coincident resource limit. Unexpected programming/input errors are
    propagated, not mislabeled as numerical failures.
    """
    require_problem(problem)
    _validate_number(time_limit_sec, "time_limit_sec", positive=True)
    require_int(max_expanded_nodes, "max_expanded_nodes", minimum=1)
    started = time.perf_counter()
    # Isolate the run from subsequent reassignment of mutable problem fields.
    problem = KnapsackProblem(tuple(problem.items), problem.capacity, problem.name)
    n = problem.num_items
    best_mask = 0
    best = evaluate_binary_solution_exact(problem, [0] * n)
    initial = best
    expanded = generated = pruned = max_frontier = 0

    def stop_reason() -> str | None:
        if callable(stop_check) and stop_check():
            return "cancelled"
        if time.perf_counter() - started >= time_limit_sec:
            return "time_limit"
        return None

    def result(reason: str) -> SolutionResult:
        proven = reason in ("frontier_exhausted", "bound_closed")
        status = {"frontier_exhausted": "optimal", "bound_closed": "optimal",
                  "time_limit": "time_limit", "node_limit": "max_expanded",
                  "cancelled": "feasible", "numerical_failure": "feasible"}[reason]
        bits = [int(bool(best_mask & (1 << i))) for i in range(n)]
        return SolutionResult(
            algorithm_name="astar", selected_indices=[i for i, b in enumerate(bits) if b],
            binary_vector=bits, total_value=best.total_value, total_weight=best.total_weight,
            is_feasible=best.is_feasible,
            execution_time_ms=max(0., (time.perf_counter() - started) * 1000),
            status=status, objective_exact=best.objective_exact,
            objective_range=best.objective_range, contract_version=CONTRACT_VERSION,
            optimality_proven=proven, termination_reason=reason,
            proof_provenance={"producer": "algorithms.astar.solve_astar",
                              "build": "exact-bnb-v2-1", "method": reason} if proven else None,
            metrics={"expanded_nodes": expanded, "generated_nodes": generated,
                     "pruned_nodes": pruned, "max_frontier_size": max_frontier,
                     "initial_incumbent_value": initial.total_value},
        )

    def consider(mask: int):
        nonlocal best, best_mask
        evaluated = evaluate_binary_solution_exact(problem, [int(bool(mask & (1 << i))) for i in range(n)])
        if evaluated.is_feasible and evaluated.objective_exact > best.objective_exact:
            best, best_mask = evaluated, mask
        return evaluated

    try:
        reason = stop_reason()
        if reason:
            return result(reason)
        values = tuple(Fraction(item.value) for item in problem.items)
        weights = tuple(Fraction(item.weight) for item in problem.items)
        order = tuple(sorted(range(n), key=lambda i: values[i] / weights[i], reverse=True))
        envelope = _capacity_envelope(problem.capacity)
        suffix = [Fraction(0)] * (n + 1)
        for level in range(n - 1, -1, -1):
            suffix[level] = suffix[level + 1] + values[order[level]]
        greedy_mask = 0
        for index in order:
            reason = stop_reason()
            if reason:
                initial = best
                return result(reason)
            if values[index] == 0:
                continue
            trial = greedy_mask | (1 << index)
            evaluated = consider(trial)
            if evaluated.is_feasible:
                greedy_mask = trial
        initial = best
        reason = stop_reason()
        if reason:
            return result(reason)
        gain = _fractional_gain(values, weights, order, 0, envelope)
        root = _AStarState(0, Fraction(0), Fraction(0), 0, Fraction(0), suffix[0] - gain, gain)
        queue = [(root.f_cost, 0, root)]
        generated = max_frontier = 1
        counter = 0
        while queue:
            # Heap min-f == max-U. A stale bound still safely covers its subtree.
            if queue[0][2].upper_bound <= best.objective_exact:
                pruned += len(queue)
                return result("bound_closed")
            reason = stop_reason()
            if reason:
                return result(reason)
            if expanded >= max_expanded_nodes:
                return result("node_limit")
            _, _, state = heapq.heappop(queue)
            expanded += 1
            index = order[state.level]
            level = state.level + 1
            for take in (True, False):
                mask = state.chosen_mask | (1 << index) if take else state.chosen_mask
                weight = state.current_weight + (weights[index] if take else 0)
                value = state.current_value + (values[index] if take else 0)
                generated += 1
                if weight > envelope:
                    pruned += 1
                    continue
                consider(mask)  # authoritative feasibility, not envelope acceptance
                gain = _fractional_gain(values, weights, order, level, envelope - weight)
                upper = value + gain
                if level == n or upper <= best.objective_exact:
                    pruned += 1
                    continue
                g = state.g_cost + (0 if take else values[index])
                child = _AStarState(level, weight, value, mask, g, suffix[level] - gain, upper)
                counter += 1
                heapq.heappush(queue, (child.f_cost, counter, child))
                max_frontier = max(max_frontier, len(queue))
        return result("frontier_exhausted")
    except ArithmeticError:
        # Exact arithmetic has no intentional overflow fallback. If it fails,
        # retain the last verified incumbent and never claim frontier closure.
        return result("numerical_failure")
