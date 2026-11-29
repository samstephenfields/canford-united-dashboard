import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from nonleague_matters import extract, extract_fixtures


class NonLeagueMattersTests(unittest.TestCase):
    def test_current_season_result_rows(self):
        html = """<html><h1>Dorset Senior League</h1>
        <h3>Results - November 2026</h3>
        <h4>Saturday 14th November 2026</h4>
        <table><tr><td>DORS</td><td>Bournemouth Sports Reserves</td>
        <td>2</td><td>4</td><td>Canford United</td><td>0</td></tr>
        <tr><td>DORS</td><td>Stars</td><td>2</td><td>1</td>
        <td>Cobham Sports Reserves</td><td>0</td></tr></table></html>"""
        rows = extract(html)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["away"], "Canford United")
        self.assertEqual(rows[0]["awayScore"], 4)
        self.assertEqual(rows[1]["home"], "Stars FC")

    def test_fixtures_with_table_date_headers(self):
        html = """<h1>Dorset Senior League</h1>
        <h3>Fixtures - December 2026</h3><table>
        <tr><td colspan="5">Saturday 12th December 2026</td></tr>
        <tr><td>DORS</td><td>Bournemouth Reserves</td><td><img alt="v"></td><td>Canford United</td><td>14:00</td></tr>
        <tr><td colspan="5">Saturday 19th December 2026</td></tr>
        <tr><td>DORS</td><td>Canford United</td><td>V</td><td>Stars</td><td>14:00</td></tr>
        </table>"""
        rows = extract_fixtures(html)
        self.assertEqual(rows, [
            {"fixtureDateTime": "2026-12-12T14:00:00", "homeTeam": "Bournemouth Poppies Reserves", "awayTeam": "Canford United"},
            {"fixtureDateTime": "2026-12-19T14:00:00", "homeTeam": "Canford United", "awayTeam": "Stars FC"},
        ])

    def test_results_dates_follow_table_headers(self):
        html = """<h1>Dorset Senior League</h1><h3>Results - November 2026</h3><table>
        <tr><td colspan="6">Saturday 7th November 2026</td></tr>
        <tr><td>DORS</td><td>Canford United</td><td>0</td><td>0</td><td>Westland Sports Reserves</td><td>0</td></tr>
        <tr><td colspan="6">Saturday 14th November 2026</td></tr>
        <tr><td>DORS</td><td>Bournemouth Sports Reserves</td><td>2</td><td>4</td><td>Canford United</td><td>0</td></tr>
        </table>"""
        self.assertEqual([r["date"] for r in extract(html)], ["2026-11-07", "2026-11-14"])

    def test_empty_page_rejected(self):
        with self.assertRaises(ValueError):
            extract("<html><h1>Dorset Senior League</h1></html>")


if __name__ == "__main__":
    unittest.main()
