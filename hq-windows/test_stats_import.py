"""DistroKid earnings parser and dedupe tests."""
import pathlib
import tempfile
import unittest

from stats_import import (
    filter_rows, load_export_file, new_rows_only, parse_export_text, summarise,
)

CSV = '''"Date Inserted","Reporting Date","Sale Month","Store","Artist","Title","ISRC","UPC","Quantity","Team Percentage","Source Type","Country of Sale","Songwriter Royalties Withheld (USD)","Earnings (USD)","Recoup (USD)"
"2026-12-02","2026-12-01","2026-11","Spotify","Necrostatic","Static Bloom","USAAA2600001","012345678901","1200","100","Song","US","0","1.234567890123",""
"2026-12-02","2026-12-01","2026-11","Apple Music","Necrostatic","Static Bloom","USAAA2600001","012345678901","300","100","Song","GB","0","0.80",""
"2026-12-02","2026-12-01","2026-10","Spotify","Saint Monroe","Velvet Hour","USAAA2600002","012345678902","50","100","Song","US","0","0.10",""
'''

TSV = (
    "Reporting Date\tSale Month\tStore\tArtist\tTitle\tISRC\tQuantity\tEarnings (USD)\tCountry of Sale\n"
    "2026-11-04\t2026-10\tSpotify\tNecrostatic\tStatic Bloom\tUSAAA2600001\t10\t0.02\tUS\n"
)


class StatsImportTests(unittest.TestCase):
    def test_csv_export_columns(self):
        parsed = parse_export_text(CSV, "bank.csv")
        self.assertEqual(len(parsed["rows"]), 3)
        self.assertEqual(parsed["rows"][0]["store"], "Spotify")
        self.assertEqual(parsed["rows"][0]["quantity"], 1200)
        self.assertAlmostEqual(float(parsed["rows"][0]["earnings_usd"]), 1.234567890123)
        self.assertEqual(parsed["rows"][0]["country"], "US")

    def test_tsv_legacy_export(self):
        parsed = parse_export_text(TSV, "bank.tsv")
        self.assertEqual(len(parsed["rows"]), 1)
        self.assertEqual(parsed["rows"][0]["sale_month"], "2026-10")

    def test_file_roundtrip_and_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory, "export.csv")
            path.write_text(CSV, encoding="utf-8")
            parsed = load_export_file(path)
        summary = summarise(parsed["rows"])
        self.assertEqual(summary["quantity"], 1550)
        self.assertEqual(summary["stores"][0]["name"], "Spotify")
        november = filter_rows(parsed["rows"], artist="Necrostatic", start="2026-11", end="2026-11")
        self.assertEqual(len(november), 2)

    def test_reimport_dedupes_by_hash(self):
        rows = parse_export_text(CSV)["rows"]
        fresh, dupes = new_rows_only(rows, [rows[0]["row_hash"]])
        self.assertEqual(dupes, 1)
        self.assertEqual(len(fresh), 2)
        again, dupes = new_rows_only(rows, [row["row_hash"] for row in rows])
        self.assertEqual(again, [])
        self.assertEqual(dupes, 3)

    def test_rejects_unrelated_csv(self):
        with self.assertRaises(ValueError):
            parse_export_text("name,age\nAda,1\n")


if __name__ == "__main__":
    unittest.main()
