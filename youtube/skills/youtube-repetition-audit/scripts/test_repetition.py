#!/usr/bin/env python3
"""Offline tests for repetition.py. No network and no API key.

Run:
    python3 -m unittest test_repetition -v
"""
from __future__ import annotations

import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repetition as rp  # noqa: E402

INTRO = "Welcome back to Tidy Bench, the show where we fix old hand tools without spending a fortune."
OUTRO = "If this helped, tell a friend with a rusty toolbox and I will see you next Saturday morning."
LESSON = ("Lay the plane iron flat on the stone, keep two fingers near the edge, and pull it toward you "
          "in slow even strokes until the scratches all run the same way.")


def filler(tag: str, count: int) -> str:
    """Words found nowhere else, so nothing here can match by accident."""
    return " ".join(f"{tag}{i}" for i in range(count))


def run(*argv) -> tuple:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = rp.main([str(a) for a in argv])
    return code, out.getvalue(), err.getvalue()


def video(vid: str, title: str, description: str = "") -> dict:
    return {"video_id": vid, "title": title, "url": "", "published": "", "views": None, "description": description}


def docs(**texts) -> list:
    return [{"video_id": k, "file": k + ".txt", "tokens": rp.parse_transcript(v, ".txt")} for k, v in texts.items()]


def words(tokens) -> str:
    return " ".join(t[0] for t in tokens)


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.out = os.path.join(self.dir, "run")

    def write(self, name: str, text: str, encoding: str = "utf-8") -> str:
        path = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding=encoding, newline="") as f:
            f.write(text)
        return path

    def load(self, name: str):
        return rp.load_json(os.path.join(self.out, name))


class WordTests(unittest.TestCase):
    def test_stemmer_joins_common_forms(self):
        for forms in (("mix", "mixes", "mixing", "mixed"), ("study", "studies", "studied", "studying"),
                      ("make", "making", "makes"), ("plan", "planning", "planned"), ("sell", "selling")):
            self.assertEqual(len({rp.stem(f) for f in forms}), 1, forms)

    def test_stemmer_leaves_short_and_odd_words(self):
        for w in ("bus", "string", "bass", "speed", "king"):
            self.assertEqual(rp.stem(w), w)

    def test_numbering_and_hashtags_removed(self):
        for title in ("Sharpen a chisel #23", "Sharpen a chisel Ep 12", "Sharpen a chisel (Part 3)", "Sharpen a chisel 7",
                      "Ep. 4: Sharpen a chisel", "Sharpen a chisel S02E05", "Sharpen a chisel #shorts",
                      "Lesson #3 Sharpen a chisel", "Sharpen a chisel ep12", "Sharpen a chisel | Part 2 of 5"):
            self.assertEqual(set(rp.content_words(title)), {"sharpen", "chisel"}, title)

    def test_bare_numbers_and_years_are_left_out(self):
        self.assertEqual(set(rp.content_words("5 chisel mistakes (2026) in 4K")), {"chisel", "mistak", "4k"})
        self.assertEqual(rp.content_words("Fix a chisel in 3 steps").keys(), rp.content_words("Fix a chisel: 5 steps (2026)").keys())

    def test_other_scripts_stay_whole(self):
        self.assertEqual(rp.split_words("ভিডিও মার্কেটিং"), ["ভিডিও", "মার্কেটিং"])

    def test_apostrophes(self):
        self.assertEqual(words(rp.to_tokens("Don’t 'stop' it's", None)), "dont stop its")

    def test_jaccard(self):
        self.assertEqual(rp.jaccard({"a", "b"}, {"b", "c"}), 1 / 3)
        self.assertEqual(rp.jaccard(set(), set()), 0.0)

    def test_description_cut_drops_the_split_word(self):
        self.assertEqual(rp.description_start("x" * 196 + " chisel"), "x" * 196)
        self.assertEqual(rp.description_start("short text"), "short text")


