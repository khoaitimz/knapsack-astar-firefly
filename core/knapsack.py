"""Core data models for 0/1 Knapsack Problem.

Responsible member: TV1
This module defines the foundational entities:
- Item: individual knapsack item with value, weight, and id.
- KnapsackProblem: 0/1 knapsack problem instance with items and capacity.
- SolutionResult: standard outcome contract returned by search algorithms.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from fractions import Fraction
import math

from core.numerical import normalize_number

# Valid statuses defined in INTERFACE_CONTRACT.md
VALID_SOLUTION_STATUSES = frozenset(
    {
        "optimal",
        "feasible",
        "time_limit",
        "max_iter",
        "max_expanded",
        "no_feasible_solution",
    }
)


def _validate_number(value: float, name: str, *, positive: bool = False) -> None:
    """Validate numeric fields and report invalid input consistently as ValueError."""
    try:
        valid = (
            not isinstance(value, bool)
            and math.isfinite(value)
            and (value > 0.0 if positive else value >= 0.0)
        )
    except (TypeError, ValueError, OverflowError):
        valid = False
    if not valid:
        constraint = "positive" if positive else "non-negative"
        raise ValueError(f"{name} must be a {constraint} finite number, got {value!r}")


def require_int(
    value: object,
    name: str,
    *,
    minimum: int | None = None,
    allow_none: bool = False,
) -> None:
    """Require a real int (not bool). None is allowed only when requested."""
    if allow_none and value is None:
        return
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer, got {value!r}")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}, got {value!r}")


def require_problem(problem: object) -> KnapsackProblem:
    """Require a KnapsackProblem at a public solver/evaluator boundary."""
    if not isinstance(problem, KnapsackProblem):
        raise ValueError("problem must be a KnapsackProblem instance.")
    return problem


def totals_are_reportable(total_value: float, total_weight: float) -> bool:
    """True when both aggregates can be stored on SolutionResult (finite, >= 0)."""
    try:
        return (
            not isinstance(total_value, bool)
            and not isinstance(total_weight, bool)
            and math.isfinite(total_value)
            and math.isfinite(total_weight)
            and total_value >= 0.0
            and total_weight >= 0.0
        )
    except (TypeError, ValueError, OverflowError):
        return False


@dataclass(frozen=True)
class Item:
    """Represents a discrete item for the 0/1 knapsack problem.

    Attributes:
        value: Non-negative finite float representing the item's benefit/profit.
        weight: Strictly positive finite float representing the item's weight.
        id: Optional unique identifier string. If empty, will be auto-assigned
            when added to a KnapsackProblem.
    """

    value: float
    weight: float
    id: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "weight", normalize_number(self.weight, "Item weight", positive=True))
        object.__setattr__(self, "value", normalize_number(self.value, "Item value"))
        if not isinstance(self.id, str):
            raise ValueError(f"Item id must be a string, got {self.id!r}")

    @property
    def density(self) -> float:
        """Returns the efficiency ratio value / weight as a float.

        This may overflow to inf or underflow to 0.0. Ordering and bounding
        must use ``density_ratio``, which keeps the exact rational value.
        """
        return self.value / self.weight

    @property
    def density_ratio(self) -> Fraction:
        """Exact value/weight as a rational, without float overflow."""
        return Fraction(self.value) / Fraction(self.weight)


@dataclass
class KnapsackProblem:
    """Represents an instance of the 0/1 Knapsack Problem.

    Attributes:
        items: Sequence of items available for selection.
        capacity: Strictly positive finite float representing maximum capacity.
        name: Identifier name for the instance.
    """

    items: Sequence[Item]
    capacity: float
    name: str = "knapsack_01"
    _items_tuple: tuple[Item, ...] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.items, Sequence) or len(self.items) < 1:
            raise ValueError("KnapsackProblem must contain a non-empty sequence of Items.")
        self.capacity = normalize_number(self.capacity, "Capacity", positive=True)
        if not isinstance(self.name, str):
            raise ValueError(f"Problem name must be a string, got {self.name!r}")

        # Normalize items to tuple and auto-assign missing IDs
        normalized: list[Item] = []
        for idx, item in enumerate(self.items):
            if not isinstance(item, Item):
                raise ValueError(f"Expected Item instance at index {idx}, got {type(item).__name__}")
            if item.id.strip() == "":
                normalized.append(Item(value=item.value, weight=item.weight, id=f"item_{idx}"))
            else:
                normalized.append(item)
        self._items_tuple = tuple(normalized)
        self.items = self._items_tuple

    @property
    def num_items(self) -> int:
        """Total number of items in the problem instance."""
        return len(self._items_tuple)

    @property
    def total_value(self) -> float:
        """Sum of values of all items."""
        return sum(it.value for it in self._items_tuple)

    @property
    def total_weight(self) -> float:
        """Sum of weights of all items."""
        return sum(it.weight for it in self._items_tuple)

    def __getitem__(self, index: int) -> Item:
        return self._items_tuple[index]

    def __len__(self) -> int:
        return len(self._items_tuple)


@dataclass
class SolutionResult:
    """Standardized output structure returned by all knapsack solving algorithms.

    Attributes:
        algorithm_name: Identifier name of algorithm ("astar", "firefly", etc.).
        selected_indices: 0-based indices of chosen items in the problem.
        binary_vector: 0/1 binary decision vector of length equal to problem.num_items.
        total_value: Total accumulated value of chosen items.
        total_weight: Total accumulated weight of chosen items.
        is_feasible: True if total_weight <= problem.capacity, False otherwise.
        execution_time_ms: Wall-clock execution time in milliseconds.
        status: Convergence status, must be one of:
            {"optimal", "feasible", "time_limit", "max_iter", "max_expanded", "no_feasible_solution"}
        metrics: Dictionary of algorithm-specific instrumentation metrics
            (e.g., expanded_nodes, generated_nodes, convergence_history, iterations).

    The selected indices must be unique and match the vector's set bits; their
    order is preserved. Totals and feasibility must be computed by the solver
    against its problem, which is not stored in this result.
    """

    algorithm_name: str
    selected_indices: list[int]
    binary_vector: list[int]
    total_value: float | None
    total_weight: float
    is_feasible: bool
    execution_time_ms: float
    status: str
    metrics: dict[str, float | int | list[float]] = field(default_factory=dict)
    objective_exact: Fraction | None = None
    objective_range: str | None = None
    contract_version: str | None = None
    optimality_proven: bool = False
    termination_reason: str | None = None
    proof_provenance: dict[str, str] | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.status, str) or self.status not in VALID_SOLUTION_STATUSES:
            raise ValueError(
                f"Invalid status {self.status!r}. Must be one of {sorted(VALID_SOLUTION_STATUSES)}"
            )
        self._validate_objective_metadata()
        _validate_number(self.total_weight, "total_weight")
        _validate_number(self.execution_time_ms, "execution_time_ms")

        if not isinstance(self.algorithm_name, str):
            raise ValueError("algorithm_name must be a string.")
        if not isinstance(self.is_feasible, bool):
            raise ValueError("is_feasible must be a bool.")
        if not isinstance(self.binary_vector, list) or any(
            type(bit) is not int or bit not in (0, 1) for bit in self.binary_vector
        ):
            raise ValueError("binary_vector must be a list of integers containing only 0 or 1.")
        if not isinstance(self.selected_indices, list) or any(
            type(index) is not int or not 0 <= index < len(self.binary_vector)
            for index in self.selected_indices
        ):
            raise ValueError("selected_indices must be a list of valid 0-based integer indices.")

        selected = set(self.selected_indices)
        if len(selected) != len(self.selected_indices):
            raise ValueError("selected_indices must not contain duplicates.")
        expected = {index for index, bit in enumerate(self.binary_vector) if bit == 1}
        if selected != expected:
            raise ValueError("selected_indices must match the selected items in binary_vector.")
        if not isinstance(self.metrics, dict):
            raise ValueError("metrics must be a dictionary.")

    def _validate_objective_metadata(self) -> None:
        from core.numerical import CONTRACT_VERSION, MAX_FINITE_EXACT, round_binary64

        if type(self.optimality_proven) is not bool:
            raise ValueError("optimality_proven must be a bool.")
        if self.contract_version is None:
            # Legacy status='optimal' is only a historical claim, never v2 proof.
            if (self.objective_exact is not None or self.objective_range is not None
                    or self.optimality_proven or self.termination_reason is not None
                    or self.proof_provenance is not None):
                raise ValueError("Legacy results cannot carry v2 objective/proof metadata.")
            _validate_number(self.total_value, "total_value")
            return
        if type(self.contract_version) is not str or self.contract_version != CONTRACT_VERSION:
            raise ValueError("Unsupported numerical contract version.")
        value = self.objective_exact
        if (type(value) is not Fraction or value < 0
                or value.denominator & (value.denominator - 1)):
            raise ValueError("objective_exact must be a nonnegative dyadic Fraction.")
        expected_range = "finite" if value <= MAX_FINITE_EXACT else "out_of_range"
        if type(self.objective_range) is not str or self.objective_range != expected_range:
            raise ValueError("objective_range contradicts objective_exact.")
        if expected_range == "out_of_range":
            if self.total_value is not None:
                raise ValueError("Out-of-range objective requires total_value=None.")
        elif (type(self.total_value) is not float or not math.isfinite(self.total_value)
              or self.total_value != round_binary64(value)
              or (self.total_value == 0 and math.copysign(1, self.total_value) < 0)):
            raise ValueError("total_value must be the canonical finite RN64 projection.")

        reasons = {
            "frontier_exhausted": "optimal", "bound_closed": "optimal",
            "time_limit": "time_limit", "node_limit": "max_expanded",
            "max_iterations": "max_iter", "cancelled": "feasible",
            "resource_failure": "feasible", "numerical_failure": "feasible",
        }
        if type(self.termination_reason) is not str or self.termination_reason not in reasons:
            raise ValueError("Invalid v2 termination_reason.")
        if self.status != reasons[self.termination_reason]:
            raise ValueError("status contradicts termination_reason.")
        closed = self.termination_reason in ("frontier_exhausted", "bound_closed")
        if self.optimality_proven != closed:
            raise ValueError("Proof claim must agree with frontier/bound closure.")
        if self.optimality_proven and self.is_feasible is not True:
            raise ValueError("An optimal result must be feasible.")
        provenance = self.proof_provenance
        if self.optimality_proven and provenance is None:
            raise ValueError("Proven optimality requires proof provenance.")
        if provenance is not None:
            required = {"producer", "build", "method"}
            if (type(provenance) is not dict or not required <= provenance.keys()
                    or set(provenance) - required - {"evidence_ref"}
                    or any(type(v) is not str or not v.strip() for v in provenance.values())):
                raise ValueError("Provenance requires nonempty producer/build/method strings.")
        # This validates a producer's claim, NOT trust or mathematical correctness.
        # Imported results need independent verification before reference use.

    def to_dict(self) -> dict:
        """JSON-compatible result payload; provenance does not confer trust.

        Revalidates mutable fields. Exact numerator/denominator are strings so
        consumers cannot silently round large JSON integers to binary64.
        """
        from dataclasses import asdict

        self.__post_init__()
        payload = asdict(self)
        if self.objective_exact is not None:
            payload["objective_exact"] = {
                "numerator": str(self.objective_exact.numerator),
                "denominator": str(self.objective_exact.denominator),
            }
        return payload

    @classmethod
    def from_dict(cls, payload: dict) -> SolutionResult:
        """Decode a result claim, without granting solver or independent trust."""
        if type(payload) is not dict:
            raise ValueError("Result payload must be a dictionary.")
        data = dict(payload)
        exact = data.get("objective_exact")
        if exact is not None:
            if type(exact) is not dict or set(exact) != {"numerator", "denominator"}:
                raise ValueError("Invalid exact objective encoding.")
            parts = [exact["numerator"], exact["denominator"]]
            if any(type(part) is not str or not part or not part.isascii()
                   or not part.isdigit() or (len(part) > 1 and part[0] == "0")
                   for part in parts):
                raise ValueError("Exact components must be canonical integer strings.")
            numerator, denominator = map(int, parts)
            if denominator == 0 or math.gcd(numerator, denominator) != 1:
                raise ValueError("Exact objective must be reduced with positive denominator.")
            data["objective_exact"] = Fraction(numerator, denominator)
        try:
            return cls(**data)
        except TypeError as exc:
            raise ValueError("Invalid result payload fields.") from exc
