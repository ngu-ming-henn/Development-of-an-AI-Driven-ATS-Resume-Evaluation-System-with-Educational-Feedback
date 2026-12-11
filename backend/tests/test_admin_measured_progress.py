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
    def __init__(self, rows):
        self.rows = rows
        self.result = []

    def execute(self, query, params=()):
        text = " ".join(query.lower().split())
        if text.startswith("select id, full_name, email, email_verified_at, is_admin, created_at from users"):
            self.result = self.rows["users"]
        elif "from resume_analyses ra" in text:
            self.result = self.rows["analyses"]
        elif "count(*) as count from download_history" in text:
            self.result = [{"count": 4}]
        else:
            self.result = []

    def fetchall(self):
        return list(self.result)

    def fetchone(self):
        return self.result[0] if self.result else None

    def close(self):
        pass


class FakeConnection:
    def __init__(self, rows):
        self.rows = rows

    def cursor(self, dictionary=False):
        return FakeCursor(self.rows)

    def close(self):
        pass


class DashboardPayloadTests(unittest.TestCase):
    def test_payload_has_measured_progress_and_real_row_changes(self):
        def row(row_id, user_id, role, score, day, name):
            return {
                "id": row_id,
                "user_id": user_id,
                "uploaded_resume_name": "resume.pdf",
                "target_role": role,
                "matching_percentage": score,
                "analysis_json": json.dumps(analysis()),
                "created_at": datetime(2026, 12, day, 9, 0),
                "full_name": name,
                "email": f"{name.lower()}@example.com",
            }

        rows = {
            "users": [
                {"id": 5, "full_name": "Student", "email": "student@example.com", "email_verified_at": None, "is_admin": 0, "created_at": datetime(2026, 11, 30)},
                {"id": 9, "full_name": "Admin", "email": "admin@example.com", "email_verified_at": None, "is_admin": 1, "created_at": datetime(2026, 11, 1)},
            ],
            "analyses": [
                row(4, 9, "Software Developer", 90.0, 4, "Admin"),
                row(3, 9, "Software Developer", 80.0, 3, "Admin"),
                row(2, 5, "Software Developer", 74.0, 2, "Student"),
                row(1, 5, "Software Developer", 70.0, 1, "Student"),
            ],
        }
        with patch.object(app_module, "get_db_connection", return_value=FakeConnection(rows)):
            payload = app_module.build_admin_dashboard_payload()

        measured = payload["measured_progress"]
        self.assertEqual(measured["summary"]["students_evaluated"], 1)
        self.assertEqual(measured["summary"]["students_rechecked"], 1)
        self.assertEqual(measured["summary"]["average_change"], 4.0)
        self.assertEqual(measured["students"][0]["user_name"], "Student")
        changes = {item["id"]: item["score_change_since_last"] for item in payload["recent_evaluations"]}
        self.assertEqual(changes, {4: 10.0, 3: None, 2: 4.0, 1: None})


class AdminPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = (FRONTEND_DIR / "job_data_insights.html").read_text(encoding="utf-8")
        cls.common = (FRONTEND_DIR / "app_common.js").read_text(encoding="utf-8")

    def test_estimates_are_no_longer_shown(self):
        for text in ("Estimated resume improvement", "Est. Improved", "Avg. Est. Gain", "estimated_gain"):
            self.assertNotIn(text, self.page)
        self.assertIn("Measured improvement", self.page)
        self.assertIn("renderImprovement(adminData.measured_progress)", self.page)
        self.assertIn("item.score_change_since_last", self.page)

    def test_cards_name_the_objective_they_support(self):
        for objective, count in (("Objective i", 1), ("Objective ii", 3), ("Objective iii", 1)):
            self.assertEqual(self.page.count(f">{objective}<"), count, objective)

    def test_new_text_has_malay_translations(self):
        for text in (
            "Measured improvement",
            "Same student, same role: first check vs latest check.",
            "Checked again",
            "Improved",
            "Avg. change",
            "Fixed an ATS issue",
            "No student has checked the same role twice yet.",
            "Objective i",
            "Objective ii",
            "Objective iii",
            "Optimised resumes downloaded.",
        ):
            self.assertIn(text, self.page)
            self.assertRegex(self.common, re.escape(json.dumps(text)) + r": \"[^\"]+\"")
        self.assertIn("See each student \\((\\d+)\\)", self.common)
        self.assertIn("[/^(\\d+) of (\\d+)$/", self.common)


if __name__ == "__main__":
    unittest.main()