class GroupTests(unittest.TestCase):
    def test_numbered_series_not_matched_on_numbering(self):
        r = rp.group_titles([video("a", "Restoring a vise Ep 1"), video("b", "Choosing sandpaper Ep 2")])
        self.assertEqual(r["groups"], [])
        self.assertEqual(len(r["ungrouped"]), 2)

    def test_threshold_is_inclusive(self):
        videos = [video("a", "sharpen chisel oil"), video("b", "sharpen chisel water")]    # 2 of 4 words
        self.assertEqual(len(rp.group_titles(videos, 0.5)["groups"]), 1)
        self.assertEqual(rp.group_titles(videos, 0.51)["groups"], [])

    def test_single_link_chain(self):
        r = rp.group_titles([video("a", "oak table finish"), video("b", "oak table finish wax legs"),
                             video("c", "table wax legs"), video("d", "rusty saw")])
        g = r["groups"][0]
        self.assertEqual([v["video_id"] for v in g["videos"]], ["a", "b", "c"])
        self.assertEqual(g["words_in_all"], ["table"])
        self.assertEqual({(p["a"], p["b"]): p["linked"] for p in g["pairs"]},
                         {("a", "b"): True, ("b", "c"): True, ("a", "c"): False})

    def test_different_descriptions_do_not_dilute_a_title_match(self):
        r = rp.group_titles([video("a", "Sharpen a chisel", "Grinding wheels, jigs, angles, burrs, leather"),
                             video("b", "Sharpen a chisel", "Budget kitchen setup, sandpaper, glass, patience")])
        p = r["groups"][0]["pairs"][0]
        self.assertEqual((p["score"], p["title_only_score"]), (1.0, 1.0))
        self.assertLess(p["title_and_description_score"], rp.TITLE_THRESHOLD)
        self.assertFalse(p["same_series"])      # no numbering: the same title used twice

    def test_description_can_add_evidence(self):
        r = rp.group_titles([video("a", "Rescue mission", "Sharpen a rusty chisel"),
                             video("b", "Bench rescue", "Sharpen a rusty chisel")])
        p = r["groups"][0]["pairs"][0]
        self.assertGreater(p["score"], p["title_only_score"])

    def test_one_shared_word_in_three_is_a_near_miss(self):
        r = rp.group_titles([video("a", "chisel handle"), video("b", "chisel storage")])
        self.assertEqual(r["groups"], [])
        self.assertEqual(r["near_misses"][0]["score"], 0.333)

    def test_same_series(self):
        for a, b, expected in (("Coffee Chat #14", "Coffee Chat #15", True), ("Bench Day Ep 2", "Bench day, Ep 3", True),
                               ("Shop tour 1", "Shop tour 2", True), ("Coffee Chat", "Coffee Chat #2", True),
                               ("Coffee Chat #14: Grinders", "Coffee Chat #15: Kettles", False),
                               ("Best grinders 2025", "Best grinders 2026", False),
                               ("Fix a plane", "Fix a plane", False)):
            self.assertEqual(rp.same_series(a, b), expected, (a, b))

    def test_repeats_are_grouped_and_a_numbered_series_is_marked(self):
        r = rp.group_titles([
            video("a1", "How to Fix Sour Espresso in 3 Steps",
                  "Sour shots usually mean under-extraction. Here is how to fix it."),
            video("a2", "Fix Sour Espresso: 5 Tips That Work (2026)", "Under-extracted espresso tastes sour. Five fixes."),
            video("a3", "Why Your Espresso Tastes Sour", "The reason your espresso is sour and the fix."),
            video("a4", "How to Descale an Espresso Machine", "Descaling with citric acid, step by step."),
            video("a5", "Coffee Chat #14", "Weekly chat about coffee gear."),
            video("a6", "Coffee Chat #15", "Weekly chat about coffee gear."),
            video("a7", "Stop Your Milk Collapsing", "Why foam falls apart.")])
        self.assertEqual([([v["video_id"] for v in g["videos"]], g["same_series"]) for g in r["groups"]],
                         [(["a1", "a2", "a3"], False), (["a5", "a6"], True)])
        self.assertTrue(all(p["linked"] for p in r["groups"][0]["pairs"]))
        self.assertEqual([v["video_id"] for v in r["ungrouped"]], ["a4", "a7"])
        self.assertEqual([t["same_series"] for t in rp.judgment_template(r["groups"])], [False, True])

    def test_title_with_no_content_words(self):
        r = rp.group_titles([video("a", "Part 1"), video("b", "Part 2")])
        self.assertEqual(r["groups"], [])
        self.assertEqual(r["no_content_words"], ["a", "b"])


