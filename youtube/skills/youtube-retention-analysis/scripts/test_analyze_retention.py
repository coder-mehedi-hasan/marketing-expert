#!/usr/bin/env python3
"""Tests for analyze_retention.py. Run: python3 -m unittest test_analyze_retention"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze_retention as ar  # noqa: E402

# A 10-minute video: steep opening, a cliff at 3:00, a replayed moment at 5:30, an early end drop.
TYPED = """time,percent
0:00,100
0:15,74
0:30,62
1:00,58
2:00,55
3:00,53
3:30,41
4:00,40
5:00,39
5:30,43
6:00,38
7:00,36
8:00,34
9:00,33
9:30,24
10:00,18
"""


class ReadTests(unittest.TestCase):
    def test_typed_clock_points(self):
        r = ar.run(TYPED, duration=600)
        k = r["key_numbers"]
        self.assertEqual(k["start"], 100.0)
        self.assertEqual(k["intro"], 62.0)
        self.assertEqual(k["end"], 18.0)
        self.assertEqual(r["intro_point"], "0:30")
        self.assertEqual(r["intro_points_lost"], 38.0)

    def test_duration_defaults_to_last_point(self):
        self.assertEqual(ar.run(TYPED)["duration"], "10:00")

    def test_no_header_two_columns_of_seconds(self):
        r = ar.run("0,100\n30,60\n60,50\n120,40\n", duration=120)
        self.assertEqual(r["key_numbers"]["intro"], 60.0)

    def test_export_style_percent_position_and_ratio_values(self):
        rows = ['"Video position (%)","Absolute audience retention (%)","Relative audience retention"']
        rows += [f"{i},{100 - i * 0.5:.2f},0.5" for i in range(0, 101, 5)]
        r = ar.run("\n".join(rows))
        self.assertIsNone(r["duration"])
        self.assertEqual(r["intro_point"], "5%")
        self.assertEqual(r["key_numbers"]["q50"], 75.0)
        self.assertEqual(r["key_numbers"]["end"], 50.0)

        api = ["elapsedVideoTimeRatio,audienceWatchRatio"] + [f"{i / 100:.2f},{1 - i / 200:.3f}" for i in range(0, 101, 5)]
        r2 = ar.run("\n".join(api), duration=200)
        self.assertEqual(r2["key_numbers"]["q50"], 75.0)
        self.assertEqual(r2["intro_point"], "0:30")

    def test_prefers_absolute_over_relative_column(self):
        text = "Position,Relative retention,Absolute retention\n0,0.9,100\n50,0.8,60\n100,0.7,30\n"
        self.assertEqual(ar.run(text)["key_numbers"]["start"], 100.0)

    def test_percent_signs_semicolons_and_bom(self):
        text = "\ufefftime;percent\n0:00;100%\n0:30;70%\n1:00;60%\n2:00;50%\n"
        self.assertEqual(ar.run(text, duration=120)["key_numbers"]["intro"], 70.0)

    def test_too_few_points(self):
        with self.assertRaises(ValueError):
            ar.run("time,percent\n0:00,100\n0:30,60\n")
        with self.assertRaises(ValueError):
            ar.run("")


class FindingsTests(unittest.TestCase):
    def setUp(self):
        self.r = ar.run(TYPED, duration=600)

    def test_biggest_drops_found_and_ordered(self):
        drops = self.r["drops"]
        self.assertEqual((drops[0]["from"], drops[0]["to"], drops[0]["points_lost"]), ("9:00", "10:00", 15.0))
        self.assertTrue(drops[0]["final_drop"])
        self.assertEqual((drops[1]["from"], drops[1]["to"], drops[1]["points_lost"]), ("3:00", "3:30", 12.0))
        self.assertFalse(drops[1]["final_drop"])
        self.assertEqual(self.r["final_drop_starts"], "9:00")

    def test_rise_found(self):
        self.assertEqual(self.r["rises"][0], {"from": "5:00", "peak": "5:30", "points_gained": 4.0})

    def test_steady_stretch(self):
        s = self.r["steady_stretch"]
        self.assertEqual((s["from"], s["to"]), ("4:00", "5:00"))

    def test_average_viewed_matches_trapezoid(self):
        self.assertAlmostEqual(self.r["key_numbers"]["average_viewed"], 43.4, places=1)

    def test_even_decline_has_no_cliffs(self):
        text = "time,percent\n" + "\n".join(f"{i}:00,{80 - i * 4}" for i in range(0, 11))
        r = ar.run(text, duration=600)
        self.assertEqual(r["drops"], [])
        self.assertEqual(r["rises"], [])
        self.assertEqual(r["early_drop"], "small")

    def test_early_drop_labels(self):
        big = ar.run("0:00,100\n0:30,55\n1:00,50\n2:00,45\n", duration=120)
        self.assertEqual(big["early_drop"], "large")
        mid = ar.run("0:00,100\n0:30,70\n1:00,65\n2:00,60\n", duration=120)
        self.assertEqual(mid["early_drop"], "moderate")

    def test_markdown_renders(self):
        text = ar.to_markdown(self.r)
        self.assertIn("Final drop begins at 9:00", text)
        self.assertIn("| 0:30 | 62.0% |", text)


class CliTests(unittest.TestCase):
    def test_bad_inputs_exit_2(self):
        self.assertEqual(ar.main(["/nonexistent.csv"]), 2)
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
            f.write(TYPED)
        try:
            self.assertEqual(ar.main([f.name, "--duration", "ten minutes"]), 2)
            self.assertEqual(ar.main([f.name, "--duration", "10:00", "--json"]), 0)
        finally:
            os.unlink(f.name)


if __name__ == "__main__":
    unittest.main()
