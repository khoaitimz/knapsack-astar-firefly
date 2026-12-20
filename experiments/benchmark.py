"""Empirical benchmarking framework comparing A* Search and Firefly Algorithm.

Responsible member: TV4
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import platform
import statistics
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from algorithms.astar import solve_astar
from algorithms.firefly import FireflyConfig, solve_firefly
from core.dataset import generate_dataset
from core.knapsack import Item, KnapsackProblem, SolutionResult, require_int, require_problem, _validate_number

DEFAULT_RESULTS_DIR = PROJECT_ROOT / "experiments" / "results"

SCENARIO_SIZES = (10, 15, 20, 30, 50, 100, 200)


def problem_fingerprint(problem: KnapsackProblem) -> str:
    """Versioned content ID; names are labels, item order and IDs are data.

    Hex floats encode the exact numeric inputs without decimal rounding;
    equivalent integer/float inputs have the same encoding.
    """
    require_problem(problem)
    payload = [
        "knapsack-v1",
        float(problem.capacity).hex(),
        [[item.id, float(item.value).hex(), float(item.weight).hex()]
         for item in problem.items],
    ]
    encoded = json.dumps(payload, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def validate_solver_result(
    problem: KnapsackProblem, result: SolutionResult, algorithm: str,
) -> tuple[float, float]:
    """Independently verify a result before recording it; reject invalid runs.

    This verifies feasibility and consistency, not a proof of global optimality.
    Status must belong to the solver's contract; only A* may claim optimal.
    """
    require_problem(problem)
    if not isinstance(result, SolutionResult):
        raise ValueError(f"{algorithm}: expected SolutionResult.")
    bits = result.binary_vector
    if not isinstance(bits, list) or len(bits) != problem.num_items or any(
        type(bit) is not int or bit not in (0, 1) for bit in bits
    ):
        raise ValueError(f"{algorithm}: invalid binary_vector.")
    indices = result.selected_indices
    if not isinstance(indices, list) or any(
        type(index) is not int or not 0 <= index < problem.num_items for index in indices
    ):
        raise ValueError(f"{algorithm}: invalid selected_indices.")
    if len(set(indices)) != len(indices) or set(indices) != {
        index for index, bit in enumerate(bits) if bit
    }:
        raise ValueError(f"{algorithm}: selected_indices do not match binary_vector.")
    selected = [item for item, bit in zip(problem.items, bits) if bit]
    try:
        value = math.fsum(item.value for item in selected)
        weight = math.fsum(item.weight for item in selected)
    except OverflowError as exc:
        raise ValueError(f"{algorithm}: recomputed totals overflow.") from exc
    for name, reported, computed in (
        ("total_value", result.total_value, value),
        ("total_weight", result.total_weight, weight),
    ):
        _validate_number(reported, name)
        _validate_number(computed, f"recomputed {name}")
        if reported != computed:
            raise ValueError(f"{algorithm}: {name} differs from recomputed total.")
    if type(result.is_feasible) is not bool or result.is_feasible != (weight <= problem.capacity):
        raise ValueError(f"{algorithm}: is_feasible contradicts capacity check.")
    if not result.is_feasible:
        raise ValueError(f"{algorithm}: infeasible result cannot enter benchmark statistics.")
    allowed = {
        "astar": {"optimal", "time_limit", "max_expanded"},
        "firefly": {"max_iter", "time_limit"},
    }
    if result.algorithm_name != algorithm or not isinstance(result.status, str) or result.status not in allowed.get(algorithm, set()):
        raise ValueError(f"{algorithm}: invalid algorithm_name or status.")
    _validate_number(result.execution_time_ms, "execution_time_ms")
    return value, weight


def run_benchmark(
    problems: list[KnapsackProblem],
    firefly_config: FireflyConfig | None = None,
    fa_runs: int = 5,
    astar_time_limit_sec: float = 5.0,
    astar_max_expanded_nodes: int = 100_000,
) -> list[dict[str, float | int | str | bool]]:
    """Runs comparative benchmark between A* Search and Firefly Algorithm."""
    if not problems:
        raise ValueError("Benchmark problems list cannot be empty.")
    require_int(fa_runs, "fa_runs", minimum=1)
    _validate_number(astar_time_limit_sec, "astar_time_limit_sec", positive=True)
    require_int(astar_max_expanded_nodes, "astar_max_expanded_nodes", minimum=1)
    for problem in problems:
        require_problem(problem)

    if firefly_config is None:
        firefly_config = FireflyConfig()
    elif not isinstance(firefly_config, FireflyConfig):
        raise ValueError("firefly_config must be a FireflyConfig instance.")

    records: list[dict[str, float | int | str | bool]] = []

    for prob in problems:
        problem_id = problem_fingerprint(prob)
        astar_res = solve_astar(
            problem=prob,
            time_limit_sec=astar_time_limit_sec,
            max_expanded_nodes=astar_max_expanded_nodes,
        )
        astar_value, astar_weight = validate_solver_result(prob, astar_res, "astar")
        records.append(
            {
                "problem_id": problem_id,
                "problem_name": prob.name,
                "num_items": prob.num_items,
                "capacity": prob.capacity,
                "algorithm": "astar",
                "run_id": 0,
                "total_value": astar_value,
                "total_weight": astar_weight,
                "is_feasible": astar_res.is_feasible,
                "execution_time_ms": astar_res.execution_time_ms,
                "status": astar_res.status,
                "expanded_nodes": int(astar_res.metrics.get("expanded_nodes", 0)),
                "generated_nodes": int(astar_res.metrics.get("generated_nodes", 0)),
                "pruned_nodes": int(astar_res.metrics.get("pruned_nodes", 0)),
                "iterations": 0,
                "final_history_value": 0.0,
                "seed": None,
                "population_size": 0,
                "max_iterations": 0,
                "time_limit_sec": float(astar_time_limit_sec),
                "max_expanded_nodes": int(astar_max_expanded_nodes),
            }
        )

        for run_idx in range(fa_runs):
            base_seed = firefly_config.seed
            run_seed = None if base_seed is None else base_seed + run_idx
            run_cfg = FireflyConfig(
                population_size=firefly_config.population_size,
                max_iterations=firefly_config.max_iterations,
                alpha=firefly_config.alpha,
                alpha_decay=firefly_config.alpha_decay,
                beta0=firefly_config.beta0,
                gamma=firefly_config.gamma,
                coord_min=firefly_config.coord_min,
                coord_max=firefly_config.coord_max,
                time_limit_sec=firefly_config.time_limit_sec,
                seed=run_seed,
            )
            fa_res = solve_firefly(problem=prob, config=run_cfg)
            fa_value, fa_weight = validate_solver_result(prob, fa_res, "firefly")
            history = fa_res.metrics.get("convergence_history", [])
            records.append(
                {
                    "problem_id": problem_id,
                    "problem_name": prob.name,
                    "num_items": prob.num_items,
                    "capacity": prob.capacity,
                    "algorithm": "firefly",
                    "run_id": run_idx,
                    "total_value": fa_value,
                    "total_weight": fa_weight,
                    "is_feasible": fa_res.is_feasible,
                    "execution_time_ms": fa_res.execution_time_ms,
                    "status": fa_res.status,
                    "expanded_nodes": 0,
                    "generated_nodes": 0,
                    "pruned_nodes": 0,
                    "iterations": int(fa_res.metrics.get("iterations", 0)),
                    "final_history_value": float(history[-1]) if history else 0.0,
                    "seed": run_seed,
                    "population_size": int(run_cfg.population_size),
                    "max_iterations": int(run_cfg.max_iterations),
                    "time_limit_sec": float(run_cfg.time_limit_sec),
                    "max_expanded_nodes": 0,
                }
            )

    return records


def _group_records(
    records: list[dict[str, float | int | str | bool]],
) -> dict[str, dict[str, list[dict[str, float | int | str | bool]]]]:
    grouped: dict[str, dict[str, list[dict[str, float | int | str | bool]]]] = {}
    for row in records:
        problem_id = row.get("problem_id")
        if not isinstance(problem_id, str) or not problem_id:
            raise ValueError("Benchmark records require problem_id; regenerate legacy records without content IDs.")
        algo = str(row["algorithm"])
        grouped.setdefault(problem_id, {}).setdefault(algo, []).append(row)
    return grouped


def summarize_benchmark(
    records: list[dict[str, float | int | str | bool]],
) -> list[dict[str, float | int | str | bool | None]]:
    summaries: list[dict[str, float | int | str | bool | None]] = []
    grouped = _group_records(records)
    for problem_id, by_algo in grouped.items():
        astar_rows = by_algo.get("astar", [])
        fa_rows = by_algo.get("firefly", [])
        if not astar_rows and not fa_rows:
            continue
        for row in astar_rows + fa_rows:
            if row.get("is_feasible") is not True:
                raise ValueError("Infeasible benchmark records cannot enter gap statistics.")
            _validate_number(row["total_value"], "total_value")
        astar = next((row for row in astar_rows if row["status"] == "optimal"),
                     astar_rows[0] if astar_rows else fa_rows[0])
        astar_value = float(astar["total_value"]) if astar_rows else None
        fa_values = [float(r["total_value"]) for r in fa_rows]
        fa_times = [float(r["execution_time_ms"]) for r in fa_rows]
        fa_best = max(fa_values) if fa_values else 0.0
        fa_mean = statistics.fmean(fa_values) if fa_values else 0.0
        fa_std = statistics.pstdev(fa_values) if len(fa_values) > 1 else 0.0
        fa_time_mean = statistics.fmean(fa_times) if fa_times else 0.0
        fa_time_std = statistics.pstdev(fa_times) if len(fa_times) > 1 else 0.0
        proven = bool(astar_rows) and astar["status"] == "optimal"
        gap = None
        if proven and astar_value is not None and astar_value > 0.0 and fa_values:
            gap = (astar_value - fa_mean) / astar_value * 100.0
        difference = None
        if not proven and astar_value is not None and astar_value > 0.0 and fa_values:
            difference = (astar_value - fa_mean) / astar_value * 100.0
        summaries.append(
            {
                "problem_id": problem_id,
                "problem_name": str(astar["problem_name"]),
                "num_items": int(astar["num_items"]),
                "capacity": float(astar["capacity"]),
                "astar_value": astar_value,
                "astar_time_ms": float(astar["execution_time_ms"]) if astar_rows else None,
                "astar_status": str(astar["status"]) if astar_rows else "unavailable",
                "astar_expanded_nodes": int(astar.get("expanded_nodes", 0)),
                "fa_runs": len(fa_rows),
                "fa_best": fa_best,
                "fa_mean": fa_mean,
                "fa_std": fa_std,
                "fa_time_mean_ms": fa_time_mean,
                "fa_time_std_ms": fa_time_std,
                "reference_kind": "optimal" if proven else ("best_known" if astar_rows else "unavailable"),
                "best_known_difference_pct": difference,
                "optimality_gap_pct": gap,
                "gap_available": gap is not None,
            }
        )
    return summaries


def _save_plots(
    records: list[dict[str, float | int | str | bool]],
    summaries: list[dict[str, float | int | str | bool | None]],
    output_dir: Path,
) -> list[str]:
    paths: list[str] = []
    if not summaries:
        return paths

    by_n: dict[int, list[dict[str, float | int | str | bool]]] = {}
    for row in summaries:
        by_n.setdefault(int(row["num_items"]), []).append(row)
    sizes = sorted(by_n)
    astar_times = [statistics.fmean(float(r["astar_time_ms"]) for r in by_n[n] if r["astar_time_ms"] is not None)
                   if any(r["astar_time_ms"] is not None for r in by_n[n]) else math.nan for n in sizes]
    fa_times = [statistics.fmean(float(r["fa_time_mean_ms"]) for r in by_n[n]) for n in sizes]
    astar_values = [statistics.fmean(float(r["astar_value"]) for r in by_n[n] if r["astar_value"] is not None)
                    if any(r["astar_value"] is not None for r in by_n[n]) else math.nan for n in sizes]
    fa_values = [statistics.fmean(float(r["fa_mean"]) for r in by_n[n]) for n in sizes]
    gaps = []
    for n in sizes:
        usable = [float(r["optimality_gap_pct"]) for r in by_n[n] if r.get("gap_available")]
        gaps.append(statistics.fmean(usable) if usable else math.nan)

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(sizes, astar_times, marker="o", label="A*")
    ax.plot(sizes, fa_times, marker="s", label="Firefly (mean)")
    ax.set_xlabel("Number of items (n)")
    ax.set_ylabel("Execution time (ms)")
    ax.set_title("Runtime vs problem size")
    ax.legend()
    ax.grid(True, alpha=0.3)
    time_path = output_dir / "runtime_vs_n.png"
    fig.tight_layout()
    fig.savefig(time_path, dpi=120)
    plt.close(fig)
    paths.append(str(time_path))

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(sizes, astar_values, marker="o", label="A* value")
    ax.plot(sizes, fa_values, marker="s", label="FA mean value")
    ax.set_xlabel("Number of items (n)")
    ax.set_ylabel("Objective value")
    ax.set_title("Solution quality vs problem size")
    ax.legend()
    ax.grid(True, alpha=0.3)
    quality_path = output_dir / "quality_vs_n.png"
    fig.tight_layout()
    fig.savefig(quality_path, dpi=120)
    plt.close(fig)
    paths.append(str(quality_path))

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(sizes, gaps, marker="^", color="tab:red")
    ax.set_xlabel("Number of items (n)")
    ax.set_ylabel("Optimality gap (%)")
    ax.set_title("Firefly optimality gap vs A* (when A* is optimal)")
    ax.grid(True, alpha=0.3)
    gap_path = output_dir / "optimality_gap_vs_n.png"
    fig.tight_layout()
    fig.savefig(gap_path, dpi=120)
    plt.close(fig)
    paths.append(str(gap_path))

    fig, ax = plt.subplots(figsize=(8, 5))
    plotted = 0
    for row in records:
        if row["algorithm"] != "firefly" or int(row["run_id"]) != 0:
            continue
        history_end = float(row.get("final_history_value", 0.0))
        ax.scatter([int(row["num_items"])], [history_end], alpha=0.7)
        plotted += 1
    if plotted:
        ax.set_xlabel("Number of items (n)")
        ax.set_ylabel("FA final history value (run 0)")
        ax.set_title("Firefly convergence endpoint by size")
        ax.grid(True, alpha=0.3)
        conv_path = output_dir / "fa_convergence_endpoint.png"
        fig.tight_layout()
        fig.savefig(conv_path, dpi=120)
        paths.append(str(conv_path))
    plt.close(fig)

    return paths


def export_benchmark_results(
    records: list[dict[str, float | int | str | bool]],
    output_dir: str = "experiments/results",
) -> dict[str, str]:
    """Publish a complete, isolated run bundle without overwriting prior exports.

    Empty runs contain two empty CSV files and two JSON arrays ([]), no PNGs.
    A failed export raises without publishing a run directory.
    """
    summaries = summarize_benchmark(records)
    out_path = Path(output_dir)
    if not out_path.is_absolute():
        out_path = PROJECT_ROOT / out_path
    out_path.mkdir(parents=True, exist_ok=True)
    run_path = out_path / f"run-{uuid.uuid4().hex}"
    filenames = {
        "csv_path": "benchmark_records.csv",
        "json_path": "benchmark_records.json",
        "summary_csv_path": "benchmark_summary.csv",
        "summary_json_path": "benchmark_summary.json",
    }

    # Stage on the same filesystem so rename publishes the entire bundle at once.
    # The context removes only this invocation's temporary files on failure.
    with tempfile.TemporaryDirectory(prefix=".export-", dir=out_path) as temporary:
        staging = Path(temporary)
        for rows, csv_key, json_key in (
            (records, "csv_path", "json_path"),
            (summaries, "summary_csv_path", "summary_json_path"),
        ):
            with (staging / filenames[csv_key]).open("w", encoding="utf-8", newline="") as f:
                if rows:
                    writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                    writer.writeheader()
                    writer.writerows(rows)
            with (staging / filenames[json_key]).open("w", encoding="utf-8") as f:
                json.dump(rows, f, indent=2)
        plot_paths = _save_plots(records, summaries, staging)
        if records:
            metadata = {
                "generated_at_utc": datetime.now(timezone.utc).isoformat(),
                "python_version": platform.python_version(),
                "platform": platform.platform(),
                "record_count": len(records),
                "summary_count": len(summaries),
            }
            with (staging / "benchmark_metadata.json").open("w", encoding="utf-8") as f:
                json.dump(metadata, f, indent=2)
        staging.rename(run_path)

    result = {key: str(run_path / filename) for key, filename in filenames.items()}
    if plot_paths:
        result["plot_dir"] = str(run_path)
    return result


def _correlated_problem(n_items: int, capacity_ratio: float, seed: int, name: str) -> KnapsackProblem:
    base = generate_dataset(
        n_items=n_items,
        capacity_ratio=1.0,
        min_weight=1.0,
        max_weight=20.0,
        min_value=1.0,
        max_value=50.0,
        seed=seed,
        name=name,
    )
    items = [
        Item(value=round(item.weight * 2.4, 2), weight=item.weight, id=item.id)
        for item in base.items
    ]
    total_weight = sum(item.weight for item in items)
    return KnapsackProblem(items=items, capacity=total_weight * capacity_ratio, name=name)


def build_experiment_suite() -> list[KnapsackProblem]:
    problems: list[KnapsackProblem] = []
    for n in SCENARIO_SIZES:
        problems.append(
            generate_dataset(
                n_items=n,
                capacity_ratio=0.5,
                seed=1000 + n,
                name=f"random_n{n}",
            )
        )
        problems.append(
            _correlated_problem(n, capacity_ratio=0.5, seed=2000 + n, name=f"correlated_n{n}")
        )
        problems.append(
            generate_dataset(
                n_items=n,
                capacity_ratio=0.25,
                seed=3000 + n,
                name=f"tight_n{n}",
            )
        )
        problems.append(
            generate_dataset(
                n_items=n,
                capacity_ratio=0.8,
                seed=4000 + n,
                name=f"wide_n{n}",
            )
        )
    return problems


def _config_for_size(n_items: int) -> FireflyConfig:
    if n_items <= 20:
        return FireflyConfig(population_size=20, max_iterations=80, time_limit_sec=5.0, seed=42)
    if n_items <= 50:
        return FireflyConfig(population_size=16, max_iterations=50, time_limit_sec=5.0, seed=42)
    return FireflyConfig(population_size=12, max_iterations=30, time_limit_sec=5.0, seed=42)


def run_full_experiment(
    output_dir: str | Path = DEFAULT_RESULTS_DIR,
    fa_runs: int = 10,
    astar_time_limit_sec: float = 5.0,
) -> dict[str, str]:
    problems = build_experiment_suite()
    records: list[dict[str, float | int | str | bool]] = []
    by_size: dict[int, list[KnapsackProblem]] = {}
    for problem in problems:
        by_size.setdefault(problem.num_items, []).append(problem)
    for n, group in sorted(by_size.items()):
        records.extend(
            run_benchmark(
                problems=group,
                firefly_config=_config_for_size(n),
                fa_runs=fa_runs,
                astar_time_limit_sec=astar_time_limit_sec,
                astar_max_expanded_nodes=100_000,
            )
        )
    return export_benchmark_results(records, output_dir=str(output_dir))


if __name__ == "__main__":
    paths = run_full_experiment()
    print("Benchmark export:")
    for key, value in paths.items():
        print(f"  {key}: {value}")
