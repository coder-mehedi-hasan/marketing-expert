#!/usr/bin/env python3
"""Tests for script_stats.py. Run: python3 -m unittest test_script_stats"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import script_stats as ss  # noqa: E402

WORDS_75 = " ".join(["word"] * 75)     # 30 seconds at 150 wpm
WORDS_150 = " ".join(["word"] * 150)   # 60 seconds

SCRIPT = f"""# Script: Example

- Promise: something

## Beat outline
| Time | Segment | Why |
|---|---|---|
| 0:00 | Hook | reason |

## Script

## [0:00] Hook
SAY: {WORDS_75}
SHOW: Presenter to camera.

## [0:30] Step one
SAY: {WORDS_150}
SHOW: Screen recording.
SHOW: Zoom on the setting.

## [1:30] Step two
SAY: {WORDS_75}
continues on a second line with five more words.
SHOW: Result on screen.

## Assets to capture
- Screen recording

## Draft chapters
0:00 Hook
"""


class ParseTests(unittest.TestCase):
    def test_only_script_segments_are_parsed(self):
        names = [s["name"] for s in ss.parse_script(SCRIPT)]
        self.assertEqual(names, ["Hook", "Step one", "Step two"])

    def test_say_blocks_continue_across_lines(self):
        seg = ss.parse_script(SCRIPT)[2]
        self.assertEqual(ss.count_words(" ".join(seg["say"])), 75 + 9)

    def test_clock_helpers(self):
        self.assertEqual(ss.parse_clock("1:02:03"), 3723)
        self.assertEqual(ss.fmt_clock(90), "1:30")
        self.assertEqual(ss.fmt_clock(3723), "1:02:03")


class AnalyseTests(unittest.TestCase):
    def setUp(self):
        self.r = ss.analyse(SCRIPT)

    def test_timeline(self):
        starts = [s["estimated_start"] for s in self.r["segments"]]
        self.assertEqual(starts, ["0:00", "0:30", "1:30"])
        self.assertEqual(self.r["total_words"], 75 + 150 + 84)
        self.assertEqual([s["show_cues"] for s in self.r["segments"]], [1, 2, 1])

    def test_clean_script_has_no_flags_except_long_sentences(self):
        for seg in self.r["segments"]:
            self.assertFalse(any("hook runs" in f or "no SHOW" in f or "marked" in f for f in seg["flags"]))

    def test_wpm_changes_timing(self):
        slow = ss.analyse(SCRIPT, wpm=75)
        self.assertEqual(slow["segments"][1]["estimated_start"], "1:00")

    def test_long_hook_is_flagged(self):
        text = f"## [0:00] Hook\nSAY: {WORDS_150}\nSHOW: x\n"
        self.assertTrue(any("hook runs" in f for f in ss.analyse(text)["segments"][0]["flags"]))

    def test_missing_show_and_slow_visuals_are_flagged(self):
        text = f"## [0:00] A\nSAY: short opening line.\nSHOW: x\n\n## [0:05] B\nSAY: {WORDS_150}\n"
        self.assertTrue(any("no SHOW" in f for f in ss.analyse(text)["segments"][1]["flags"]))
        text = f"## [0:00] A\nSAY: short.\nSHOW: x\n\n## [0:05] B\nSAY: {WORDS_150}\nSHOW: one picture\n"
        self.assertTrue(any("per visual" in f for f in ss.analyse(text)["segments"][1]["flags"]))

    def test_wrong_time_marker_is_flagged(self):
        text = f"## [0:00] A\nSAY: {WORDS_75}\nSHOW: x\n\n## [5:00] B\nSAY: hello there.\nSHOW: x\n"
        self.assertTrue(any("marked [5:00]" in f for f in ss.analyse(text)["segments"][1]["flags"]))

    def test_long_sentence_is_listed(self):
        sentence = " ".join(["word"] * 30) + "."
        r = ss.analyse(f"## [0:00] A\nSAY: {sentence} Short one.\nSHOW: x\n")
        self.assertEqual(len(r["long_sentences"]), 1)
        self.assertEqual(r["long_sentences"][0]["words"], 30)

    def test_chapters_respect_ten_second_minimum(self):
        text = ("## [0:00] A\nSAY: one two three.\nSHOW: x\n\n"
                f"## [0:01] B\nSAY: {WORDS_75}\nSHOW: x\n\n## [0:31] C\nSAY: {WORDS_75}\nSHOW: x\n")
        r = ss.analyse(text)
        self.assertEqual(r["chapters"], ["0:00 A", "0:31 C"])
        self.assertIn("fewer than three", r["chapter_note"])

    def test_figures_count_as_spoken(self):
        self.assertEqual(ss.count_words("it takes 20 minutes"), 4)
        self.assertEqual(ss.count_words("I saved $8,400 in 14 months"), 10)   # eight thousand four hundred dollars
        self.assertEqual(ss.count_words("on $2,800 a month"), 8)              # two thousand eight hundred dollars
        self.assertEqual(ss.count_words("up 12.5% this year"), 7)             # twelve point five percent
        self.assertEqual(ss.count_words("skip to 4:10 on an mp3 at 10x"), 9)  # times and mixed tokens stay as written

    def test_markers_are_not_spoken_and_are_reported(self):
        text = ("## [0:00] Hook\nSAY: Roots need air [CHECK: source] to grow well.\nSHOW: Close-up [NEED: photo of roots].\n"
                "\n## [0:10] Step\nSAY: Water it the day before.\nSHOW: Watering can.\n")
        r = ss.analyse(text)
        self.assertEqual(r["segments"][0]["words"], 6)
        self.assertEqual(r["open_markers"], 2)
        self.assertIn("Open markers: 2", ss.to_markdown(r))
        self.assertNotIn("Open markers", ss.to_markdown(ss.analyse("## [0:00] Hook\nSAY: Hello there.\nSHOW: Face.\n")))

    def test_retime_rewrites_only_segment_headings(self):
        words = " ".join(["word"] * 150)                     # one minute at 150 words a minute
        text = ("# Script: demo\n\n## Beat outline\n| Time | Segment |\n\n## Script\n\n"
                f"## [0:00] Hook\nSAY: {words}\nSHOW: Face.\n\n"
                f"## [0:20] Step one\nSAY: {words}\nSHOW: Hands.\n\n"
                "## Step two\nSAY: Short one.\nSHOW: Pot.\n\n"
                "## Draft chapters\n0:00 Hook\n")
        out = ss.retime(text)
        self.assertIn("## [0:00] Hook\n", out)
        self.assertIn("## [1:00] Step one\n", out)
        self.assertIn("## [2:00] Step two\n", out)          # a heading with no time gets one
        self.assertIn("## Beat outline\n", out)              # other headings are left alone
        self.assertIn("## Draft chapters\n0:00 Hook\n", out)
        self.assertEqual(ss.retime(out), out)                 # running it twice changes nothing
        self.assertFalse(any("marked [" in f for s in ss.analyse(out)["segments"] for f in s["flags"]))

    def test_retime_flag_updates_the_file(self):
        import tempfile
        words = " ".join(["word"] * 75)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "script.md")
            with open(path, "w", encoding="utf-8") as f:
                f.write(f"## [0:00] Hook\nSAY: {words}\nSHOW: Face.\n\n## [3:00] Step\nSAY: {words}\nSHOW: Hands.\n")
            self.assertEqual(ss.main([path, "--retime", "--json"]), 0)
            self.assertIn("## [0:30] Step\n", open(path, encoding="utf-8").read())
        self.assertEqual(ss.main(["-", "--retime"]), 2)

    def test_empty_input(self):
        self.assertEqual(ss.analyse("no segments here")["segments"], [])
        self.assertEqual(ss.main(["/nonexistent/file.md"]), 2)


if __name__ == "__main__":
    unittest.main()
