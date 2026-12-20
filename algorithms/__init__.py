"""Algorithms package providing 0/1 Knapsack solvers.

Solvers:
- solve_astar: Exact search using A* with fractional knapsack bounding and pruning (TV2).
- solve_firefly: Metaheuristic swarm intelligence using Firefly Algorithm (TV3).
- FireflyConfig: Configuration parameters dataclass for Firefly Algorithm.
"""

__all__ = ["solve_astar", "solve_firefly", "FireflyConfig"]


def __getattr__(name: str):
    """Load a solver only when the caller requests it.

    A* uses only the standard library and core package. Keeping Firefly's
    NumPy dependency lazy lets the CLI run A* without importing the optional
    metaheuristic stack.
    """
    if name == "solve_astar":
        from algorithms.astar import solve_astar

        return solve_astar
    if name in {"solve_firefly", "FireflyConfig"}:
        from algorithms.firefly import FireflyConfig, solve_firefly

        return {"solve_firefly": solve_firefly, "FireflyConfig": FireflyConfig}[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