class ReadVideosTests(Folder):
    def test_channel_audit_csv(self):
        path = self.write("videos.csv", "channel,title,form,published_at,age_months,duration,views,url\r\n"
                          "Tidy Bench,Fix a plane,long,2026-03-02T09:00:00+00:00,3,8:00,1200,"
                          "https://www.youtube.com/watch?v=aaaaaaaaaaa\r\n"
                          "Rival,Fix a saw,long,,3,8:00,,https://www.youtube.com/watch?v=bbbbbbbbbbb\r\n", "utf-8-sig")
        with self.assertRaises(rp.InputProblem) as e:
            rp.read_videos(path)
        self.assertIn("--channel", str(e.exception))
        data = rp.read_videos(path, "tidy bench")
        self.assertEqual(data["other_channel_rows"], 1)
        v = data["videos"][0]
        self.assertEqual((v["video_id"], v["published"], v["views"]), ("aaaaaaaaaaa", "2026-03-02", 1200))
        with self.assertRaises(rp.InputProblem):
            rp.read_videos(path, "Nobody")

    def test_studio_export(self):
        path = self.write("Table data.csv", "Content,Video title,Video publish time,Duration,Views\n"
                          "Total,,,,900\naaaaaaaaaaa,\"Fix a plane, fast\",\"Mar 2, 2026\",480,\"1,200\"\n"
                          "bbbbbbbbbbb,Fix a saw,\"Mar 9, 2026\",480,\n")
        data = rp.read_videos(path)
        self.assertEqual([v["title"] for v in data["videos"]], ["Fix a plane, fast", "Fix a saw"])
        self.assertEqual([v["views"] for v in data["videos"]], [1200, None])
        self.assertEqual(data["set_aside"][0]["kind"], "total")

    def test_duplicates_and_unclear_rows(self):
        path = self.write("v.csv", "Video ID;Title;Views\na1;Fix a plane;5\na1;Fix a plane;5\na1;Fix a plane;9\n"
                          "a2;;3\na3;Private video;0\na4;Fix a plane;5\n")
        data = rp.read_videos(path)
        self.assertEqual([v["video_id"] for v in data["videos"]], ["a1", "a4"])
        self.assertEqual([s["kind"] for s in data["set_aside"]], ["duplicate", "duplicate", "unclear", "unclear"])

    def test_titles_only_and_utf16(self):
        data = rp.read_videos(self.write("v.csv", "TITLE\nFix a plane\nFix a saw\n", "utf-16"))
        self.assertFalse(data["has_ids"])
        self.assertEqual(data["videos"][0]["video_id"], "row-2")

    def test_url_forms(self):
        for url in ("https://youtu.be/abcdefghij_?t=3", "https://www.youtube.com/watch?a=1&v=abcdefghij_",
                    "https://youtube.com/shorts/abcdefghij_"):
            self.assertEqual(rp.video_id_from(url), "abcdefghij_")

    def test_exit_codes(self):
        one = self.write("one.csv", "id,title\na,Fix a plane\na,Fix a plane\n")
        code, _, err = run("titles", "--videos", one, "--out", self.out)
        self.assertEqual(code, 2)
        self.assertEqual(len(err.strip().splitlines()), 1)
        self.assertFalse(os.path.exists(self.out))
        for args in (("--videos", self.write("bad.csv", "a,b\n1,2\n")), ("--videos", self.write("empty.csv", "")),
                     ("--videos", os.path.join(self.dir, "missing.csv")), ("--videos", one, "--threshold", "0")):
            self.assertEqual(run("titles", *args, "--out", self.out)[0], 2, args)


