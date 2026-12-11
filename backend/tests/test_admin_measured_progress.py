"""Admin Insights shows measured improvement: real re-checks of the same role, not estimates."""
from __future__ import annotations

import importlib
import json
import os
import re
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch


BACKEND_DIR = Path(__file__).resolve().parents[1]
FRONTEND_DIR = BACKEND_DIR.parent / "frontend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

with patch.dict(
    os.environ,
    {
        "APP_ENV": "testing",
        "FLASK_SECRET_KEY": "measured-progress-tests-only-secret-key-1234567890",
    },
    clear=False,
):
    app_module = importlib.import_module("app")


def analysis(issues=(), missing=(), matched=()):
    return {
        "resume_quality": {"issues": [{"title": title, "category": title.lower()} for title in issues]},
        "job_description_analysis": {
            "missing_keywords": list(missing),
            "all_missing_keywords": list(missing),
            "all_matched_keywords": list(matched),
        },
    }


def entry(entry_id, user_id, role, score, day, parsed=None, name="Student"):
    return {
        "id": entry_id,
        "user_id": user_id,
        "user_name": name,
        "target_role": role,
        "score": score,
        "created_at": datetime(2026, 12, day, 9, 0),
        "analysis": parsed or analysis(),
    }


def newest_first(*entries):
    return sorted(entries, key=lambda item: item["created_at"], reverse=True)


class MeasuredProgressTests(unittest.TestCase):
    def test_same_role_checked_again_is_measured(self):
        result = app_module.build_measured_progress(
            newest_first(
                entry(1, 5, "Full Stack Developer", 75.6, 1),
                entry(2, 5, "Full Stack Developer", 78.0, 3),
            ),
            set(),
        )
        self.assertEqual(result["summary"]["students_evaluated"], 1)
        self.assertEqual(result["summary"]["students_rechecked"], 1)
        self.assertEqual(result["summary"]["improved"], 1)
        self.assertEqual(result["summary"]["average_change"], 2.4)
        student = result["students"][0]
        self.assertEqual((student["first_score"], student["latest_score"]), (75.6, 78.0))
        self.assertEqual(student["score_change"], 2.4)
        self.assertEqual(student["checks"], 2)
        self.assertEqual(result["change_by_id"], {2: 2.4})

    def test_different_roles_are_not_compared(self):
        result = app_module.build_measured_progress(
            newest_first(
                entry(1, 5, "Full Stack Developer", 62.0, 1),
                entry(2, 5, "Hypertext Preprocessor (PHP) Web Programmer", 68.4, 2),
            ),
            set(),
        )
        self.assertEqual(result["summary"]["students_evaluated"], 1)
        self.assertEqual(result["summary"]["students_rechecked"], 0)
        self.assertEqual(result["students"], [])
        self.assertEqual(result["change_by_id"], {})

    def test_admin_checks_are_left_out_of_the_students(self):
        result = app_module.build_measured_progress(
            newest_first(
                entry(1, 9, "Software Developer", 60.0, 1),
                entry(2, 9, "Software Developer", 90.0, 2),
                entry(3, 5, "Software Developer", 70.0, 1),
            ),
            {9},
        )
        self.assertEqual(result["summary"]["students_evaluated"], 1)
        self.assertEqual(result["summary"]["students_rechecked"], 0)
        # The evaluation list still shows the real change for every row.
        self.assertEqual(result["change_by_id"], {2: 30.0})

    def test_first_and_latest_check_and_fixes_are_compared(self):
        first = analysis(issues=("Photo detected", "Long paragraphs"), missing=("Troubleshooting", "Docker"))
        middle = analysis(issues=("Photo detected",), missing=("Docker",), matched=("Troubleshooting",))
        latest = analysis(issues=("Long paragraphs",), missing=(), matched=("Troubleshooting", "Docker"))
        result = app_module.build_measured_progress(
            newest_first(
                entry(1, 5, "Software Developer", 70.0, 1, first),
                entry(2, 5, "Software Developer", 71.0, 2, middle),
                entry(3, 5, "Software Developer", 75.0, 4, latest),
            ),
            set(),
        )
        student = result["students"][0]
        self.assertEqual(student["checks"], 3)
        self.assertEqual(student["score_change"], 5.0)
        self.assertEqual(student["ats_issues_fixed"], 1)
        self.assertEqual(student["keywords_now_matched"], 2)
        self.assertEqual(result["summary"]["fixed_ats_issue"], 1)
        self.assertEqual(result["change_by_id"], {2: 1.0, 3: 4.0})

    def test_role_checked_again_most_recently_is_used(self):
        result = app_module.build_measured_progress(
            newest_first(
                entry(1, 5, "Data Scientist", 50.0, 1),
                entry(2, 5, "Data Scientist", 55.0, 2),
                entry(3, 5, "Software Developer", 70.0, 3),
                entry(4, 5, "Software Developer", 72.0, 5),
            ),
            set(),
        )
        self.assertEqual(result["summary"]["students_rechecked"], 1)
        self.assertEqual(result["students"][0]["target_role"], "Software Developer")
        self.assertEqual(result["students"][0]["score_change"], 2.0)

    def test_decline_and_average_are_reported_honestly(self):
        result = app_module.build_measured_progress(
            newest_first(
                entry(1, 5, "Software Developer", 70.0, 1, name="A"),
                entry(2, 5, "Software Developer", 76.0, 2, name="A"),
                entry(3, 6, "Software Developer", 83.0, 1, name="B"),
                entry(4, 6, "Software Developer", 68.0, 3, name="B"),
                entry(5, 7, "Software Developer", 60.0, 1, name="C"),
                entry(6, 7, "Software Developer", 60.5, 4, name="C"),
            ),
            set(),
        )
        summary = result["summary"]
        self.assertEqual((summary["improved"], summary["unchanged"], summary["declined"]), (1, 1, 1))
        self.assertEqual(summary["average_change"], round((6.0 - 15.0 + 0.5) / 3, 1))
        self.assertEqual(summary["largest_change"], 6.0)
        self.assertEqual(summary["average_first_score"], round((70 + 83 + 60) / 3, 1))
        # Newest re-check first.
        self.assertEqual([student["user_name"] for student in result["students"]], ["C", "B", "A"])


