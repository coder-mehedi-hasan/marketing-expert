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

    def test_average_view_duration_needs_the_length(self):
        pts = [(0.0, 100.0), (0.5, 50.0), (1.0, 50.0)]          # average viewed: 62.5%
        with_length = ar.analyse(pts, 600)
        self.assertEqual(with_length["key_numbers"]["average_view_duration"], "6:15")
        self.assertIn("Average view duration (approx.) | 6:15", ar.to_markdown(with_length))
        without = ar.analyse(pts, None)
        self.assertIsNone(without["key_numbers"]["average_view_duration"])
        self.assertNotIn("Average view duration", ar.to_markdown(without))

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


class SectionTests(unittest.TestCase):
    # Steady 1 point a minute, except 2:00 to 4:00 which slides at 4 points a minute:
    # too gentle and too long to be a sharp drop, but the biggest loss in the video.
    SLIDE = "time,percent\n" + "\n".join(
        f"{m}:{s:02d},{y}" for m, s, y in [
            (0, 0, 100), (0, 30, 70), (1, 0, 69.5), (1, 30, 69), (2, 0, 68.5), (2, 30, 66.5), (3, 0, 64.5),
            (3, 30, 62.5), (4, 0, 60.5), (4, 30, 60), (5, 0, 59.5), (5, 30, 59), (6, 0, 58.5), (6, 30, 58),
            (7, 0, 57.5), (7, 30, 57), (8, 0, 56.5), (8, 30, 56), (9, 0, 55.5), (9, 30, 55), (10, 0, 54.5),
        ]) + "\n"

    def test_default_is_ten_equal_parts(self):
        r = ar.run(TYPED, duration=600)
        self.assertEqual(r["section_kind"], "tenths")
        self.assertEqual(len(r["sections"]), 10)
        self.assertEqual(r["sections"][0]["from"], "0:00")
        self.assertEqual(r["sections"][-1]["to"], "10:00")

    def test_given_sections_show_a_long_slide_as_fast(self):
        r = ar.run(self.SLIDE, duration=600, section_starts=[30, 120, 240, 480])
        by_start = {s["from"]: s for s in r["sections"]}
        self.assertEqual(r["section_kind"], "given")
        self.assertEqual(list(by_start), ["0:00", "0:30", "2:00", "4:00", "8:00"])
        self.assertEqual(by_start["2:00"]["points_lost"], 8.0)
        self.assertEqual(by_start["2:00"]["pace"], "fast")
        self.assertEqual(by_start["4:00"]["pace"], "usual")

    def test_a_rising_section_is_labelled(self):
        r = ar.run(TYPED, duration=600, section_starts=[300, 330])
        self.assertEqual({s["from"]: s["pace"] for s in r["sections"]}["5:00"], "rise")

    def test_quarter_points_carry_clock_times(self):
        text = ar.to_markdown(ar.run(TYPED, duration=600))
        self.assertIn("25% of video (2:30)", text)
        self.assertIn("Loss by section (ten equal parts)", text)
        self.assertNotIn("(None)", ar.to_markdown(ar.run(TYPED.replace("0:", "").replace("time,percent", "position,percent"))))

    def test_parse_sections(self):
        self.assertEqual(ar.parse_sections("0:25, 1:10,2:00"), [25, 70, 120])
        for bad in ("1:10,0:25", "soon", "1:10,1:10"):
            with self.assertRaises(ValueError):
                ar.parse_sections(bad)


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