class CaptionTests(unittest.TestCase):
    def test_srt(self):
        text = ("1\r\n00:00:01,000 --> 00:00:03,000\r\n<i>Hello</i> there\r\n\r\n"
                "2\r\n00:01:03,000 --> 00:01:05,000\r\n{\\an8}I own 12\r\nold saws\r\n")
        tokens = rp.parse_transcript(text, ".srt")
        self.assertEqual(words(tokens), "hello there i own 12 old saws")
        self.assertEqual(tokens[-1][2], 63.0)

    def test_vtt_header_names_notes_and_settings(self):
        text = ("WEBVTT\nKind: captions\nLanguage: en\n\nSTYLE\n::cue { color: red }\n\n"
                "intro\n00:01.000 --> 00:03.000 align:start position:0%\nHello &amp; [Music] welcome\n\n"
                "NOTE a private\nremark\n\nsecond\n00:03.000 --> 00:05.000\n<v Ana>to the shop</v>\n")
        self.assertEqual(words(rp.parse_transcript(text, ".vtt")), "hello welcome to the shop")

    def test_rolling_automatic_captions(self):
        text = ("WEBVTT\n\n"
                "00:00:00.000 --> 00:00:02.000 align:start position:0%\n \ntoday<00:00:00.500><c> we</c><c> sharpen</c>\n\n"
                "00:00:02.000 --> 00:00:02.010 align:start position:0%\ntoday we sharpen\n \n\n"
                "00:00:02.010 --> 00:00:04.000 align:start position:0%\ntoday we sharpen\na<00:00:03.000><c> chisel</c>\n\n"
                "00:00:04.000 --> 00:00:04.010 align:start position:0%\na chisel\n \n\n"
                "00:00:04.010 --> 00:00:06.000 align:start position:0%\na chisel\nslowly\n\n"
                "00:00:06.000 --> 00:00:08.000 align:start position:0%\nslowly\nand carefully\n")
        self.assertEqual(words(rp.parse_transcript(text, ".vtt")), "today we sharpen a chisel slowly and carefully")

    def test_one_shared_word_between_cues_is_kept(self):
        text = "1\n00:00:01,000 --> 00:00:02,000\nit is very\n\n2\n00:00:02,000 --> 00:00:03,000\nvery sharp now\n"
        self.assertEqual(words(rp.parse_transcript(text, ".srt")), "it is very very sharp now")

    def test_text_copied_from_the_transcript_panel(self):
        tokens = rp.parse_transcript("0:00\nhello there\n1:05 sharpen it\n[1:02:03] done\n", ".txt")
        self.assertEqual(words(tokens), "hello there sharpen it done")
        self.assertEqual([t[2] for t in tokens], [0.0, 0.0, 65.0, 65.0, 3723.0])

    def test_captions_saved_as_txt(self):
        self.assertEqual(words(rp.parse_transcript("1\n00:00:01,000 --> 00:00:02,000\nhi all\n", ".txt")), "hi all")

    def test_ids_from_filenames(self):
        self.assertEqual(rp.id_from_filename("abcdefghij_.en.vtt"), "abcdefghij_")
        self.assertEqual(rp.id_from_filename("Fix a plane [abcdefghij_].en-US.srt"), "abcdefghij_")
        self.assertEqual(rp.id_from_filename("talk.one.txt"), "talk.one")


