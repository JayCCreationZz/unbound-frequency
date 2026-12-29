"""Offline release-calendar and DistroKid deadline tests."""
import datetime
import unittest

from release_calendar import (
    distrokid_deadline, events_on_day, month_weeks, reminder_digest,
    shift_month, upcoming_reminders,
)


RELEASES = [
    {"id": "r1", "title": "Static Bloom", "planned_date": "2027-01-14", "status": "mixing"},
    {"id": "r2", "title": "Velvet Hour", "planned_date": "2027-01-28", "status": "planning"},
    {"id": "r3", "title": "No Date", "planned_date": None, "status": "planning"},
]


class CalendarTests(unittest.TestCase):
    def test_deadline_uses_lead_time(self):
        self.assertEqual(distrokid_deadline("2027-01-14", 14), datetime.date(2026, 12, 31))
        self.assertIsNone(distrokid_deadline(None, 14))

    def test_month_grid_is_monday_first_six_weeks(self):
        weeks = month_weeks(2027, 1)
        self.assertEqual(len(weeks), 6)
        self.assertEqual(len(weeks[0]), 7)
        self.assertEqual(weeks[0][0].weekday(), 0)

    def test_shift_month_wraps_year(self):
        self.assertEqual(shift_month(2026, 12, 1), (2027, 1))
        self.assertEqual(shift_month(2027, 1, -1), (2026, 12))

    def test_events_include_release_and_deadline(self):
        day = datetime.date(2026, 12, 31)
        events = events_on_day(RELEASES, day, 14)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["kind"], "deadline")
        self.assertEqual(events[0]["release"]["title"], "Static Bloom")
        release_day = events_on_day(RELEASES, "2027-01-14", 14)
        self.assertEqual(release_day[0]["kind"], "release")

    def test_upcoming_reminders_cover_horizon(self):
        today = datetime.date(2026, 12, 29)
        items = upcoming_reminders(RELEASES, today=today, lead_days=14, horizon_days=10)
        kinds = {(item["kind"], item["title"]) for item in items}
        self.assertIn(("deadline", "Static Bloom"), kinds)
        digest = reminder_digest(items)
        self.assertIn("Static Bloom", digest)
        self.assertEqual(reminder_digest([]), "")


if __name__ == "__main__":
    unittest.main()
