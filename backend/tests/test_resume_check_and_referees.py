"""Only resumes are analysed; referees are never read as the candidate; drafts are
built from the whole resume; the admin can preview a draft; the resume template
downloads. All names, emails and documents here are fictional."""

from __future__ import annotations

import importlib
import io
import json
import os
import sys
import unittest
import zipfile
from datetime import datetime
from io import BytesIO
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
        "FLASK_SECRET_KEY": "resume-check-referee-tests-only-secret-key-1234567890",
        "ACCURACY_TESTING_AUTO_EXPORT": "0",
    },
    clear=False,
):
    app_module = importlib.import_module("app")

REPORT = (FRONTEND_DIR / "analysis_result.html").read_text(encoding="utf-8")
HOME = (FRONTEND_DIR / "home_page.html").read_text(encoding="utf-8")
ADMIN = (FRONTEND_DIR / "job_data_insights.html").read_text(encoding="utf-8")
COMMON = (FRONTEND_DIR / "app_common.js").read_text(encoding="utf-8")

OFFER_LETTER = """NEXORA DIGITAL SOLUTIONS SDN BHD
Lot 12, Jalan Teknologi 3, 93350 Kuching, Sarawak
Tel: +6082-555 0101 Email: hr@nexora-digital.example
Our Ref: NDS/HR/IT/2026/014
Date: 15 August 2026
Alex Lim Wei Jie
Dear Alex,
OFFER OF INDUSTRIAL TRAINING PLACEMENT
We are pleased to offer you a placement as an Industrial Trainee (Software Development)
in our IT Department for the period of 1 September 2026 to 28 February 2027.
You will work with our software engineering team on web applications using Python,
JavaScript, React and MySQL, and you will assist with testing and documentation.
1. Training period: 1 September 2026 - 28 February 2027
2. Monthly allowance: RM 800.00
Please report to the Human Resources Department on 1 September 2026 at 8.30 am.
Yours sincerely,
Tan Mei Ling
Human Resources Manager
"""

MALAY_OFFER_LETTER = """SYARIKAT CONTOH TEKNOLOGI SDN BHD
Rujukan Kami: SCT/LI/2026/07
Tarikh: 20 Ogos 2026
Tuan/Puan,
TAWARAN LATIHAN INDUSTRI
Dengan sukacitanya dimaklumkan bahawa tuan telah ditawarkan latihan industri di
Jabatan Teknologi Maklumat bermula 1 September 2026 hingga 28 Februari 2027.
Sekian, terima kasih.
Yang benar,
Pengurus Sumber Manusia
"""

CERTIFICATE = """CERTIFICATE OF PARTICIPATION
This is to certify that
ALEX LIM WEI JIE
has successfully participated in the Cloud Computing and DevOps Bootcamp 2026.
Topics covered: Docker, Kubernetes, CI/CD pipelines, AWS and Linux.
Dean, Faculty of Computing
"""

TRANSCRIPT = """UNIVERSITY OF EXAMPLE SARAWAK
ACADEMIC TRANSCRIPT
Name: ALEX LIM WEI JIE Student ID: BCS24020099
Programme: Bachelor of Computer Science (Hons)
CSC1013 Programming Fundamentals 4 A-
CSC1053 Database Systems 3 A
GPA: 3.61 CGPA: 3.57
"""

JOB_ADVERT = """Software Engineer (Graduate) - Nexora Digital Solutions
About the role
We are looking for a graduate software engineer to join our product team.
Requirements
Experience: 0 - 2 years. Fresh graduates are encouraged to apply.
Skills: Python, Java, JavaScript, SQL, Git, Docker.
How to apply
Send your resume to careers@nexora-digital.example before 30 September 2026.
"""

ASSIGNMENT = """CSC3013 Software Engineering - Individual Assignment
Alex Lim Wei Jie (BCS24020099) alex.lim@example.com
1. Introduction
This report compares agile and waterfall methods for a student web application project.
2. Methodology
We interviewed five project teams and reviewed their sprint records.
4. Conclusion
Agile methods suit small student teams with changing requirements.
References
Sommerville, I. (2016). Software Engineering (10th ed.). Pearson.
"""

