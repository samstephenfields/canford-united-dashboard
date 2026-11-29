import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts import sync_club_matches as sync


class ClubMatchDatesTest(unittest.TestCase):
    def test_tracker_alias_and_home_venue(self):
        matches = sync.parse_matches([
            ["L03", "2026-09-19", "Parley", "Home", "0", "4", "Played"],
            ["L10", "2026-11-21", "Tisbury United FC", "Home", "2", "1", "Played"],
            ["L11"],
        ])
        self.assertEqual(matches[0], dict(date="2026-09-19", home="Canford United",
                                         away="Parley", homeScore=0, awayScore=4))
        self.assertEqual(matches[1]["away"], "Tisbury United")

    def test_correct_dates_without_changing_standings(self):
        data = json.loads(sync.DATA.read_text())
        original_standings = data["standings"]
        club = [r.copy() for r in data["results"] if sync.TEAM in (r["home"], r["away"])]
        self.assertTrue(club)
        for r in data["results"]:
            if sync.TEAM in (r["home"], r["away"]):
                r["date"] = "2026-11-24"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "season.json"
            path.write_text(json.dumps(data))
            with patch.object(sync, "DATA", path), patch.object(sync, "load_matches", return_value=club):
                sync.main()
            actual = json.loads(path.read_text())
        self.assertEqual(actual["standings"], original_standings)
        self.assertEqual([r for r in actual["results"] if sync.TEAM in (r["home"], r["away"])],
                         sorted(club, key=lambda r: (r["date"], r["home"], r["away"])))


if __name__ == "__main__":
    unittest.main()
