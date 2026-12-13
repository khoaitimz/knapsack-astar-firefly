"""SolutionResult v2 schema tests; proof metadata is a claim, never trust."""
import json
import math
import unittest
from fractions import Fraction

from core.knapsack import SolutionResult
from core.numerical import CONTRACT_VERSION
from tests.numerical_oracle_v2 import power2, rn64


def legacy(**overrides):
    fields = dict(algorithm_name="firefly", selected_indices=[0], binary_vector=[1],
                  total_value=1., total_weight=1., is_feasible=True,
                  execution_time_ms=0., status="max_iter")
    fields.update(overrides)
    return SolutionResult(**fields)


def v2(**overrides):
    fields = dict(contract_version=CONTRACT_VERSION, objective_exact=Fraction(1),
                  objective_range="finite", optimality_proven=True, status="optimal",
                  termination_reason="bound_closed",
                  proof_provenance={"producer": "astar", "build": "test-build", "method": "exact-bound-closure"})
    fields.update(overrides)
    return legacy(**fields)


class TestSolutionResultV2(unittest.TestCase):
    def test_finite_rounding_and_maximum(self):
        for exact, expected in ((Fraction(0), 0.), (Fraction(1), 1.),
                                (1 + power2(-53), 1.),
                                (1 + 3 * power2(-53), float.fromhex("0x1.0000000000002p+0")),
                                (power2(-1074), float.fromhex("0x0.0000000000001p-1022")),
                                (power2(1024) - power2(971), float.fromhex("0x1.fffffffffffffp+1023"))):
            with self.subTest(exact=exact):
                result = v2(objective_exact=exact, total_value=expected)
                self.assertEqual(result.objective_exact, exact)
                self.assertEqual(rn64(exact).classification in ("zero", "normal", "subnormal"), True)

    def test_feasible_overflow_and_projection_boundary(self):
        maximum = power2(1024) - power2(971)
        for exact in (maximum + 1, 2 * Fraction(1e308)):
            with self.subTest(exact=exact):
                result = v2(objective_exact=exact, objective_range="out_of_range", total_value=None)
                self.assertTrue(result.is_feasible)
                self.assertTrue(result.optimality_proven)
                self.assertIsNone(result.total_value)

    def test_invalid_objective_and_projection(self):
        cases = (
            {"objective_exact": None}, {"objective_exact": 1}, {"objective_exact": Fraction(-1)},
            {"objective_exact": Fraction(1, 3)}, {"objective_range": "unknown"},
            {"objective_range": "out_of_range"}, {"total_value": None}, {"total_value": 2.},
            {"total_value": 1}, {"total_value": True}, {"total_value": math.inf},
            {"total_value": math.nan}, {"objective_exact": Fraction(0), "total_value": -0.},
            {"objective_exact": 2 * Fraction(1e308), "objective_range": "finite"},
            {"objective_exact": 2 * Fraction(1e308), "objective_range": "out_of_range", "total_value": math.inf},
            {"objective_exact": 2 * Fraction(1e308), "objective_range": "out_of_range", "total_value": 1.},
            {"contract_version": "v999"},
        )
        for overrides in cases:
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                v2(**overrides)

    def test_status_termination_and_proof_consistency(self):
        cases = (
            {"optimality_proven": False}, {"optimality_proven": 1},
            {"proof_provenance": None}, {"is_feasible": False},
            {"termination_reason": None}, {"termination_reason": "unknown"},
            {"termination_reason": "time_limit"}, {"status": "feasible"},
            {"termination_reason": "time_limit", "status": "time_limit"},
            {"status": "optimal", "termination_reason": "cancelled", "optimality_proven": False},
            {"status": "no_feasible_solution"},
        )
        for overrides in cases:
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                v2(**overrides)
        for reason in ("frontier_exhausted", "bound_closed"):
            self.assertTrue(v2(termination_reason=reason).optimality_proven)
        for reason, status in (("time_limit", "time_limit"), ("node_limit", "max_expanded"),
                               ("max_iterations", "max_iter"), ("cancelled", "feasible"),
                               ("resource_failure", "feasible"), ("numerical_failure", "feasible")):
            result = v2(termination_reason=reason, status=status,
                        optimality_proven=False, proof_provenance=None)
            self.assertFalse(result.optimality_proven)
            self.assertEqual(result.termination_reason, reason)

    def test_provenance_validates_structure_not_trust(self):
        for provenance in ({}, [], {"producer": "astar"},
                           {"producer": "astar", "build": " ", "method": "bound"},
                           {"producer": "astar", "build": "b", "method": 1},
                           {"producer": "astar", "build": "b", "method": "bound", "trusted": "yes"}):
            with self.subTest(provenance=provenance), self.assertRaises(ValueError):
                v2(proof_provenance=provenance)
        imported = SolutionResult.from_dict(v2().to_dict())
        self.assertTrue(imported.optimality_proven)  # preserves claim only
        self.assertFalse(hasattr(imported, "trusted"))

    def test_legacy_stays_legacy_including_historical_optimal_claim(self):
        for status in ("max_iter", "time_limit", "optimal"):
            original = legacy(status=status)
            self.assertIsNone(original.contract_version)
            self.assertFalse(original.optimality_proven)
            self.assertIsNone(original.proof_provenance)
            encoded = json.dumps(original.to_dict(), allow_nan=False)
            restored = SolutionResult.from_dict(json.loads(encoded))
            self.assertEqual(restored, original)
        old_payload = dict(algorithm_name="firefly", selected_indices=[0], binary_vector=[1],
                           total_value=1., total_weight=1., is_feasible=True,
                           execution_time_ms=0., status="max_iter")
        self.assertIsNone(SolutionResult.from_dict(old_payload).contract_version)

    def test_legacy_cannot_mix_or_auto_upgrade_metadata(self):
        for overrides in ({"objective_exact": Fraction(1)}, {"objective_range": "finite"},
                          {"optimality_proven": True}, {"termination_reason": "bound_closed"},
                          {"proof_provenance": {}}, {"contract_version": CONTRACT_VERSION},
                          {"total_value": None}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                legacy(**overrides)

    def test_exact_json_roundtrip_and_malformed_encoding(self):
        for result in (v2(), v2(objective_exact=2 * Fraction(1e308),
                               total_value=None, objective_range="out_of_range")):
            payload = json.loads(json.dumps(result.to_dict(), allow_nan=False))
            self.assertIs(type(payload["objective_exact"]["numerator"]), str)
            self.assertEqual(SolutionResult.from_dict(payload), result)
        for exact in (1, {}, {"numerator": "01", "denominator": "1"},
                      {"numerator": "1", "denominator": "0"},
                      {"numerator": "2", "denominator": "2"},
                      {"numerator": "-1", "denominator": "1"},
                      {"numerator": 1, "denominator": "1"},
                      {"numerator": "１", "denominator": "1"}):
            payload = v2().to_dict()
            payload["objective_exact"] = exact
            with self.subTest(exact=exact), self.assertRaises(ValueError):
                SolutionResult.from_dict(payload)
        with self.assertRaises(ValueError):
            SolutionResult.from_dict({"unexpected": 1})
        with self.assertRaises(ValueError):
            SolutionResult.from_dict(None)

    def test_serialization_revalidates_mutated_metadata(self):
        result = v2()
        result.total_value = 2.
        with self.assertRaises(ValueError):
            result.to_dict()


if __name__ == "__main__":
    unittest.main()