RESUME = """ALEX LIM WEI JIE
alexlim@example.com | +60 12-345 6789 | Kuching, Sarawak
SUMMARY
Final-year Computer Science student who builds web applications with Python and JavaScript.
EDUCATION
Bachelor of Computer Science (Hons)
University of Example Sarawak | 2023 - 2027
SKILLS
Python, JavaScript, SQL, Flask, React, Git
PROJECTS
Campus Parking Finder (FYP) | Python, Flask, MySQL
Built a web app that shows free parking bays to 300 students.
"""

# A scanned resume read by OCR: headings come out as `SOMMARY` or with noise.
OCR_RESUME = """https: //alex-portfolio. example app/ Mobile: Available upon request
SOMMARY
Computer Science undergraduate specializing in Data Scienos with internship experienne.
Multimedia University Cyberjaya, Malaysia
Bachelor of Compoter Scicace (Honours) (CGPA: 3.48/4.00) Oct 2022 - Jul 2026
PROGRAMMING SKILLS
* Languages: Python, JavaScript, TypeScript, SQL, Java
IF SATURED. PROJECTS
Study with Alex: Developed an educational site storing learning materials.
"""

REFEREE_RESUME = """ALEX LIM WEI JIE
REFERENCES
Mohd Faizal Bin Hassan
Final Year Project Supervisor
University of Example Sarawak
Email: mohdfaizalhassan@uni.example.edu.my
ABOUT ME
Final-year Computer Science student who builds web applications.
EDUCATION
Bachelor of Computer Science (Hons)
University of Example Sarawak
2023 - 2027
CONTACT
+60 12-345 6789
alexlim@example.com
"""


def build_two_column_resume_pdf() -> bytes:
    """A two-column resume whose PDF draws the References straight after the name.

    Design tools do this when a block is added late but placed lower on the
    page. The first three sentences of such a file are the referee's details.
    """

    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    _width, height = A4

    def draw(x: float, top: float, rows: list[str]) -> None:
        for index, row in enumerate(rows):
            pdf.setFont("Helvetica-Bold" if index == 0 else "Helvetica", 10)
            pdf.drawString(x, top - index * 14, row)

    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(230, height - 60, "ALEX LIM WEI JIE")
    draw(230, 160, [
        "REFERENCES",
        "Mohd Faizal Bin Hassan",
        "Final Year Project Supervisor",
        "University of Example Sarawak",
        "Email: mohdfaizalhassan@uni.example.edu.my",
    ])
    draw(230, height - 100, [
        "ABOUT ME",
        "Final-year Computer Science student who builds web applications",
        "with Python and JavaScript and enjoys testing and teamwork.",
    ])
    draw(230, height - 170, [
        "EDUCATION",
        "Bachelor of Computer Science (Hons)",
        "University of Example Sarawak",
        "2023 - 2027",
        "CGPA: 3.45",
    ])
    draw(230, height - 260, [
        "PROJECTS",
        "Campus Parking Finder (FYP) | Python, Flask, MySQL",
        "Built a web app that shows free parking bays to 300 students.",
        "Added login, an admin dashboard and automated tests with pytest.",
    ])
    draw(40, height - 100, ["CONTACT", "+60 12-345 6789", "alexlim@example.com", "Kuching, Sarawak"])
    draw(40, height - 190, ["TECHNICAL SKILLS", "Python, JavaScript, SQL", "Flask, React, Git"])
    draw(40, height - 260, ["LANGUAGES", "English, Malay, Mandarin"])
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


class UploadedFile:
    def __init__(self, filename: str, data: bytes):
        self.filename = filename
        self._data = data

    def read(self) -> bytes:
        return self._data


