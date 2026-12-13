"""Independent RN64 self-tests: literal expected encodings, no production imports."""
import struct
import unittest
from fractions import Fraction

from tests.numerical_oracle_v2 import INFINITY_BITS, MAX_BITS, exact64, exact_sum, power2, rn64


class TestRN64Self(unittest.TestCase):
    def test_literal_encodings(self):
        cases = (
            (Fraction(0), 0, "zero"),
            (power2(-1074), 1, "subnormal"),
            (3 * power2(-1074), 3, "subnormal"),
            (power2(-1022) - power2(-1074), 0x000FFFFFFFFFFFFF, "subnormal"),
            (power2(-1022), 0x0010000000000000, "normal"),
            (Fraction(1), 0x3FF0000000000000, "normal"),
            (Fraction(2), 0x4000000000000000, "normal"),
            (power2(1024) - power2(971), MAX_BITS, "normal"),
        )
        for value, bits, classification in cases:
            with self.subTest(value=value):
                actual = rn64(value)
                self.assertEqual(actual.bits, bits)
                self.assertEqual(actual.classification, classification)

    def test_midpoint_even_and_odd(self):
        cases = (
            (power2(-1075), 0),
            (3 * power2(-1075), 2),
            (5 * power2(-1075), 2),
            (1 + power2(-53), 0x3FF0000000000000),
            (1 + 3 * power2(-53), 0x3FF0000000000002),
            (power2(-1022) - power2(-1075), 0x0010000000000000),
            (2 - power2(-53), 0x4000000000000000),
        )
        for value, bits in cases:
            with self.subTest(value=value):
                self.assertEqual(rn64(value).bits, bits)

    def test_both_sides_of_midpoints(self):
        cases = (
            (power2(-1075), power2(-1077), 0, 1),
            (1 + power2(-53), power2(-56), 0x3FF0000000000000, 0x3FF0000000000001),
            (2 - power2(-53), power2(-56), 0x3FFFFFFFFFFFFFFF, 0x4000000000000000),
            (power2(-1022) - power2(-1075), power2(-1077), 0x000FFFFFFFFFFFFF, 0x0010000000000000),
        )
        for midpoint, epsilon, lower, upper in cases:
            with self.subTest(midpoint=midpoint):
                self.assertEqual(rn64(midpoint - epsilon).bits, lower)
                self.assertEqual(rn64(midpoint + epsilon).bits, upper)

    def test_overflow_threshold(self):
        threshold = power2(1024) - power2(970)
        self.assertEqual(rn64(threshold - 1).bits, MAX_BITS)
        for value in (threshold, threshold + 1, power2(1024), power2(2000)):
            with self.subTest(value=value):
                self.assertEqual(rn64(value).bits, INFINITY_BITS)
                self.assertEqual(rn64(value).classification, "infinity")

    def test_exact_binary64_roundtrip_across_exponents(self):
        # Known bits are decoded, not obtained by rounding a rational with float().
        for field in range(2047):
            for mantissa in (0, 1, (1 << 51), (1 << 52) - 1):
                bits = (field << 52) | mantissa
                value = struct.unpack(">d", bits.to_bytes(8, "big"))[0]
                self.assertEqual(rn64(exact64(value)).bits, bits)

    def test_integer_sum_preserves_small_contributions(self):
        self.assertEqual(exact_sum((1e16, 1.0, 1.0)), Fraction(10000000000000002))
        self.assertEqual(exact_sum(()), Fraction(0))
        self.assertEqual(exact_sum((1e308, 1e308)), 2 * exact64(1e308))
        with self.assertRaises(ValueError):
            rn64(Fraction(-1))


if __name__ == "__main__":
    unittest.main()
