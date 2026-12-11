"""Empirical benchmarking framework comparing A* Search and Firefly Algorithm.

Responsible member: TV4
"""

from __future__ import annotations

import csv
import json
import math
import statistics
import sys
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
from core.knapsack import Item, KnapsackProblem

DEFAULT_RESULTS_DIR = PROJECT_ROOT / "experiments" / "results"

SCENARIO_SIZES = (10, 15, 20, 30, 50, 100, 200)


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
    if fa_runs < 1:
        raise ValueError(f"fa_runs must be >= 1, got {fa_runs}")

    if firefly_config is None:
        firefly_config = FireflyConfig()

    records: list[dict[str, float | int | str | bool]] = []

    for prob in problems:
        astar_res = solve_astar(
            problem=prob,
            time_limit_sec=astar_time_limit_sec,
            max_expanded_nodes=astar_max_expanded_nodes,
        )
        records.append(
            {
                "problem_name": prob.name,
                "num_items": prob.num_items,
                "capacity": prob.capacity,
                "algorithm": "astar",
                "run_id": 0,
                "total_value": astar_res.total_value,
                "total_weight": astar_res.total_weight,
                "is_feasible": astar_res.is_feasible,
                "execution_time_ms": astar_res.execution_time_ms,
                "status": astar_res.status,
                "expanded_nodes": int(astar_res.metrics.get("expanded_nodes", 0)),
                "generated_nodes": int(astar_res.metrics.get("generated_nodes", 0)),
                "pruned_nodes": int(astar_res.metrics.get("pruned_nodes", 0)),
                "iterations": 0,
                "final_history_value": 0.0,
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
            history = fa_res.metrics.get("convergence_history", [])
            records.append(
                {
                    "problem_name": prob.name,
                    "num_items": prob.num_items,
                    "capacity": prob.capacity,
                    "algorithm": "firefly",
                    "run_id": run_idx,
                    "total_value": fa_res.total_value,
                    "total_weight": fa_res.total_weight,
                    "is_feasible": fa_res.is_feasible,
                    "execution_time_ms": fa_res.execution_time_ms,
                    "status": fa_res.status,
                    "expanded_nodes": 0,
                    "generated_nodes": 0,
                    "pruned_nodes": 0,
                    "iterations": int(fa_res.metrics.get("iterations", 0)),
                    "final_history_value": float(history[-1]) if history else 0.0,
                }
            )

    return records


def _group_records(
    records: list[dict[str, float | int | str | bool]],
) -> dict[str, dict[str, list[dict[str, float | int | str | bool]]]]:
    grouped: dict[str, dict[str, list[dict[str, float | int | str | bool]]]] = {}
    for row in records:
        name = str(row["problem_name"])
        algo = str(row["algorithm"])
        grouped.setdefault(name, {}).setdefault(algo, []).append(row)
    return grouped


def summarize_benchmark(
    records: list[dict[str, float | int | str | bool]],
) -> list[dict[str, float | int | str | bool]]:
    summaries: list[dict[str, float | int | str | bool]] = []
    grouped = _group_records(records)
    for name, by_algo in grouped.items():
        astar_rows = by_algo.get("astar", [])
        fa_rows = by_algo.get("firefly", [])
        if not astar_rows:
            continue
        astar = astar_rows[0]
        astar_value = float(astar["total_value"])
        fa_values = [float(r["total_value"]) for r in fa_rows]
        fa_times = [float(r["execution_time_ms"]) for r in fa_rows]
        fa_best = max(fa_values) if fa_values else 0.0
        fa_mean = statistics.fmean(fa_values) if fa_values else 0.0
        fa_std = statistics.pstdev(fa_values) if len(fa_values) > 1 else 0.0
        fa_time_mean = statistics.fmean(fa_times) if fa_times else 0.0
        fa_time_std = statistics.pstdev(fa_times) if len(fa_times) > 1 else 0.0
        if astar["status"] == "optimal" and astar_value > 0.0:
            gap = (astar_value - fa_mean) / astar_value * 100.0
        else:
            gap = math.nan
        summaries.append(
            {
                "problem_name": name,
                "num_items": int(astar["num_items"]),
                "capacity": float(astar["capacity"]),
                "astar_value": astar_value,
                "astar_time_ms": float(astar["execution_time_ms"]),
                "astar_status": str(astar["status"]),
                "astar_expanded_nodes": int(astar.get("expanded_nodes", 0)),
                "fa_runs": len(fa_rows),
                "fa_best": fa_best,
                "fa_mean": fa_mean,
                "fa_std": fa_std,
                "fa_time_mean_ms": fa_time_mean,
                "fa_time_std_ms": fa_time_std,
                "optimality_gap_pct": gap if not math.isnan(gap) else -1.0,
                "gap_available": not math.isnan(gap),
            }
        )
    return summaries


def _save_plots(
    records: list[dict[str, float | int | str | bool]],
    summaries: list[dict[str, float | int | str | bool]],
    output_dir: Path,
) -> list[str]:
    paths: list[str] = []
    if not summaries:
        return paths

    by_n: dict[int, list[dict[str, float | int | str | bool]]] = {}
    for row in summaries:
        by_n.setdefault(int(row["num_items"]), []).append(row)
    sizes = sorted(by_n)
    astar_times = [statistics.fmean(float(r["astar_time_ms"]) for r in by_n[n]) for n in sizes]
    fa_times = [statistics.fmean(float(r["fa_time_mean_ms"]) for r in by_n[n]) for n in sizes]
    astar_values = [statistics.fmean(float(r["astar_value"]) for r in by_n[n]) for n in sizes]
    fa_values = [statistics.fmean(float(r["fa_mean"]) for r in by_n[n]) for n in sizes]
    gaps = []
    for n in sizes:
        usable = [float(r["optimality_gap_pct"]) for r in by_n[n] if r.get("gap_available")]
        gaps.append(statistics.fmean(usable) if usable else 0.0)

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
    """Exports benchmark records to CSV, JSON, summary tables, and comparison plots."""
    out_path = Path(output_dir)
    if not out_path.is_absolute():
        out_path = PROJECT_ROOT / out_path
    out_path.mkdir(parents=True, exist_ok=True)

    csv_path = out_path / "benchmark_records.csv"
    json_path = out_path / "benchmark_records.json"
    summary_csv = out_path / "benchmark_summary.csv"
    summary_json = out_path / "benchmark_summary.json"

    if records:
        fieldnames = list(records[0].keys())
        with csv_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(records)
    else:
        csv_path.write_text("", encoding="utf-8")

    with json_path.open("w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)

    summaries = summarize_benchmark(records)
    if summaries:
        with summary_csv.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(summaries[0].keys()))
            writer.writeheader()
            writer.writerows(summaries)
    with summary_json.open("w", encoding="utf-8") as f:
        json.dump(summaries, f, indent=2)

    plot_paths = _save_plots(records, summaries, out_path)
    result = {
        "csv_path": str(csv_path),
        "json_path": str(json_path),
        "summary_csv_path": str(summary_csv),
        "summary_json_path": str(summary_json),
    }
    if plot_paths:
        result["plot_dir"] = str(out_path)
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