class PassageTests(unittest.TestCase):
    def test_house_line_and_repeated_passage(self):
        r = rp.analyse_transcripts(docs(
            a=f"{INTRO} {filler('a', 80)} {LESSON} {filler('aa', 60)} {OUTRO}",
            b=f"{INTRO} {filler('b', 80)} {LESSON} {filler('bb', 60)} {OUTRO}",
            c=f"{INTRO} {filler('c', 160)} {OUTRO}",
            d=f"{INTRO} {filler('d', 160)}",
            e=filler("e", 160)))
        self.assertEqual(r["house_line_needs_videos"], 3)
        found = {(p["label"], p["video_count"], p["words"]) for p in r["passages"]}
        self.assertEqual(found, {("house line", 4, len(INTRO.split())), ("house line", 3, len(OUTRO.split())),
                                 ("repeated passage", 2, len(LESSON.split()))})
        positions = {p["words"]: {x["position"] for x in p["places"]} for p in r["passages"]}
        self.assertEqual(positions[len(INTRO.split())], {"start"})
        self.assertEqual(positions[len(OUTRO.split())], {"end"})
        self.assertEqual(positions[len(LESSON.split())], {"middle"})
        self.assertTrue(r["passages"][0]["text"].startswith("Welcome back to Tidy Bench the show"))

    def test_pair_shares(self):
        r = rp.analyse_transcripts(docs(a=f"{LESSON} {filler('a', 70)}", b=f"{LESSON} {filler('b', 20)}",
                                        c=filler("c", 50)))
        n = len(LESSON.split())
        top = r["pairs"][0]
        self.assertEqual((top["a"], top["b"]), ("a", "b"))
        self.assertEqual(top["a_percent_shared"], round(100 * n / (n + 70), 1))
        self.assertEqual(top["b_percent_shared"], round(100 * n / (n + 20), 1))
        self.assertEqual(len(r["pairs"]), 3)
        self.assertEqual(r["pairs"][-1]["a_percent_shared"], 0.0)

    def test_house_lines_left_out_of_second_share(self):
        r = rp.analyse_transcripts(docs(**{k: f"{INTRO} {filler(k, 50)}" for k in "abc"}))
        for p in r["pairs"]:
            self.assertGreater(p["a_percent_shared"], 0)
            self.assertEqual(p["a_percent_shared_without_house_lines"], 0)

    def test_teaching_right_after_a_shared_intro_is_reported_alone(self):
        r = rp.analyse_transcripts(docs(a=f"{INTRO} {LESSON} {filler('a', 30)}", b=f"{INTRO} {LESSON} {filler('b', 30)}",
                                        c=f"{INTRO} {filler('c', 30)}", d=f"{INTRO} {filler('d', 30)}"))
        self.assertEqual([(p["label"], p["words"]) for p in r["passages"]],
                         [("house line", len(INTRO.split())), ("repeated passage", len(LESSON.split()))])

    def test_shared_next_word_does_not_make_a_second_passage(self):
        r = rp.analyse_transcripts(docs(a=f"{INTRO} today we {filler('a', 30)}", b=f"{INTRO} today we {filler('b', 30)}",
                                        c=f"{INTRO} {filler('c', 30)}", d=filler("d", 40), e=filler("e", 40),
                                        f=filler("f", 40)))
        self.assertEqual([(p["label"], p["video_count"]) for p in r["passages"]], [("repeated passage", 3)])

    def test_misheard_words_do_not_split_a_house_line(self):
        texts = {}
        for n, k in enumerate("abcdef"):
            words_said = f"{INTRO} {LESSON}".split()
            if n < 3:
                words_said[14 + n * 6] = "misheard"
            texts[k] = f"{' '.join(words_said)} {filler(k, 60)}"
        r = rp.analyse_transcripts(docs(**texts), house_share=0.5)
        self.assertEqual([(p["label"], p["video_count"]) for p in r["passages"]], [("house line", 6)])
        p = r["passages"][0]
        self.assertEqual(p["words"], len(f"{INTRO} {LESSON}".split()))
        self.assertEqual(len(p["places"]), 6)
        self.assertEqual(sum(x["words_matched"] < p["words"] for x in p["places"]), 3)

    def test_neighbouring_passages_from_different_videos_stay_apart(self):
        r = rp.analyse_transcripts(docs(a=f"{filler('a', 20)} {LESSON} {OUTRO} {filler('aa', 20)}",
                                        b=f"{LESSON} {filler('b', 50)}", c=f"{filler('c', 50)} {OUTRO}"))
        self.assertEqual([(p["words"], p["video_count"]) for p in r["passages"]],
                         [(len(LESSON.split()), 2), (len(OUTRO.split()), 2)])

    def test_partial_repeat_is_counted_once_with_its_own_length(self):
        part = " ".join(LESSON.split()[:15])
        r = rp.analyse_transcripts(docs(a=f"{LESSON} {filler('a', 30)}", b=f"{LESSON} {filler('b', 30)}",
                                        c=f"{part} {filler('c', 30)}", d=filler("d", 30), e=filler("e", 30),
                                        f=filler("f", 30)))
        self.assertEqual(len(r["passages"]), 1)
        self.assertEqual([x["words_matched"] for x in r["passages"][0]["places"]],
                         [len(LESSON.split()), len(LESSON.split()), 15])

    def test_two_transcripts_have_no_house_lines(self):
        r = rp.analyse_transcripts(docs(a=f"{INTRO} {filler('a', 30)}", b=f"{INTRO} {filler('b', 30)}"))
        self.assertEqual([p["label"] for p in r["passages"]], ["repeated passage"])

    def test_minimum_length_is_exact(self):
        eleven, twelve = filler("s", 11), filler("s", 12)
        for shared, count in ((eleven, 0), (twelve, 1)):
            r = rp.analyse_transcripts(docs(a=f"{shared} {filler('a', 20)}", b=f"{filler('b', 20)} {shared}"))
            self.assertEqual(len(r["passages"]), count)

    def test_case_and_punctuation_do_not_matter(self):
        r = rp.analyse_transcripts(docs(a=LESSON, b=LESSON.upper().replace(",", "").replace(".", "")))
        self.assertEqual(r["passages"][0]["words"], len(LESSON.split()))
        self.assertEqual(r["pairs"][0]["b_percent_shared"], 100.0)

    def test_repeat_inside_one_video_only_is_not_a_passage(self):
        r = rp.analyse_transcripts(docs(a=f"{LESSON} {filler('a', 9)} {LESSON}", b=filler("b", 40)))
        self.assertEqual(r["passages"], [])

    def test_stuck_caption_word_is_ignored(self):
        r = rp.analyse_transcripts(docs(a="you " * 400, b="you " * 400))
        self.assertEqual(r["passages"], [])

    def test_match_after_a_stuck_word_is_still_found(self):
        text = "you " * 20 + LESSON
        r = rp.analyse_transcripts(docs(a=text + " " + filler("a", 9), b=text + " " + filler("b", 9)))
        self.assertTrue(any(LESSON.split()[-1].strip(".") in p["text"] for p in r["passages"]))