class FakeCursor:
    def __init__(self, database):
        self.database = database
        self.result = []

    def execute(self, query, params=()):
        text = " ".join(query.lower().split())
        self.database["executed"].append((text, tuple(params)))
        if text.startswith("select id, full_name, email, email_verified_at, is_admin, created_at from users"):
            self.result = self.database["users"]
        elif "from resume_analyses ra" in text:
            self.result = self.database["analyses"]
        elif "from download_history" in text:
            self.result = self.database["downloads"]
        else:
            self.result = []

    def fetchall(self):
        return list(self.result)

    def fetchone(self):
        return self.result[0] if self.result else None

    def close(self):
        pass


class FakeConnection:
    def __init__(self, database):
        self.database = database

    def cursor(self, dictionary=False):
        return FakeCursor(self.database)

    def close(self):
        pass


def analysis_row(row_id, user_id, role, score, day, name, parsed=None):
    return {
        "id": row_id,
        "user_id": user_id,
        "uploaded_resume_name": "resume.pdf",
        "target_role": role,
        "matching_percentage": score,
        "analysis_json": json.dumps(parsed or analysis()),
        "created_at": datetime(2026, 12, day, 9, 0),
        "full_name": name,
        "email": f"{name.lower()}@example.com",
    }


def fake_database():
    photo = analysis(issues=("Photo detected",), missing=("Docker", "Troubleshooting"))
    clean = analysis(missing=("Docker",), matched=("Troubleshooting",))
    return {
        "executed": [],
        "users": [
            {"id": 5, "full_name": "Student", "email": "student@example.com", "email_verified_at": None, "is_admin": 0, "created_at": datetime(2026, 11, 30)},
            {"id": 6, "full_name": "Other", "email": "other@example.com", "email_verified_at": None, "is_admin": 0, "created_at": datetime(2026, 11, 30)},
            {"id": 9, "full_name": "Admin", "email": "admin@example.com", "email_verified_at": None, "is_admin": 1, "created_at": datetime(2026, 11, 1)},
        ],
        "analyses": [
            analysis_row(5, 6, "Data Scientist", 85.0, 5, "Other", clean),
            analysis_row(4, 9, "Software Developer", 90.0, 4, "Admin", photo),
            analysis_row(3, 9, "Software Developer", 80.0, 3, "Admin", photo),
            analysis_row(2, 5, "Software Developer", 74.0, 2, "Student", clean),
            analysis_row(1, 5, "Software Developer", 50.0, 1, "Student", photo),
        ],
        "downloads": [{"user_id": 5}, {"user_id": 9}, {"user_id": None}],
    }


