"""Core v2 differential checks against TASK 24B, never production expected sums."""
import itertools
import math
import random
import struct
import tempfile
import unittest
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

from core.dataset import load_dataset_csv, load_dataset_json
from core.evaluation import evaluate_binary_solution, evaluate_binary_solution_exact
from core.knapsack import Item, KnapsackProblem
from core.numerical import CONTRACT_VERSION, normalize_number, round_binary64
from tests.numerical_oracle_v2 import (
    INFINITY_BITS, MAX_BITS, Problem, evaluate, power2, rn64,
)
from tests.test_numerical_oracle_v2 import fixtures


def float_bits(value):
    return int.from_bytes(struct.pack(">d", value), "big")


class TestNormalizationV2(unittest.TestCase):
    def test_supported_types_normalize_to_builtin_float(self):
        for value in (1.25, 1, Decimal("1.25"), Fraction(5, 4), "  +1.25e0\t"):
            with self.subTest(value=value):
                item = Item(value, value)
                problem = KnapsackProblem([item], value)
                expected = rn64(Fraction(value.strip() if type(value) is str else value)).bits
                for actual in (item.value, item.weight, problem.capacity):
                    self.assertIs(type(actual), float)
                    self.assertEqual(float_bits(actual), expected)

    def test_integer_rounding_and_decimal_context_independence(self):
        for value in (2**53 + 1, 2**53 + 3, 10**100):
            self.assertEqual(float_bits(Item(value, 1).value), rn64(Fraction(value)).bits)
        value = Decimal("1.00000000000000011102230246251565404236316680908203125")
        with localcontext() as ctx:
            ctx.prec = 2
            self.assertEqual(float_bits(Item(value, 1).value), 0x3FF0000000000000)
            self.assertEqual(float_bits(Item(str(value), 1).value), 0x3FF0000000000000)

    def test_subclasses_and_unsupported_types_rejected(self):
        class IntSubclass(int):
            pass
        class FloatSubclass(float):
            pass
        class DecimalSubclass(Decimal):
            pass
        class FractionSubclass(Fraction):
            pass
        class StringSubclass(str):
            pass
        values = (True, False, None, [], {}, object(), IntSubclass(1), FloatSubclass(1),
                  DecimalSubclass("1"), FractionSubclass(1), StringSubclass("1"))
        for value in values:
            with self.subTest(kind=type(value).__name__):
                for constructor in (lambda: Item(value, 1), lambda: Item(1, value),
                                    lambda: KnapsackProblem([Item(1, 1)], value)):
                    with self.assertRaises(ValueError):
                        constructor()

    def test_nonfinite_and_grammar(self):
        values = (math.inf, -math.inf, math.nan, Decimal("NaN"), Decimal("sNaN"),
                  Decimal("Infinity"), "NaN", "Infinity", "", "1_0", "0x1p0",
                  "1,5", "１", " 1", "1e", ".", "+", "1e999999999999999999999999")
        for value in values:
            with self.subTest(value=str(value)):
                with self.assertRaises(ValueError):
                    normalize_number(value, "test")
        for value in ("1", "1.", ".5", "1.e+1", "\n1\r"):
            with self.subTest(valid=value):
                self.assertIs(type(normalize_number(value, "test")), float)

    def test_negative_zero_underflow_and_negative_before_rounding(self):
        for value in (-0., "-0", Decimal("-0"), Fraction(0), power2(-1075)):
            with self.subTest(value=value):
                self.assertEqual(float_bits(Item(value, 1).value), 0)
                with self.assertRaises(ValueError):
                    Item(1, value)
                with self.assertRaises(ValueError):
                    KnapsackProblem([Item(1, 1)], value)
        for value in (-1, -power2(-1076), "-1e-999", Decimal("-1e-999")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Item(value, 1)
        self.assertEqual(float_bits(Item(3 * power2(-1075), 1).value), 2)

    def test_range_midpoints_and_overflow(self):
        maximum = power2(1024) - power2(971)
        threshold = power2(1024) - power2(970)
        self.assertEqual(float_bits(Item(maximum + 1, 1).value), MAX_BITS)
        self.assertEqual(float_bits(Item(threshold - 1, 1).value), MAX_BITS)
        for value in (threshold, threshold + 1, 10**400):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Item(value, 1)
                with self.assertRaises(ValueError):
                    KnapsackProblem([Item(1, 1)], value)

    def test_rational_rounding_differential(self):
        cases = [Fraction(0), power2(-1075), power2(-1074), power2(-1022) - power2(-1075),
                 1 + power2(-53), 1 + 3 * power2(-53), 2 - power2(-53),
                 power2(1024) - power2(970)]
        rng = random.Random(2403)
        for _ in range(300):
            cases.append(Fraction(rng.randrange(1, 2**60), rng.randrange(1, 2**60)) * power2(rng.randrange(-1100, 1050)))
        for value in cases:
            with self.subTest(value=value):
                self.assertEqual(float_bits(round_binary64(value)), rn64(value).bits)


class TestExactEvaluationV2(unittest.TestCase):
    def test_all_fixture_vectors_against_independent_oracle(self):
        for oracle_problem in fixtures():
            problem = KnapsackProblem([Item(v, w) for v, w in zip(oracle_problem.values, oracle_problem.weights)], oracle_problem.capacity)
            for bits in itertools.product((0, 1), repeat=len(oracle_problem.values)):
                with self.subTest(problem=oracle_problem, bits=bits):
                    self.check_evaluation(problem, oracle_problem, bits)

    def check_evaluation(self, problem, oracle_problem, bits):
        expected_value, expected_weight, feasible = evaluate(oracle_problem, bits)
        actual = evaluate_binary_solution_exact(problem, bits)
        self.assertEqual(actual.objective_exact, expected_value)
        self.assertEqual(actual.weight_exact, expected_weight)
        self.assertEqual(actual.is_feasible, feasible)
        self.assertEqual(actual.contract_version, CONTRACT_VERSION)
        maximum = power2(1024) - power2(971)
        if expected_value > maximum:
            self.assertEqual(actual.objective_range, "out_of_range")
            self.assertIsNone(actual.total_value)
        else:
            self.assertEqual(actual.objective_range, "finite")
            self.assertEqual(float_bits(actual.total_value), rn64(expected_value).bits)
        rounded_weight = rn64(expected_weight).bits
        if rounded_weight == INFINITY_BITS:
            self.assertIsNone(actual.total_weight)
        else:
            self.assertEqual(float_bits(actual.total_weight), rounded_weight)

    def test_random_bit_pattern_differential(self):
        rng = random.Random(2404)
        for _ in range(100):
            numbers = [struct.unpack(">d", rng.randrange(1, INFINITY_BITS).to_bytes(8, "big"))[0] for _ in range(7)]
            oracle = Problem(tuple(numbers[:3]), tuple(numbers[3:6]), numbers[6])
            problem = KnapsackProblem([Item(v, w) for v, w in zip(oracle.values, oracle.weights)], oracle.capacity)
            for bits in itertools.product((0, 1), repeat=3):
                self.check_evaluation(problem, oracle, bits)

    def test_overflow_feasible_and_legacy_adapter_remains_legacy(self):
        problem = KnapsackProblem([Item(1e308, 1), Item(1e308, 1)], 2)
        result = evaluate_binary_solution_exact(problem, [1, 1])
        self.assertTrue(result.is_feasible)
        self.assertIsNone(result.total_value)
        self.assertEqual(result.objective_range, "out_of_range")
        self.assertEqual(evaluate_binary_solution(problem, [1, 1]), (math.inf, 2., True))
        problem = KnapsackProblem([Item(1e308, 1e308), Item(1e308, 1e308)], 1e308)
        result = evaluate_binary_solution_exact(problem, [1, 1])
        self.assertFalse(result.is_feasible)
        self.assertIsNone(result.total_weight)

    def test_objective_range_is_not_rounded_conversion_range(self):
        maximum = float.fromhex("0x1.fffffffffffffp+1023")
        problem = KnapsackProblem([Item(maximum, 1), Item(1, 1)], 2)
        result = evaluate_binary_solution_exact(problem, [1, 1])
        self.assertIsNone(result.total_value)
        self.assertEqual(result.objective_range, "out_of_range")
        self.assertTrue(result.is_feasible)

    def test_invalid_problem_vectors_and_empty_selection(self):
        problem = KnapsackProblem([Item(1, 1)], 1)
        for bits in (None, "1", [True], [1.], [], [2], [1, 0]):
            with self.subTest(bits=bits):
                with self.assertRaises(ValueError):
                    evaluate_binary_solution_exact(problem, bits)
        with self.assertRaises(ValueError):
            evaluate_binary_solution_exact(None, [1])
        empty = evaluate_binary_solution_exact(problem, [0])
        self.assertEqual((empty.objective_exact, empty.weight_exact, empty.total_value, empty.total_weight), (0, 0, 0., 0.))
        self.assertTrue(empty.is_feasible)


class TestDatasetNormalizationV2(unittest.TestCase):
    def test_json_and_csv_share_constructor_normalization(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            json_path = path / "input.json"
            csv_path = path / "input.csv"
            json_path.write_text('{"capacity":"2", "items":[{"value":9007199254740993,"weight":1}]}')
            csv_path.write_text("# capacity: 2\nid,value,weight\nx,9007199254740993,1\n")
            for problem in (load_dataset_json(json_path), load_dataset_csv(csv_path)):
                self.assertEqual(problem[0].value, 9007199254740992.)
                self.assertIs(type(problem[0].value), float)
                self.assertEqual(problem.capacity, 2.)
            # A negative decimal must not become accepted -0 through JSON parsing.
            json_path.write_text('{"capacity":1,"items":[{"value":-1e-999,"weight":1}]}')
            with self.assertRaises(ValueError):
                load_dataset_json(json_path)
            csv_path.write_text("# capacity: 1\nid,value,weight\nx,-1e-999,1\n")
            with self.assertRaises(ValueError):
                load_dataset_csv(csv_path)


if __name__ == "__main__":
    unittest.main()