class TranscriptFolderTests(Folder):
    def test_map_skips_and_exit_code(self):
        self.write("t/first take.txt", f"{LESSON} {filler('a', 10)}")
        self.write("t/v2.en.txt", f"{LESSON} {filler('b', 10)}")
        self.write("t/v2.srt", f"1\n00:00:01,000 --> 00:00:02,000\n{LESSON}\n")
        self.write("t/short.txt", "hello")
        self.write("t/notes.docx", "x")
        self.write("t/binary.txt", "\x00\x01")
        path = self.write("map.csv", "Filename,Video ID\nfirst take.txt,https://youtu.be/abcdefghij_\ngone.txt,v9\n")
        code, out, _ = run("transcripts", "--dir", os.path.join(self.dir, "t"), "--map", path, "--out", self.out)
        self.assertEqual(code, 0)
        data = self.load("03_transcript_overlap.json")
        self.assertEqual([t["video_id"] for t in data["transcripts"]], ["abcdefghij_", "v2"])
        self.assertEqual({s["file"] for s in data["files_set_aside"]}, {"v2.srt", "short.txt", "notes.docx", "binary.txt"})
        self.assertEqual(data["map_files_missing"], ["gone.txt"])
        self.assertIn("gone.txt", out)

    def test_too_few_readable(self):
        self.write("t/a.txt", LESSON)
        code, _, err = run("transcripts", "--dir", os.path.join(self.dir, "t"), "--out", self.out)
        self.assertEqual(code, 2)
        self.assertIn("at least two", err)
        self.assertEqual(run("transcripts", "--dir", os.path.join(self.dir, "none"), "--out", self.out)[0], 2)

    def test_bad_options(self):
        for extra in (("--min-words", "2"), ("--house-share", "1.5")):
            self.assertEqual(run("transcripts", "--dir", self.dir, "--out", self.out, *extra)[0], 2)

    def test_map_without_header(self):
        self.assertEqual(rp.read_map(self.write("m.csv", "a.txt,v1\nb.txt,v2\n")), {"a.txt": "v1", "b.txt": "v2"})


