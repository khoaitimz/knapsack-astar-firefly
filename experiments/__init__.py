"""Experiments package for benchmarking and empirical comparison between A* and Firefly."""

__all__ = ["run_benchmark", "export_benchmark_results"]


def __getattr__(name: str):
    """Load benchmark plotting dependencies only when used."""
    if name in {"run_benchmark", "export_benchmark_results"}:
        from experiments.benchmark import export_benchmark_results, run_benchmark

        return {
            "run_benchmark": run_benchmark,
            "export_benchmark_results": export_benchmark_results,
        }[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