def draft_analysis(excerpt: str = "") -> dict:
    return {
        "matching_percentage": 64,
        "uploaded_resume_name": "resume.pdf",
        "target_role": "Software Engineer",
        "resume_excerpt": excerpt,
        "top_role_matches": [{"role": "Software Engineer", "score": 64}],
        "resume_summary": {"skills": ["python", "javascript", "flask"], "education_markers": ["bachelor"]},
        "role_recommendation": {"recommended_role": "Software Engineer"},
        "job_description_analysis": {"matched_keywords": [], "missing_keywords": []},
    }


class ResumeCheckTests(unittest.TestCase):
    def test_letters_certificates_and_other_documents_are_refused(self):
        for label, text in (
            ("offer letter", OFFER_LETTER),
            ("Malay offer letter", MALAY_OFFER_LETTER),
            ("certificate", CERTIFICATE),
            ("transcript", TRANSCRIPT),
            ("job advert", JOB_ADVERT),
            ("assignment", ASSIGNMENT),
        ):
            with self.subTest(document=label):
                self.assertFalse(app_module.assess_resume_document(text)["is_resume"])

    def test_resumes_pass_including_ocr_text_and_a_cover_letter_first(self):
        cover_letter_then_resume = "Dear Hiring Manager,\nI am writing to apply for the internship.\nYours sincerely,\nAlex\n" + RESUME
        for label, text in (("resume", RESUME), ("OCR resume", OCR_RESUME), ("cover letter + resume", cover_letter_then_resume)):
            with self.subTest(document=label):
                self.assertTrue(app_module.assess_resume_document(text)["is_resume"])

    def test_one_ocr_slip_in_a_heading_is_still_a_heading(self):
        self.assertEqual(app_module.detect_loose_resume_heading("SOMMARY"), "summary")
        self.assertEqual(app_module.detect_loose_resume_heading("TECHNICAL SKILLS .........0:cce sine"), "skills")
        self.assertEqual(app_module.detect_loose_resume_heading("Reference"), "other")
        self.assertEqual(app_module.detect_loose_resume_heading("Built a web app with Flask and a MySQL database."), "")

    def test_upload_of_a_letter_is_refused_before_scoring_or_saving(self):
        app_module.app.config.update(TESTING=True, SECRET_KEY="resume-check-endpoint-secret")
        client = app_module.app.test_client()
        with (
            patch.object(app_module, "get_authenticated_session_user", return_value={"id": 7}),
            patch.object(app_module, "should_enforce_extra_rate_limits", return_value=False),
            patch.object(app_module, "extract_resume_text", return_value=(OFFER_LETTER, {"file_type": "pdf"})),
            patch.object(app_module, "rank_database_role_matches") as rank,
            patch.object(app_module, "persist_analysis") as persist,
        ):
            response = client.post(
                "/analyze-file",
                data={"resume_file": (io.BytesIO(b"%PDF letter"), "industrial_training_letter.pdf")},
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.get_json()["detail"], app_module.NOT_A_RESUME_MESSAGE)
        self.assertIn("Please upload your correct resume", app_module.NOT_A_RESUME_MESSAGE)
        rank.assert_not_called()
        persist.assert_not_called()

    def test_refusal_message_has_a_malay_translation(self):
        self.assertIn(json.dumps(app_module.NOT_A_RESUME_MESSAGE) + ": ", COMMON)