class DashboardPayloadTests(unittest.TestCase):
    def build(self, start=None, end=None):
        database = fake_database()
        with patch.object(app_module, "get_db_connection", return_value=FakeConnection(database)):
            payload = app_module.build_admin_dashboard_payload(start, end)
        return payload, database

    def test_charts_count_students_only(self):
        payload, _ = self.build()
        summary = payload["summary"]
        self.assertEqual(summary["registered_users"], 3)
        self.assertEqual(summary["resume_evaluations"], 5)
        self.assertEqual(summary["student_checks"], 3)
        self.assertEqual(summary["students_checked"], 2)
        self.assertEqual(summary["average_score"], round((85 + 74 + 50) / 3, 1))
        # A deleted account's download still counts; the admin's does not.
        self.assertEqual(summary["download_records"], 2)
        self.assertEqual(
            [(band["key"], band["value"]) for band in payload["score_distribution"]],
            [("needs_work", 1), ("fair", 1), ("strong", 1)],
        )
        self.assertEqual(payload["top_evaluated_roles"], [
            {"label": "Software Developer", "value": 2}, {"label": "Data Scientist", "value": 1},
        ])
        self.assertEqual(payload["top_ats_issues"], [{"label": "Photo detected", "value": 1}])
        self.assertEqual(payload["top_missing_keywords"][0], {"label": "Docker", "value": 3})
        self.assertNotIn("estimated_improvement_rate", summary)

    def test_measured_progress_and_row_changes(self):
        payload, _ = self.build()
        measured = payload["measured_progress"]
        self.assertEqual(measured["summary"]["students_evaluated"], 2)
        self.assertEqual(measured["summary"]["students_rechecked"], 1)
        self.assertEqual(measured["summary"]["average_change"], 24.0)
        self.assertEqual(measured["summary"]["fixed_ats_issue"], 1)
        rows = {item["id"]: item for item in payload["recent_evaluations"]}
        self.assertEqual({key: row["score_change_since_last"] for key, row in rows.items()}, {5: None, 4: 10.0, 3: None, 2: 24.0, 1: None})
        self.assertTrue(rows[4]["is_admin"])
        self.assertFalse(rows[2]["is_admin"])
        self.assertNotIn("estimated_gain", rows[2])

    def test_period_filter_reaches_the_queries(self):
        start = datetime(2026, 11, 30, 16, 0)
        end = datetime(2026, 12, 10, 16, 0)
        payload, database = self.build(start, end)
        analysis_query = next(item for item in database["executed"] if "from resume_analyses ra" in item[0])
        download_query = next(item for item in database["executed"] if "from download_history" in item[0])
        self.assertIn("where ra.created_at >= %s and ra.created_at < %s", analysis_query[0])
        self.assertEqual(analysis_query[1], (start, end))
        self.assertIn("where created_at >= %s and created_at < %s", download_query[0])
        self.assertEqual(download_query[1], (start, end))
        self.assertEqual(payload["period"], {"from": start.isoformat(), "to": end.isoformat()})

    def test_no_period_means_no_filter(self):
        _, database = self.build()
        analysis_query = next(item for item in database["executed"] if "from resume_analyses ra" in item[0])
        self.assertNotIn("where", analysis_query[0])

    def test_period_bounds_are_read_as_utc(self):
        parse = app_module.parse_admin_period_bound
        self.assertEqual(parse("2026-11-30T16:00:00.000Z"), datetime(2026, 11, 30, 16, 0))
        self.assertEqual(parse("2026-12-01T00:00:00+08:00"), datetime(2026, 11, 30, 16, 0))
        self.assertIsNone(parse(""))
        self.assertIsNone(parse("not a date"))


class AdminPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = (FRONTEND_DIR / "job_data_insights.html").read_text(encoding="utf-8")
        cls.common = (FRONTEND_DIR / "app_common.js").read_text(encoding="utf-8")

    def test_estimates_and_objective_labels_are_gone(self):
        for text in ("Estimated resume improvement", "Est. Improved", "estimated_gain", "Objective i", "admin-overview"):
            self.assertNotIn(text, self.page)
        self.assertIn("renderDashboard(adminData)", self.page)
        self.assertIn("item.score_change_since_last", self.page)

    def test_every_chart_has_a_table_view(self):
        keys = re.findall(r'data-viz="([A-Za-z]+)"', self.page)
        self.assertEqual(
            sorted(keys),
            sorted(["daily", "bands", "recheck", "roles", "issues", "keywords", "reqTypes", "families", "skills", "textKeywords"]),
        )
        for key in keys:
            self.assertIn(f'id="{key}Chart"', self.page)
            self.assertIn(f'id="{key}Table"', self.page)

    def test_period_filter_and_hide_names_sit_above_the_charts(self):
        slicer = self.page.index('id="periodChips"')
        self.assertLess(slicer, self.page.index('id="kpiRow"'))
        self.assertLess(self.page.index('id="hideNamesToggle"'), self.page.index('id="dailyChart"'))
        for period in ('data-period="all"', 'data-period="7"', 'data-period="30"', 'data-period="custom"'):
            self.assertIn(period, self.page)

    def test_chart_colours_have_light_and_dark_values(self):
        root = self.page[self.page.index(":root {"):self.page.index("}", self.page.index(":root {"))]
        tweaks = self.page[self.page.index('<style id="darkThemeTweaks">'):]
        for name in ("--viz-1", "--viz-first", "--viz-latest", "--viz-band-1", "--viz-band-2", "--viz-band-3", "--viz-up", "--viz-down", "--viz-surface"):
            self.assertIn(name + ":", root, name)
            self.assertIn(name + ":", tweaks[:tweaks.index("</style>")], name)

    def test_new_text_has_malay_translations(self):
        for text in (
            "Resume checks at a glance", "All time", "Last 7 days", "Last 30 days", "Custom", "Hide names",
            "Students only. Checks made with admin accounts are left out.", "Resume checks per day", "Table", "Chart",
            "Score bands", "Score change when students checked again", "Roles students compared with",
            "Most common ATS issues", "Most often missing keywords", "Students who checked", "Resume checks",
            "Average score", "Improved after checking again", "Optimised resumes downloaded", "First check",
            "Latest check", "Checked again", "Improved", "Avg. change", "Fixed an ATS issue", "Email hidden",
        ):
            self.assertIn(text, self.page)
            self.assertRegex(self.common, "\n    " + re.escape(json.dumps(text)) + r": \"[^\"]+\"")
        for pattern in ("[/^Student (\\d+)$/", "[/^([\\d,]+) checks?$/", "[/^(\\d+) of (\\d+)$/"):
            self.assertIn(pattern, self.common)


if __name__ == "__main__":
    unittest.main()
