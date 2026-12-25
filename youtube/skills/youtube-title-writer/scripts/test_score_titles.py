#!/usr/bin/env python3
"""Tests for score_titles.py. Run: python3 -m unittest test_score_titles"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score_titles as st  # noqa: E402


class ReadTitlesTests(unittest.TestCase):
    def test_strips_list_markers_quotes_and_comments(self):
        text = '# heading\n1. First Title\n- Second Title\n\n"Third Title"\n**Fourth Title**\n'
        self.assertEqual(st.read_titles(text), ["First Title", "Second Title", "Third Title", "Fourth Title"])


class KeywordTests(unittest.TestCase):
    def test_positions(self):
        kw = "podcast editing"
        self.assertEqual(st.keyword_position("Podcast Editing for Beginners", kw), "front")
        self.assertEqual(st.keyword_position("How to Edit a Podcast in 20 Minutes", kw), "variant")
        self.assertEqual(st.keyword_position("A" * 45 + " podcast editing", kw), "later")
        self.assertEqual(st.keyword_position("Fix Echo in Audio (3 Free Ways)", kw), "missing")
        self.assertEqual(st.keyword_position("Anything", ""), "n/a")

    def test_scattered_when_words_are_far_apart(self):
        title = "Editing Tricks That Took Me Years of Trial and Error to Learn for a Podcast"
        self.assertEqual(st.keyword_position(title, "podcast editing"), "scattered")


class CheckTitleTests(unittest.TestCase):
    def test_clean_title_scores_full_mechanics(self):
        r = st.check_title("Podcast Editing for Beginners: Start to Finish", "podcast editing")
        self.assertEqual(r["mechanics"], 2)
        self.assertEqual(r["flags"], [])
        self.assertEqual(r["length_band"], "good")

    def test_variant_is_not_penalised(self):
        r = st.check_title("How to Edit a Podcast in 20 Minutes", "podcast editing")
        self.assertEqual(r["mechanics"], 2)
        self.assertTrue(r["has_number"])

    def test_over_limit_is_invalid(self):
        r = st.check_title("x" * 101)
        self.assertEqual(r["length_band"], "invalid")
        self.assertEqual(r["mechanics"], 0)

    def test_long_title_loses_a_point(self):
        r = st.check_title("Podcast editing " + "word " * 12)
        self.assertEqual(r["length_band"], "long")
        self.assertEqual(r["mechanics"], 1)

    def test_hype_caps_and_punctuation_are_flagged(self):
        r = st.check_title("The ULTIMATE Guide You Won't Believe!!")
        text = " ".join(r["flags"])
        self.assertIn("hype", text)
        self.assertIn("stacked punctuation", text)
        self.assertEqual(st.check_title("THIS IS ALL CAPITALS HERE")["flags"], ["all capitals"])

    def test_hype_matches_whole_words_only(self):
        self.assertEqual(st.check_title("The Secretary Problem Explained")["flags"], [])

    def test_thumbnail_repeats(self):
        r = st.check_title("Edit a Podcast in 20 Minutes", thumb_text="20 MIN EDIT")
        self.assertEqual(r["repeats_thumbnail"], ["20", "edit"])

    def test_near_duplicates_are_marked(self):
        results = st.score_titles(["Fix Podcast Echo Fast", "Fix Podcast Echo in Minutes", "Stop the Echo"])
        self.assertTrue(any("opens like #1" in f for f in results[1]["flags"]))
        self.assertFalse(any("opens like" in f for f in results[2]["flags"]))

    def test_search_led_titles_sharing_the_phrase_are_not_duplicates(self):
        titles = ["How to Descale an Espresso Machine With Citric Acid",
                  "How to Descale an Espresso Machine for the First Time",
                  "Descale an Espresso Machine With Citric Acid at Home"]
        results = st.score_titles(titles, keyword="how to descale espresso machine")
        self.assertEqual(results[1]["flags"], [])
        self.assertTrue(any("same angle as #1" in f for f in results[2]["flags"]))

    def test_word_forms_match_the_search_phrase(self):
        for title in ["Espresso Machine Descaling for Beginners", "I Descaled My Espresso Machine",
                      "Two Espresso Machines, Descaled"]:
            self.assertEqual(st.keyword_position(title, "descale espresso machine"), "variant", title)
        self.assertEqual(st.stem("running"), st.stem("run"))
        self.assertEqual(st.stem("classes"), st.stem("class"))
        self.assertNotEqual(st.stem("grinder"), st.stem("machine"))

    def test_markdown_escapes_pipes(self):
        table = st.to_markdown(st.score_titles(["A | B"]))
        self.assertIn("A \\| B", table)


if __name__ == "__main__":
    unittest.main()
