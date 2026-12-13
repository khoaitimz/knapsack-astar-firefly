"""Firefly Algorithm Metaheuristic Solver for 0/1 Knapsack.

Responsible member: TV3

Algorithmic Design:
- Continuous Encoding:
    Each firefly represents a continuous vector Y_i in R^n bounded in [coord_min, coord_max].
- Binary Discretization:
    Continuous position is mapped to binary decision vector using sigmoid:
    sigma(y) = 1 / (1 + exp(-y))
    bit = 1 if sigma(y) >= 0.5 else 0
- Infeasibility Repair:
    Transformed vectors that violate capacity are repaired via repair_solution(..., strategy="density_asc").
- Light Intensity (Brightness):
    brightness_i = exact objective of the verified repaired vector.
- Movement & Attractiveness:
    Firefly i is attracted to firefly j only when brightness_j > brightness_i.
    If brightness_j <= brightness_i, no movement towards j occurs (avoiding neutral oscillations).
    Attractiveness: beta(r) = beta0 * exp(-gamma * r^2), where r = ||Y_i - Y_j||_2 / sqrt(n).
    Update: Y_i <- Y_i + beta * (Y_j - Y_i) + alpha_t * uniform_noise(-0.5, 0.5).
    Coordinates are clamped with np.clip(Y_i, coord_min, coord_max).
- Parameter Cooling:
    alpha_{t+1} = alpha_t * alpha_decay at end of each iteration.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction
import math
import sys
from time import perf_counter

import numpy as np
from numpy.typing import NDArray

from core.evaluation import evaluate_binary_solution_exact, repair_solution
from core.numerical import CONTRACT_VERSION, MAX_FINITE_EXACT, round_binary64
from core.knapsack import (
    KnapsackProblem,
    SolutionResult,
    require_int,
    require_problem,
    _validate_number,
)


@dataclass
class FireflyConfig:
    """Hyperparameter configuration for Firefly Algorithm.

    Attributes:
        population_size: Number of fireflies in swarm (>= 2).
        max_iterations: Maximum search iterations (>= 1).
        alpha: Initial randomization parameter scale (>= 0.0).
        alpha_decay: Cooling multiplier per iteration (0.0 < alpha_decay <= 1.0).
        beta0: Maximum attractiveness at zero distance (>= 0.0).
        gamma: Light absorption coefficient (>= 0.0).
        coord_min: Lower bound for continuous coordinates (< coord_max).
        coord_max: Upper bound for continuous coordinates (> coord_min).
        time_limit_sec: Wall-clock timeout threshold in seconds (> 0.0).
        seed: Random seed for deterministic reproducibility (None for non-deterministic).
    """

    population_size: int = 20
    max_iterations: int = 100
    alpha: float = 0.5
    alpha_decay: float = 0.98
    beta0: float = 1.0
    gamma: float = 1.0
    coord_min: float = -6.0
    coord_max: float = 6.0
    time_limit_sec: float = 5.0
    seed: int | None = 42

    def __post_init__(self) -> None:
        require_int(self.population_size, "population_size", minimum=2)
        require_int(self.max_iterations, "max_iterations", minimum=1)
        _validate_number(self.alpha, "alpha")
        _validate_number(self.beta0, "beta0")
        _validate_number(self.gamma, "gamma")
        _validate_number(self.time_limit_sec, "time_limit_sec", positive=True)
        if isinstance(self.alpha_decay, bool) or not (
            type(self.alpha_decay) in (int, float)
            and math.isfinite(self.alpha_decay)
            and 0.0 < self.alpha_decay <= 1.0
        ):
            raise ValueError(
                f"alpha_decay must be in (0.0, 1.0], got {self.alpha_decay!r}"
            )
        if isinstance(self.coord_min, bool) or isinstance(self.coord_max, bool):
            raise ValueError(
                f"Coordinates must have a positive finite span, got [{self.coord_min}, {self.coord_max}]"
            )
        try:
            coord_span = self.coord_max - self.coord_min
            valid_span = math.isfinite(coord_span) and coord_span > 0.0
        except (TypeError, ValueError, OverflowError):
            valid_span = False
        if not valid_span:
            raise ValueError(
                f"Coordinates must have a positive finite span, got [{self.coord_min}, {self.coord_max}]"
            )
        require_int(self.seed, "seed", allow_none=True)


def gamma_times_r_squared(
    delta: NDArray[np.float64] | list[float],
    gamma: float,
    n_items: int,
) -> float:
    """gamma * r^2 with r = ||delta||_2 / sqrt(n), without intermediate overflow.

    The published attractiveness is beta0 * exp(-gamma * r^2). Squaring the
    Euclidean distance in float64 first can overflow even when gamma * r^2 is
    finite. Exact rational accumulation keeps the product when it is representable.
    """
    if n_items <= 0:
        raise ValueError(f"n_items must be positive, got {n_items!r}")
    if gamma == 0.0:
        return 0.0
    total = Fraction(0)
    for component in np.asarray(delta, dtype=float).ravel():
        value = float(component)
        total += Fraction(value) * Fraction(value)
    product = Fraction(float(gamma)) * total / Fraction(n_items)
    try:
        return float(product)
    except OverflowError:
        return math.inf


def attractiveness(beta0: float, gamma: float, delta: NDArray[np.float64] | list[float], n_items: int) -> float:
    """Evaluate beta0 * exp(-gamma * r^2) without intermediate underflow."""
    if beta0 == 0.0:
        return 0.0
    if gamma <= 0.0:
        return float(beta0)
    product = gamma_times_r_squared(delta, gamma, n_items)
    if product == 0.0:
        return float(beta0)
    if not math.isfinite(product):
        return 0.0
    if product <= -math.log(sys.float_info.min):
        value = float(beta0) * math.exp(-product)
        # Preserve the ordinary path only when both exponential and result
        # are normal; double rounding can otherwise lose the last subnormal.
        if value >= sys.float_info.min:
            return value

    # beta0 < 2**max_exp and exp(-p) < 2**(-p) for p > 0.
    # Beyond this conservative bound the result is below half the smallest
    # subnormal, even for the largest beta0, and rounds to zero.
    zero_bound = sys.float_info.max_exp - (sys.float_info.min_exp - sys.float_info.mant_dig) + 1
    if product >= zero_bound:
        return 0.0
    # Round only the final product to float, not a subnormal exp(-product).
    with localcontext() as ctx:
        ctx.prec = 80
        value = Decimal.from_float(float(beta0)) * (-Decimal.from_float(product)).exp()
        return float(value)


def solve_firefly(
    problem: KnapsackProblem,
    config: FireflyConfig | None = None,
    *,
    stop_check: object | None = None,
) -> SolutionResult:
    """Return a verified v2 incumbent without an optimality claim.

    Nonfinite movement intermediates terminate before clipping/binarization.
    History is accumulated exactly; the legacy display history is projected,
    with None for out-of-range values, alongside JSON-safe exact fractions.
    """
    started_at = perf_counter()
    require_problem(problem)
    if config is None:
        config = FireflyConfig()
    elif not isinstance(config, FireflyConfig):
        raise ValueError("config must be a FireflyConfig instance.")

    deadline = started_at + config.time_limit_sec
    reason = None

    def cancelled() -> bool:
        nonlocal reason
        if callable(stop_check) and stop_check():
            reason = "cancelled"
            return True
        if perf_counter() >= deadline:
            reason = "time_limit"
            return True
        return False

    seed = config.seed
    # NumPy expects nonnegative entropy, so encode negative seeds as a sequence.
    entropy = [abs(seed), 1] if seed is not None and seed < 0 else seed
    rng = np.random.default_rng(entropy)
    item_count = problem.num_items
    best_bits = [0] * item_count
    best = evaluate_binary_solution_exact(problem, best_bits)

    def finite(value):
        if not np.all(np.isfinite(value)):
            raise FloatingPointError("Nonfinite Firefly movement intermediate")
        return value

    def evaluate_position(position: NDArray[np.float64]) -> Fraction | None:
        nonlocal best_bits, best
        finite(position)  # Never binarize NaN or infinity, including initialization.
        bits = (position >= 0.0).astype(int).tolist()
        evaluated = evaluate_binary_solution_exact(problem, bits)
        while not evaluated.is_feasible:
            if cancelled():
                return None
            bits = repair_solution(problem, bits, strategy="density_asc")
            evaluated = evaluate_binary_solution_exact(problem, bits)
        # Keep a successful repair even if it consumed the remaining budget.
        if evaluated.objective_exact > best.objective_exact:
            best_bits, best = list(bits), evaluated
        return evaluated.objective_exact

    positions: list[NDArray[np.float64]] = []
    brightness: list[Fraction] = []
    history: list[Fraction] = []

    def update_positions(alpha: float) -> bool:
        for index in range(len(positions)):
            for other, other_value in enumerate(brightness):
                if cancelled():
                    return False
                if other_value <= brightness[index]:
                    continue
                # Preserve the original formula and left-to-right addition.
                # Check every intermediate; clipping is not an overflow policy.
                with np.errstate(over="raise", invalid="raise"):
                    delta = finite(positions[other] - positions[index])
                    attraction = finite(attractiveness(
                        config.beta0, config.gamma, delta, item_count
                    ))
                    noise = finite(rng.uniform(-0.5, 0.5, size=item_count))
                    directed = finite(attraction * delta)
                    randomized = finite(alpha * noise)
                    position = finite(positions[index] + directed)
                    position = finite(position + randomized)
                position = np.clip(position, config.coord_min, config.coord_max)
                value = evaluate_position(position)
                if value is None:
                    return False
                positions[index] = position
                brightness[index] = value
        return True

    try:
        for _ in range(config.population_size):
            if cancelled():
                break
            position = rng.uniform(config.coord_min, config.coord_max, size=item_count)
            value = evaluate_position(position)
            if value is None:
                break
            positions.append(position)
            brightness.append(value)

        alpha = config.alpha
        if len(positions) == config.population_size:
            for _ in range(config.max_iterations):
                if not update_positions(alpha):
                    break
                history.append(best.objective_exact)
                alpha = finite(alpha * config.alpha_decay)
    except ArithmeticError:
        reason = "numerical_failure"

    verified = evaluate_binary_solution_exact(problem, best_bits)
    if not verified.is_feasible or verified != best:
        raise ValueError("Firefly incumbent failed exact consistency validation.")
    finished_at = perf_counter()
    if reason is None:
        reason = "time_limit" if finished_at >= deadline else "max_iterations"
    status = {"time_limit": "time_limit", "max_iterations": "max_iter",
              "cancelled": "feasible", "numerical_failure": "feasible"}[reason]
    return SolutionResult(
        algorithm_name="firefly",
        selected_indices=[index for index, bit in enumerate(best_bits) if bit == 1],
        binary_vector=best_bits,
        total_value=best.total_value,
        total_weight=best.total_weight,
        is_feasible=best.is_feasible,
        execution_time_ms=max(0.0, (finished_at - started_at) * 1000.0),
        status=status, objective_exact=best.objective_exact,
        objective_range=best.objective_range, contract_version=CONTRACT_VERSION,
        optimality_proven=False, termination_reason=reason, proof_provenance=None,
        metrics={"iterations": len(history),
                 "convergence_history": [round_binary64(v) if v <= MAX_FINITE_EXACT else None
                                         for v in history],
                 "convergence_history_exact": [
                     {"numerator": str(v.numerator), "denominator": str(v.denominator)}
                     for v in history]},
    )