class RefereeTests(unittest.TestCase):
    def test_referee_block_is_split_out_and_the_rest_is_kept(self):
        own_text, referees = app_module.split_out_resume_references(REFEREE_RESUME)

        self.assertIn("Mohd Faizal Bin Hassan", referees)
        self.assertIn("mohdfaizalhassan@uni.example.edu.my", referees)
        self.assertNotIn("Faizal", own_text)
        for kept in ("ALEX LIM WEI JIE", "ABOUT ME", "Bachelor of Computer Science (Hons)", "alexlim@example.com"):
            self.assertIn(kept, own_text)

    def test_headings_printed_first_do_not_hide_the_candidate(self):
        # Some PDFs print every heading, then the content: `References` is then
        # followed by the candidate's own tagline, name and projects.
        text = (
            "Experience\nReferences\nUniversity's Students\nALEX LIM WEI JIE\n"
            "Research Project - Explainable AI for Heart Risk\n"
            "Infarction Risk Prediction UTS | Jul 2025 - Mar 2026\n"
        )
        own_text, _referees = app_module.split_out_resume_references(text)

        self.assertIn("ALEX LIM WEI JIE", own_text)
        self.assertIn("Research Project - Explainable AI for Heart Risk", own_text)

    def test_contact_never_takes_the_referees_name_or_longer_email(self):
        contact = app_module.extract_resume_contact(REFEREE_RESUME, resume_filename="resume.pdf")

        self.assertEqual(contact["name"], "Alex Lim Wei Jie")
        self.assertEqual(contact["email"], "alexlim@example.com")
        self.assertEqual(contact["phone"], "+60 12-345 6789")

    def test_signed_in_name_only_confirms_a_printed_name(self):
        text = "REFERENCES\nAvailable upon request\nPROFILE\nSoftware engineering student.\n"
        contact = app_module.extract_resume_contact(text, resume_filename="resume.pdf", name_hints=["Alex Lim Wei Jie"])

        # No name is printed, so the report does not claim to have found one.
        self.assertEqual(contact["name"], "Candidate Name")

    def test_two_column_pdf_gives_the_right_name_education_and_projects(self):
        text, _info = app_module.extract_pdf_text(UploadedFile("resume.pdf", build_two_column_resume_pdf()))
        excerpt = app_module.extract_resume_profile(text).excerpt
        # The failure seen in a real upload: the saved excerpt is the referee's details.
        self.assertTrue(excerpt.startswith("Mohd Faizal Bin Hassan"))

        analysis = draft_analysis(excerpt)
        with patch.object(app_module, "load_stored_resume_file_text", return_value=text):
            source, excerpt_only = app_module.resolve_generation_resume_text(analysis, 501, (excerpt, None))
        self.assertFalse(excerpt_only)
        draft = app_module.build_generated_resume_payload(analysis, source, "Software Engineer", "Alex Lim Wei Jie")

        self.assertEqual(draft["candidate"]["name"], "Alex Lim Wei Jie")
        self.assertEqual(draft["candidate"]["email"], "alexlim@example.com")
        self.assertTrue(draft["sections"]["education_entries"])
        project_text = json.dumps(draft["sections"]["projects"]) + json.dumps(draft["sections"]["project_entries"])
        self.assertIn("Campus Parking Finder", project_text)
        self.assertNotIn("Supervisor", project_text)
        self.assertNotIn("Faizal", draft["html"])


