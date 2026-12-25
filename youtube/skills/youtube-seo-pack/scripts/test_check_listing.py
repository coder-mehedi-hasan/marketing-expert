#!/usr/bin/env python3
"""Tests for check_listing.py. Run: python3 -m unittest test_check_listing"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_listing as cl  # noqa: E402


def listing(title="Fix Echo in Podcast Audio (3 Free Ways)", description=None, tags="podcast echo, fix echo"):
    if description is None:
        description = (
            "Fix echo in podcast audio with three free methods. Guide: https://example.com/echo?utm_source=youtube\n\n"
            "0:00 Why your podcast echoes\n0:40 Fix 1: move the microphone\n2:10 Fix 2: noise gate\n4:00 Fix 3: one setting\n\n"
            "#podcast #audio"
        )
    return f"# Listing\n\n## Title\n{title}\n\nAlternatives:\n- Other\n\n## Description\n```\n{description}\n```\n\n## Tags\n{tags}\n"


def status(result, check):
    return next((c["status"] for c in result["checks"] if c["check"] == check), None)


class ParsingTests(unittest.TestCase):
    def test_sections_title_and_fence(self):
        r = cl.check_listing(listing())
        self.assertEqual(r["title"], "Fix Echo in Podcast Audio (3 Free Ways)")
        self.assertTrue(r["description_chars"] > 100)
        self.assertEqual(r["tags"], ["podcast echo", "fix echo"])
        self.assertEqual([c["time"] for c in r["chapters"]], ["0:00", "0:40", "2:10", "4:00"])
        self.assertEqual(r["hashtags"], ["podcast", "audio"])

    def test_heading_inside_fence_is_not_a_section(self):
        text = "## Description\n```\nLine one\n## Not a heading\n0:00 A\n```\n\n## Tags\na, b\n"
        sections = cl.split_sections(text)
        self.assertIn("## Not a heading", sections["description"])
        self.assertEqual(sorted(sections), ["description", "tags"])

    def test_tag_length_counts_like_the_api(self):
        self.assertEqual(cl.tags_total_length(["a", "b"]), 3)            # 1 + 1 + separator
        self.assertEqual(cl.tags_total_length(["two words", "b"]), 13)   # 9 + 2 for the space, + 1, + separator
        self.assertEqual(cl.tags_total_length([]), 0)

    def test_hashtags_ignore_url_fragments_and_c_sharp(self):
        r = cl.check_listing(listing(description="See https://example.com/page#section and C# tips.\n#real"))
        self.assertEqual(r["hashtags"], ["real"])


class LimitTests(unittest.TestCase):
    def test_clean_listing_passes(self):
        r = cl.check_listing(listing(), keyword="fix echo in podcast audio", duration=300, require_utm="example.com")
        self.assertEqual(r["failed"], 0, r["checks"])
        self.assertEqual(status(r, "Chapters"), "PASS")
        self.assertEqual(status(r, "Links tagged"), "PASS")

    def test_title_limits(self):
        self.assertEqual(status(cl.check_listing(listing(title="x" * 101)), "Title length"), "FAIL")
        self.assertEqual(status(cl.check_listing(listing(title="x" * 80)), "Title length"), "WARN")
        self.assertEqual(status(cl.check_listing(listing(title="A <b> title")), "Title characters"), "FAIL")
        self.assertEqual(status(cl.check_listing(listing(title="")), "Title present"), "FAIL")

    def test_description_limit(self):
        r = cl.check_listing(listing(description="x" * 5001))
        self.assertEqual(status(r, "Description length"), "FAIL")
        self.assertEqual(status(cl.check_listing(listing(description="x" * 5000)), "Description length"), "PASS")

    def test_tag_limit(self):
        self.assertEqual(status(cl.check_listing(listing(tags=", ".join(["tagword"] * 80))), "Tags"), "FAIL")

    def test_hashtag_limits(self):
        many = " ".join(f"#tag{i}" for i in range(61))
        self.assertEqual(status(cl.check_listing(listing(description=many)), "Hashtags"), "FAIL")
        some = " ".join(f"#tag{i}" for i in range(8))
        self.assertEqual(status(cl.check_listing(listing(description=some)), "Hashtags"), "WARN")


class ChapterTests(unittest.TestCase):
    def chapters(self, lines, duration=None):
        return cl.check_listing(listing(description="Intro.\n" + "\n".join(lines) + "\n#a"), duration=duration)

    def test_must_start_at_zero(self):
        r = self.chapters(["0:10 A", "1:00 B", "2:00 C"])
        self.assertEqual(status(r, "Chapters"), "FAIL")

    def test_needs_three(self):
        self.assertEqual(status(self.chapters(["0:00 A", "1:00 B"]), "Chapters"), "FAIL")

    def test_ten_second_minimum_and_order(self):
        self.assertEqual(status(self.chapters(["0:00 A", "0:05 B", "2:00 C"]), "Chapters"), "FAIL")
        self.assertEqual(status(self.chapters(["0:00 A", "2:00 B", "1:00 C"]), "Chapters"), "FAIL")

    def test_last_chapter_against_duration(self):
        lines = ["0:00 A", "1:00 B", "2:00 C"]
        self.assertEqual(status(self.chapters(lines, duration=125), "Chapters"), "FAIL")   # last is 5s long
        self.assertEqual(status(self.chapters(lines, duration=110), "Chapters"), "FAIL")   # last is past the end
        self.assertEqual(status(self.chapters(lines, duration=300), "Chapters"), "PASS")

    def test_accepts_common_formats(self):
        r = self.chapters(["00:00 - Intro", "(01:30) Middle", "1:02:00 End"])
        self.assertEqual(status(r, "Chapters"), "PASS")

    def test_no_chapters_is_a_warning(self):
        self.assertEqual(status(cl.check_listing(listing(description="No times here. #a")), "Chapters"), "WARN")


class LinkTests(unittest.TestCase):
    def test_http_and_untagged_links_warn(self):
        r = cl.check_listing(listing(description="See http://example.com/guide #a"), require_utm="example.com")
        self.assertEqual(status(r, "Links use https"), "WARN")
        self.assertEqual(status(r, "Links tagged"), "WARN")

    def test_exit_codes(self):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write(listing(title="x" * 101))
        try:
            self.assertEqual(cl.main([f.name]), 1)
            self.assertEqual(cl.main([f.name, "--duration", "abc"]), 2)
        finally:
            os.unlink(f.name)


class MarkerTests(unittest.TestCase):
    def test_notes_to_self_in_published_text_fail(self):
        r = cl.check_listing(listing(description="Fix echo. Price: [CHECK current price]\n\n#podcast"))
        self.assertEqual(status(r, "Unfinished markers"), "FAIL")
        r = cl.check_listing(listing() + "\n## Pinned comment\nGet the guide: [NEED link]\n")
        self.assertEqual(status(r, "Unfinished markers"), "FAIL")

    def test_markers_in_notes_sections_are_ignored(self):
        r = cl.check_listing(listing() + "\n## Upload settings\n- Category: Education [CHECK]\n")
        self.assertIsNone(status(r, "Unfinished markers"))
        self.assertEqual(r["failed"], 0)


if __name__ == "__main__":
    unittest.main()