class FullRunTests(Folder):
    def setUp(self):
        super().setUp()
        self.videos = self.write("videos.csv", "Video ID,Title,Published,Views\n"
                                 "v1,Sharpen a plane iron at home,2026-01-03,1500\n"
                                 "v2,Sharpening a plane iron at home #2,2026-05-09,700\n"
                                 "v3,Restore a rusty | seized vise,2026-06-01,\n"
                                 "v4,Buying old saws,2026-07-01,90\n"
                                 "v4,Buying old saws,2026-07-01,90\n")
        body = {"v1": LESSON, "v2": LESSON, "v3": "", "v4": ""}
        for k, extra in body.items():
            self.write(f"t/{k}.txt", f"{INTRO} {filler(k + 'x', 40)} {extra} {filler(k + 'y', 40)}")

    def test_every_file_and_the_counts(self):
        self.assertEqual(run("titles", "--videos", self.videos, "--out", self.out)[0], 0)
        rows = self.load("02_judgments.template.json")
        self.assertEqual([r["video_ids"] for r in rows], [["v1", "v2"]])
        self.assertIsNone(rows[0]["same_promise"])
        self.assertIn("not judged yet", run("summary", "--out", self.out)[1])

        rows[0].update(same_promise=True, viewer_question="How do I sharpen a plane iron?")
        rp.save_json(os.path.join(self.out, "02_judgments.json"), rows)
        self.assertEqual(run("transcripts", "--dir", os.path.join(self.dir, "t"), "--out", self.out)[0], 0)
        code, out, _ = run("summary", "--out", self.out)
        self.assertEqual(code, 0)
        self.assertEqual(sorted(os.listdir(self.out)), ["01_title_groups.json", "02_judgments.json",
                         "02_judgments.template.json", "03_transcript_overlap.json", "04_summary.md", "passages.csv"])
        for line in ("| Videos reviewed by title | 4 |", "| Duplicate rows dropped | 1 |",
                     "| Groups confirmed as the same promise | 1 |", "| Transcripts read | 4 |", "| House lines | 1 |",
                     "| House lines found in the middle of a video | 0 |", "| Repeated passages | 1 |",
                     "Of these, 1 share at least one passage.", "How do I sharpen a plane iron?", "1,500 views"):
            self.assertIn(line, out)
        self.assertIn("rusty \\| seized", out)
        with open(os.path.join(self.out, "passages.csv"), encoding="utf-8-sig", newline="") as f:
            table = list(csv.DictReader(f))
        self.assertEqual(len(table), 6)     # the intro in four videos, the lesson in two
        self.assertEqual(table[0]["title"], "Sharpen a plane iron at home")

    def test_transcripts_alone(self):
        run("transcripts", "--dir", os.path.join(self.dir, "t"), "--out", self.out)
        code, out, _ = run("summary", "--out", self.out)
        self.assertEqual(code, 0)
        self.assertIn("titles step not run", out)

    def test_nothing_to_summarise(self):
        self.assertEqual(run("summary", "--out", self.out)[0], 2)

    def test_broken_judgments(self):
        run("titles", "--videos", self.videos, "--out", self.out)
        for text in ("{not json", '{"group": "G1"}'):
            self.write("run/02_judgments.json", text)
            code, _, err = run("summary", "--out", self.out)
            self.assertEqual((code, len(err.strip().splitlines())), (2, 1))


class JudgmentTests(unittest.TestCase):
    def setUp(self):
        self.groups = rp.group_titles([video("a", "oak table finish"), video("b", "oak table finish wax legs"),
                                       video("c", "table wax legs"), video("d", "rusty saw"),
                                       video("e", "clean corroded blades")])

    def judge(self, *rows):
        return rp.read_judgments(self.groups, list(rows))

    def test_leave_out_and_text_answers(self):
        r = self.judge({"group": "G1", "video_ids": ["a", "b", "c"], "same_promise": "yes", "leave_out": ["c"]})
        self.assertEqual(r["confirmed"][0]["video_ids"], ["a", "b"])
        self.assertEqual(r["waiting"], [])

    def test_leaving_out_too_many(self):
        r = self.judge({"group": "G1", "video_ids": ["a", "b", "c"], "same_promise": True, "leave_out": ["b", "c"]})
        self.assertEqual((r["confirmed"], r["waiting"], len(r["problems"])), ([], ["G1"], 1))

    def test_unfilled_rejected_and_stale_rows(self):
        base = {"group": "G1", "video_ids": ["a", "b", "c"]}
        self.assertEqual(self.judge(dict(base, same_promise=None))["waiting"], ["G1"])
        self.assertEqual(len(self.judge(dict(base, same_promise=False))["rejected"]), 1)
        stale = self.judge(dict(base, video_ids=["a", "d"], same_promise=True))
        self.assertEqual((stale["confirmed"], len(stale["problems"])), ([], 1))

    def test_group_added_by_the_reviewer(self):
        r = self.judge({"group": "added-1", "video_ids": ["d", "e"], "same_promise": True},
                       {"group": "added-2", "video_ids": ["d", "zz"], "same_promise": True},
                       {"group": "G9", "video_ids": ["d", "e"], "same_promise": True})
        self.assertEqual([c["group"] for c in r["confirmed"]], ["added-1"])
        self.assertEqual(len(r["problems"]), 2)


if __name__ == "__main__":
    unittest.main()
