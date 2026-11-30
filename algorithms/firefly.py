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
    brightness_i = evaluate_binary_solution(problem, repaired_bits)[0] (total value).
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
import math
from time import perf_counter

import numpy as np
from numpy.typing import NDArray

from core.evaluation import evaluate_binary_solution, repair_solution
from core.knapsack import KnapsackProblem, SolutionResult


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
        if not isinstance(self.population_size, int) or self.population_size < 2:
            raise ValueError(
                f"population_size must be an integer >= 2, got {self.population_size}"
            )
        if not isinstance(self.max_iterations, int) or self.max_iterations < 1:
            raise ValueError(
                f"max_iterations must be an integer >= 1, got {self.max_iterations}"
            )
        if not math.isfinite(self.alpha) or self.alpha < 0.0:
            raise ValueError(f"alpha must be >= 0.0, got {self.alpha}")
        if not (0.0 < self.alpha_decay <= 1.0):
            raise ValueError(
                f"alpha_decay must be in (0.0, 1.0], got {self.alpha_decay}"
            )
        if not math.isfinite(self.beta0) or self.beta0 < 0.0:
            raise ValueError(f"beta0 must be >= 0.0, got {self.beta0}")
        if not math.isfinite(self.gamma) or self.gamma < 0.0:
            raise ValueError(f"gamma must be >= 0.0, got {self.gamma}")
        coord_span = self.coord_max - self.coord_min
        if not math.isfinite(coord_span) or coord_span <= 0.0:
            raise ValueError(
                f"Coordinates must have a positive finite span, got [{self.coord_min}, {self.coord_max}]"
            )
        if not math.isfinite(self.time_limit_sec) or self.time_limit_sec <= 0.0:
            raise ValueError(
                f"time_limit_sec must be positive finite float, got {self.time_limit_sec}"
            )
        if self.seed is not None and not isinstance(self.seed, int):
            raise ValueError(f"seed must be an integer or None, got {self.seed!r}")


def solve_firefly(
    problem: KnapsackProblem,
    config: FireflyConfig | None = None,
) -> SolutionResult:
    """Solves the 0/1 Knapsack Problem using the Firefly Algorithm metaheuristic.

    Args:
        problem: KnapsackProblem instance to solve.
        config: Hyperparameter configuration. If None, default FireflyConfig() is used.

    Returns:
        The best feasible solution evaluated, including the empty selection.
        Status is "time_limit" or "max_iter". The convergence history records
        the best value after each completed iteration. A result may include
        an improvement found during an interrupted iteration.
    """
    started_at = perf_counter()
    if config is None:
        config = FireflyConfig()

    deadline = started_at + config.time_limit_sec
    seed = config.seed
    # NumPy expects nonnegative entropy, so encode negative seeds as a sequence.
    entropy = [abs(seed), 1] if seed is not None and seed < 0 else seed
    rng = np.random.default_rng(entropy)

    item_count = problem.num_items
    best_bits = [0] * item_count
    best_value = 0.0
    best_weight = 0.0

    def evaluate_position(position: NDArray[np.float64]) -> float | None:
        nonlocal best_bits, best_value, best_weight

        # The sigmoid is increasing and crosses 0.5 at zero.
        bits = (position >= 0.0).astype(int).tolist()
        value, weight, feasible = evaluate_binary_solution(problem, bits)
        # Re-evaluate each repaired vector against the shared feasibility rule.
        while not feasible:
            if perf_counter() >= deadline:
                return None
            bits = repair_solution(problem, bits, strategy="density_asc")
            value, weight, feasible = evaluate_binary_solution(problem, bits)

        if value > best_value:
            best_bits, best_value, best_weight = bits, value, weight
        return value

    positions: list[NDArray[np.float64]] = []
    brightness: list[float] = []

    def update_positions(alpha: float) -> bool:
        for index in range(len(positions)):
            for other, other_value in enumerate(brightness):
                if perf_counter() >= deadline:
                    return False
                if other_value <= brightness[index]:
                    continue

                delta = positions[other] - positions[index]
                attraction = config.beta0
                if config.gamma > 0.0:
                    squared_distance = float(np.dot(delta, delta)) / item_count
                    attraction *= math.exp(-config.gamma * squared_distance)
                noise = rng.uniform(-0.5, 0.5, size=item_count)
                position = positions[index] + attraction * delta + alpha * noise
                position = np.clip(position, config.coord_min, config.coord_max)
                value = evaluate_position(position)
                if value is None:
                    return False
                positions[index] = position
                brightness[index] = value
        return True

    for _ in range(config.population_size):
        if perf_counter() >= deadline:
            break
        position = rng.uniform(config.coord_min, config.coord_max, size=item_count)
        value = evaluate_position(position)
        if value is None:
            break
        positions.append(position)
        brightness.append(value)

    alpha = config.alpha
    history: list[float] = []
    if len(positions) == config.population_size:
        for _ in range(config.max_iterations):
            if not update_positions(alpha):
                break
            history.append(best_value)
            alpha *= config.alpha_decay

    finished_at = perf_counter()
    return SolutionResult(
        algorithm_name="firefly",
        selected_indices=[index for index, bit in enumerate(best_bits) if bit == 1],
        binary_vector=best_bits,
        total_value=best_value,
        total_weight=best_weight,
        is_feasible=True,
        execution_time_ms=(finished_at - started_at) * 1000.0,
        status="time_limit" if finished_at >= deadline else "max_iter",
        metrics={"iterations": len(history), "convergence_history": history},
    )