class GenerationSourceTests(unittest.TestCase):
    def test_saved_text_comes_first_and_the_excerpt_is_never_mistaken_for_it(self):
        analysis = draft_analysis("Mohd Faizal Bin Hassan Final Year Project Supervisor")
        analysis["resume_text_for_generation"] = RESUME
        with patch.object(app_module, "load_stored_resume_file_text") as load:
            source, excerpt_only = app_module.resolve_generation_resume_text(analysis, 501, (analysis["resume_excerpt"],))
        self.assertIn("Campus Parking Finder", source)
        self.assertFalse(excerpt_only)
        load.assert_not_called()

    def test_report_without_file_or_text_is_marked_as_excerpt_only(self):
        analysis = draft_analysis("Final-year Computer Science student who builds web applications.")
        with patch.object(app_module, "load_stored_resume_file_text", return_value=""):
            source, excerpt_only = app_module.resolve_generation_resume_text(analysis, 501, (analysis["resume_excerpt"],))
        self.assertTrue(excerpt_only)

        draft = app_module.build_generated_resume_payload(
            analysis, source, "Software Engineer", "Alex Lim Wei Jie", source_is_excerpt=True
        )
        self.assertEqual(draft["candidate"]["name"], "Alex Lim Wei Jie")
        self.assertEqual(draft["sections"]["projects"], [])
        self.assertTrue(any("Only a short excerpt" in note for note in draft["ats_notes"]))

    def test_new_analyses_save_the_full_text_with_the_report(self):
        app_module.app.config.update(TESTING=True, SECRET_KEY="resume-check-save-secret")
        client = app_module.app.test_client()
        analysis = {"compatibility": {"matching_percentage": 70.0}, "feedback": "Feedback", "resume_excerpt": "Excerpt"}
        with (
            patch.object(app_module, "get_authenticated_session_user", return_value={"id": 7, "full_name": "Alex Lim Wei Jie"}),
            patch.object(app_module, "should_enforce_extra_rate_limits", return_value=False),
            patch.object(app_module, "extract_resume_text", return_value=(RESUME, {"file_type": "pdf"})),
            patch.object(app_module, "resolve_database_job_description", return_value=None),
            patch.object(app_module, "rank_database_role_matches", return_value=[]),
            patch.object(app_module, "pick_recommended_database_job", return_value=(None, None, None)),
            patch.object(app_module, "build_role_recommendation", return_value={"top_role_matches": []}),
            patch.object(app_module, "build_analysis_payload", return_value=analysis),
            patch.object(app_module, "fetch_previous_role_analysis", return_value=None),
            patch.object(app_module, "build_part8_recommendation_module", return_value={}),
            patch.object(app_module, "persist_analysis", return_value=501) as persist,
            patch.object(app_module, "update_accuracy_testing_workbook", return_value={}),
        ):
            response = client.post(
                "/analyze-file",
                data={"resume_file": (io.BytesIO(b"%PDF resume"), "resume.pdf"), "job_description": "Build software"},
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 200)
        saved_payload = persist.call_args[0][0]
        self.assertEqual(saved_payload["resume_text_for_generation"], RESUME[: app_module.RESUME_GENERATION_MAX_TEXT_LENGTH])
        self.assertEqual(saved_payload["resume_contact"]["name"], "Alex Lim Wei Jie")


class FakeCursor:
    def __init__(self, database):
        self.database = database
        self.result = None

    def execute(self, query, params=()):
        normalized = " ".join(query.lower().split())
        self.database.executed.append(normalized)
        if "from users where id = %s" in normalized:
            self.result = dict(self.database.users.get(int(params[0])) or {}) or None
        elif normalized.startswith("create table if not exists resume_files"):
            self.result = None
        elif "from resume_analyses ra" in normalized and "where ra.id = %s" in normalized:
            row = self.database.analyses.get(int(params[0]))
            self.result = dict(row) if row else None
        elif "from resume_files where analysis_id = %s" in normalized:
            row = self.database.files.get(int(params[0]))
            self.result = dict(row) if row else None
        else:
            raise AssertionError(f"Unexpected query: {normalized}")

    def fetchone(self):
        return self.result

    def close(self):
        pass


class FakeConnection:
    def __init__(self, database):
        self.database = database

    def cursor(self, dictionary=False):
        return FakeCursor(self.database)

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        pass


class FakeDatabase:
    def __init__(self):
        self.executed: list[str] = []
        self.users = {
            1: {"id": 1, "full_name": "Alex Lim Wei Jie", "email": "alex@example.com", "is_admin": 0},
            9: {"id": 9, "full_name": "Admin", "email": "admin@example.com", "is_admin": 1},
        }
        excerpt = "Mohd Faizal Bin Hassan Final Year Project Supervisor University of Example Sarawak"
        self.analyses = {
            501: {
                "analysis_json": json.dumps(draft_analysis(excerpt)),
                "resume_excerpt": excerpt,
                "full_name": "Alex Lim Wei Jie",
                "created_at": datetime(2026, 12, 1, 9, 30),
            }
        }
        self.files = {501: {"file_name": "resume.pdf", "content_type": "application/pdf", "file_data": build_two_column_resume_pdf()}}

    def __call__(self):
        return FakeConnection(self)


