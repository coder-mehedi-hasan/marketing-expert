"""Tests for postsexport.py. Offline. Every file is built here, for an invented shop."""
from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
import zipfile
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import postsexport as pe  # noqa: E402

NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'


def workbook(sheets: dict, shared=(), flag="", head="") -> bytes:
    """An XLSX file. `sheets` maps a name to its rows of ready made cell tags."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        names = "".join(f'<sheet name="{n}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(sheets, 1))
        z.writestr("xl/workbook.xml", f"{head}<workbook {NS}>{flag}<sheets>{names}</sheets></workbook>")
        rels = "".join(f'<Relationship Id="rId{i}" Type="t" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1))
        z.writestr("xl/_rels/workbook.xml.rels", f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rels}</Relationships>')
        z.writestr("xl/sharedStrings.xml", f"<sst {NS}>" + "".join(f"<si><t>{s}</t></si>" for s in shared) + "</sst>")
        for i, rows in enumerate(sheets.values(), 1):
            body = "".join(f'<row r="{r}">{cells}</row>' for r, cells in enumerate(rows, 1))
            z.writestr(f"xl/worksheets/sheet{i}.xml", f"<worksheet {NS}><sheetData>{body}</sheetData></worksheet>")
    return out.getvalue()


def shared(ref, n):
    return f'<c r="{ref}" t="s"><v>{n}</v></c>'


def inline(ref, text):
    return f'<c r="{ref}" t="inlineStr"><is><t>{text}</t></is></c>'


def number(ref, n):
    return f'<c r="{ref}"><v>{n}</v></c>'


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name

    def put(self, content, name="posts.csv", encoding="utf-8") -> str:
        path = os.path.join(self.dir, name)
        with open(path, "wb") as f:
            f.write(content if isinstance(content, bytes) else content.encode(encoding))
        return path

    def read(self, content, name="posts.csv", platform="x", encoding="utf-8", **more):
        return pe.read_posts(self.put(content, name, encoding), platform, more.pop("chosen", {}), more.pop("order", None), more.pop("sheet", None))

    def refused(self, content, *words, **more) -> str:
        with self.assertRaises(pe.InputProblem) as caught:
            self.read(content, **more)
        for word in words:
            self.assertIn(word, str(caught.exception))
        return str(caught.exception)


class DateTest(Folder):
    def test_forms(self):
        for text, day, time in (
                ("2026-12-24", (2026, 12, 24), ""), ("2026-12-24 19:05", (2026, 12, 24), "19:05"), ("2026-12-24T19:05:33Z", (2026, 12, 24), "19:05"),
                ("2026-12-24T19:05:33+02:00", (2026, 12, 24), "19:05"), ("Mon, Aug 17, 2026 07:15", (2026, 8, 17), "07:15"),
                ("17 August 2026", (2026, 8, 17), ""), ("Aug 17, 2026 7:15 PM", (2026, 8, 17), "19:15"), ("Aug 17, 2026 12:05 AM", (2026, 8, 17), "00:05")):
            with self.subTest(text):
                found = pe.split_date(text)
                self.assertEqual((found["day"], found["time"]), (date(*day), time))

    def test_numbers_leave_the_order_open(self):
        for text in ("03/04/2026", "03.04.2026 10:00", "3-4-2026"):
            self.assertIn("pair", pe.split_date(text))

    def test_no_date(self):
        for text in ("", "Total", "2026-13-40", "hello 5", None):
            self.assertIsNone(pe.split_date(text))

    def test_one_value_settles_the_order(self):
        rows = self.read("Date,Likes\n03/04/2026,1\n25/04/2026,2\n")["rows"]
        self.assertEqual([r["date"] for r in rows], ["2026-04-03", "2026-04-25"])
        rows = self.read("Date,Likes\n03/04/2026,1\n04/25/2026,2\n")["rows"]
        self.assertEqual([r["date"] for r in rows], ["2026-03-04", "2026-04-25"])

    def test_open_order_stops_and_the_option_settles_it(self):
        text = "Date,Likes\n03/04/2026,1\n05/06/2026,2\n"
        self.refused(text, "--date-order")
        self.assertEqual(self.read(text, order="dmy")["rows"][0]["date"], "2026-04-03")
        self.assertEqual(self.read(text, order="mdy")["rows"][0]["date"], "2026-03-04")

    def test_both_orders_in_one_file_stop(self):
        self.refused("Date,Likes\n25/04/2026,1\n04/25/2026,2\n", "day", "month")

    def test_the_same_number_twice_needs_no_order(self):
        self.assertEqual(self.read("Date,Likes\n04/04/2026,1\n")["rows"][0]["date"], "2026-04-04")

    def test_excel_day_counts(self):
        self.assertEqual(pe.excel_date(46380, False)["day"], date(2026, 12, 24))
        self.assertEqual(pe.excel_date(46380.75, False)["time"], "18:00")
        self.assertEqual(pe.excel_date(46380 - 1462, True)["day"], date(2026, 12, 24))


class CountTest(unittest.TestCase):
    def test_forms(self):
        for text, value in (("12", 12), ("1,234", 1234), ("1 234", 1234), ("1.2K", 1200), ("3.4M", 3400000), ("0", 0)):
            with self.subTest(text):
                self.assertEqual(pe.parse_count(text), value)

    def test_unknown_is_never_zero(self):
        for text in ("", "-", "\u2013", "\u2014", "n/a", "N/A", None, "soon"):
            with self.subTest(text):
                self.assertIsNone(pe.parse_count(text))


class TextFileTest(Folder):
    def test_encodings_and_separators(self):
        text = "Date{0}Post text{0}Likes\n2026-12-01{0}Caf\u00e9 cr\u00e8me{0}7\n"
        for encoding in ("utf-8", "utf-8-sig", "utf-16", "cp1252"):
            for separator in ",;\t":
                with self.subTest(encoding=encoding, separator=separator):
                    row = self.read(text.format(separator), encoding=encoding)["rows"][0]
                    self.assertEqual((row["text"], row["likes"]), ("Caf\u00e9 cr\u00e8me", 7))

    def test_header_after_notes(self):
        found = self.read("Report of the page\n\nMade by hand,,\nDate,Post text,Likes\n2026-12-01,Hello,3\n")
        self.assertEqual((found["header_row"], len(found["rows"])), (4, 1))

    def test_no_header(self):
        self.refused("a,b\n1,2\n", "header")

    def test_two_headers_for_one_field(self):
        found = self.read("Date,Reactions,Likes\n2026-12-01,9,7\n")
        used = next(c for c in found["columns"] if c["field"] == "likes")
        self.assertEqual(len(used["not_used"]), 1)
        self.assertEqual(found["rows"][0]["likes"], {"Likes": 7, "Reactions": 9}[used["header"]])

    def test_a_rate_is_never_a_count(self):
        found = self.read("Date,Likes,Engagement rate,Click through rate (CTR),Impressions %\n2026-12-01,7,4,2,3\n")
        row = found["rows"][0]
        self.assertEqual([row["engagements"], row["clicks"], row["impressions"]], [None, None, None])
        self.assertEqual(len(found["ignored"]), 3)

    def test_map(self):
        text = "When,Wrote,Hearts\n2026-12-01,Hello,3\n"
        row = self.read(text, chosen={"date": "When", "text": "Wrote", "likes": "Hearts"})["rows"][0]
        self.assertEqual((row["date"], row["text"], row["likes"]), ("2026-12-01", "Hello", 3))
        self.refused("Date,Likes\n2026-12-01,1\n", "--map", "Likes", chosen={"likes": "Hearts"})
        with self.assertRaises(pe.InputProblem):
            pe.check_map({"hearts": "Likes"})

    def test_rows_without_a_date_are_counted(self):
        found = self.read("Date,Likes\n2026-12-01,1\nTotal,1\n")
        self.assertEqual((len(found["rows"]), found["rows_without_date"]), (1, 1))

    def test_doubles(self):
        one = self.read("Date,Post text,Likes,Post id\n2026-12-01 09:00,Same,1,111\n2026-12-01 09:00,Same,1,111\n2026-12-01 09:00,Other,1,112\n")
        posts, doubles = pe.merge_posts([one, one])
        self.assertEqual((len(posts), doubles), (2, 4))

    def test_no_text_is_no_double(self):
        one = self.read("Date,Likes\n2026-12-01,1\n2026-12-01,1\n")
        self.assertEqual(pe.merge_posts([one])[1], 0)

    def test_network_column_and_missing_name(self):
        rows = self.read("Date,Network,Likes\n2026-12-01,Twitter,1\n2026-12-02,LinkedIn,1\n", platform=None)["rows"]
        self.assertEqual([r["platform"] for r in rows], ["x", "linkedin"])
        self.refused("Date,Likes\n2026-12-01,1\n", "network", platform=None)
        self.refused("Date,Network,Likes\n2026-12-01,LinkedIn,1\n", "linkedin", platform="x")

    def test_formats(self):
        for text, fmt in (("IG carousel", "carousel"), ("IG reel", "short_video"), ("Photo", "image"), ("", None)):
            self.assertEqual(pe.format_name(text), fmt)

    def test_empty_missing_and_foreign_files(self):
        self.refused("", "empty")
        self.refused("Date,Likes\n", "no rows")
        self.refused(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1rest", "old Excel", name="a.xls")
        self.refused("<html><table><tr><td>Date</td></tr></table></html>", "HTML", name="a.xls")
        with self.assertRaises(pe.InputProblem):
            pe.read_posts(os.path.join(self.dir, "none.csv"), "x", {}, None, None)


class WorkbookTest(Folder):
    ROWS = [shared("A1", 0) + shared("B1", 1) + shared("C1", 2), number("A2", 46380) + inline("C2", "1,204"), number("A3", 46381) + inline("B3", "Hi") + number("C3", 5)]
    WORDS = ("Date", "Post text", "Likes")

    def test_cells_keep_their_column(self):
        rows = self.read(workbook({"One": self.ROWS}, self.WORDS), "a.xlsx")["rows"]
        self.assertEqual([(r["date"], r["text"], r["likes"]) for r in rows], [("2026-12-24", "", 1204), ("2026-12-25", "Hi", 5)])

    def test_1904(self):
        rows = [self.ROWS[0], number("A2", 46380 - 1462) + number("C2", 1)]
        found = self.read(workbook({"One": rows}, self.WORDS, '<workbookPr date1904="1"/>'), "a.xlsx")
        self.assertEqual(found["rows"][0]["date"], "2026-12-24")

    def test_sheets(self):
        data = workbook({"Notes": [inline("A1", "nothing")], "Posts": self.ROWS}, self.WORDS)
        self.assertEqual(len(self.read(data, "a.xlsx", sheet="Posts")["rows"]), 2)
        self.refused(data, "Notes", "Posts", name="a.xlsx", sheet="Other")

    def test_read_by_content_not_by_name(self):
        self.assertEqual(self.read(workbook({"One": self.ROWS}, self.WORDS), "a.csv")["kind"], "xlsx")
        self.assertNotEqual(self.read("Date,Likes\n2026-12-01,1\n", "a.xls")["kind"], "xlsx")

    def test_document_type_refused(self):
        self.refused(workbook({"One": self.ROWS}, self.WORDS, head='<!DOCTYPE x [<!ENTITY a "b">]>'), "entity", name="a.xlsx")

    def test_unpacked_size_is_capped(self):
        kept, pe.MAX_BYTES = pe.MAX_BYTES, 300
        self.addCleanup(setattr, pe, "MAX_BYTES", kept)
        with self.assertRaises(pe.InputProblem):
            self.read(workbook({"One": self.ROWS}, self.WORDS), "a.xlsx")

    def test_a_zip_that_is_no_workbook(self):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            z.writestr("posts.csv", "Date,Likes")
        self.refused(out.getvalue(), "Unpack", name="a.xlsx")


if __name__ == "__main__":
    unittest.main()