class AdminDraftPreviewTests(unittest.TestCase):
    def setUp(self):
        app_module.app.config.update(TESTING=True, SECRET_KEY="admin-draft-preview-secret")
        self.client = app_module.app.test_client()
        self.database = FakeDatabase()
        self.connection_patch = patch.object(app_module, "get_db_connection", self.database)
        self.connection_patch.start()
        app_module._resume_file_table_ready = False

    def tearDown(self):
        self.connection_patch.stop()
        app_module._resume_file_table_ready = False

    def sign_in(self, user_id):
        with self.client.session_transaction() as current_session:
            current_session["user_id"] = user_id

    def test_only_admins_can_preview_a_draft(self):
        self.sign_in(1)
        response = self.client.get("/admin/analyses/501/generated-resume")
        self.assertEqual(response.status_code, 403)

    def test_admin_preview_reads_the_original_file_for_older_reports(self):
        self.sign_in(9)
        response = self.client.get("/admin/analyses/501/generated-resume")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertFalse(payload["built_from_excerpt"])
        self.assertIn("<h1>Alex Lim Wei Jie</h1>", payload["html"])
        self.assertIn("alexlim@example.com", payload["html"])
        self.assertNotIn("Faizal", payload["html"])
        self.assertEqual(response.headers["Cache-Control"], "private, no-store")

    def test_admin_page_has_a_sandboxed_draft_tab(self):
        self.assertIn('data-report-tab="draft"', ADMIN)
        self.assertIn('<div id="reportPanelDraft" role="tabpanel"', ADMIN)
        self.assertIn("/generated-resume`", ADMIN)
        self.assertIn('frame.setAttribute("sandbox", "");', ADMIN)
        self.assertIn('"Generated draft": "Draf dijana"', COMMON)


class ResumeTemplateTests(unittest.TestCase):
    def test_template_downloads_as_an_editable_word_file(self):
        client = app_module.app.test_client()
        response = client.get("/resume-template.docx")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, app_module.DOCX_MIMETYPE)
        self.assertIn("attachment; filename=ats-resume-template.docx", response.headers["Content-Disposition"])
        archive = zipfile.ZipFile(io.BytesIO(response.data))
        document = archive.read("word/document.xml").decode("utf-8")
        for text in ("[YOUR FULL NAME]", "Education", "Skills", "Projects", "Experience"):
            self.assertIn(text, document)
        self.assertNotIn("Resume Worded", document)

    def test_footer_link_sits_under_terms_of_service_on_both_pages(self):
        link = '<a href="/resume-template.docx" data-resume-template-link download>Resume template (Word)</a>'
        for page in (HOME, REPORT):
            with self.subTest(page=page[:40]):
                self.assertIn('<button id="openTermsOfServiceBtn" type="button">Terms of service</button>\n        ' + link, page)
                self.assertIn('link.href = API_BASE_URL + "/resume-template.docx";', page)
        self.assertIn('"Resume template (Word)": "Templat resume (Word)"', COMMON)


class ReportTextAndBarTests(unittest.TestCase):
    def test_sample_is_labelled_once(self):
        # The pill and its sentence repeated the line above the title, so only
        # that line (translated) and the sample title are left.
        self.assertNotIn("reportSampleBanner", REPORT)
        self.assertNotIn("This example shows how feedback appears.", REPORT + COMMON)
        self.assertIn('setText("reportEyebrow", sampleRequested ? "Sample report · fictional data" : "Your resume report");', REPORT)
        self.assertIn('"Sample report · fictional data": "Contoh laporan · data rekaan"', COMMON)

    def test_progress_bar_colour_follows_the_new_score(self):
        self.assertIn('const level = toScore >= 60 ? "good" : toScore >= 30 ? "fair" : "low";', REPORT)
        self.assertIn('.progress-track[data-level="fair"] .progress-track-kept { background: #f5c451; }', REPORT)
        self.assertIn('.progress-track[data-level="low"] .progress-track-kept { background: #f19a96; }', REPORT)
        self.assertIn(
            '.progress-track[data-level] .progress-track-change[data-trend="declined"] { background: repeating-linear-gradient(',
            REPORT,
        )
        self.assertIn('html[data-theme="dark"] .progress-track[data-level="fair"] .progress-track-kept { background-color: #a87b1f; }', REPORT)


if __name__ == "__main__":
    unittest.main()
