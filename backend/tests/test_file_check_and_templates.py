"""Files are checked as soon as they are chosen; result slips and exam
certificates are refused even without the word "transcript"; an IC number is
never read as a phone; the home page offers Word templates by field.

All names, numbers and documents here are fictional.
"""

from __future__ import annotations

import importlib
import io
import json
import os
import re
import sys
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from xml.sax.saxutils import escape

from werkzeug.datastructures import FileStorage


BACKEND_DIR = Path(__file__).resolve().parents[1]
WEB_DIR = BACKEND_DIR.parent
FRONTEND_DIR = WEB_DIR / "frontend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

with patch.dict(
    os.environ,
    {
        "APP_ENV": "testing",
        "FLASK_SECRET_KEY": "file-check-template-tests-only-secret-key-1234567890",
        "ACCURACY_TESTING_AUTO_EXPORT": "0",
    },
    clear=False,
):
    app_module = importlib.import_module("app")

import resume_template  # noqa: E402  (after the app sets up the path)

HOME = (FRONTEND_DIR / "home_page.html").read_text(encoding="utf-8")
REPORT = (FRONTEND_DIR / "analysis_result.html").read_text(encoding="utf-8")
COMMON = (FRONTEND_DIR / "app_common.js").read_text(encoding="utf-8")
DARK_TOOL = (WEB_DIR / "tools" / "build_dark_theme.py").read_text(encoding="utf-8")
HOME_LIGHT_CSS = HOME[HOME.index("<style>"):HOME.index("</style>")]

# A results slip with course rows and no "transcript" heading.
RESULTS_SLIP = """UNIVERSITY OF EXAMPLE TECHNOLOGY
Faculty of Computing
Name : ALEX LIM WEI JIE
Student No : 22001234
Programme : Bachelor of Computer Science (Hons)
Semester 1 2023/2024
CSC1013 Programming Fundamentals 3 A
CSC1023 Computer Organisation 3 B+
MTH1013 Discrete Mathematics 3 A-
ENG1012 Academic English 2 B
Semester 2 2023/2024
CSC2013 Data Structures and Algorithms 3 A
CSC2023 Database Systems 3 A-
CSC2033 Web Programming 3 A
GPA 3.71 CGPA 3.68
"""

# An exam certificate in the style of a Malaysian school-leaving certificate.
EXAM_CERTIFICATE = """LEMBAGA PEPERIKSAAN
KEMENTERIAN PENDIDIKAN MALAYSIA
SIJIL PELAJARAN MALAYSIA
Calon yang namanya tersebut di bawah telah menduduki peperiksaan
dan layak dianugerahi sijil ini.
ALEX LIM WEI JIE
990101-13-5678
MATA PELAJARAN GRED
BAHASA MELAYU A
BAHASA INGGERIS A+
SEJARAH A-
MATEMATIK A
FIZIK A
KIMIA B+
Pengarah Peperiksaan
"""

# A resume whose headings carry extra words ("ACADEMIC BACKGROUND").
RESUME = """ALEX LIM WEI JIE
Kuching, Sarawak | alexlim@example.com | 012-345 6789
CAREER OBJECTIVE
Computer Science student looking for a software engineering internship.
ACADEMIC BACKGROUND
Bachelor of Computer Science (Hons), University of Example Technology, 2022 - 2026
TECHNICAL SKILLS
Python, JavaScript, SQL, Flask, React, Git
WORK EXPERIENCE
Software Intern, Nexora Digital, Jun 2025 - Aug 2025
- Built a Flask API used by three teams
"""

COURSE_LIST = """RELEVANT COURSES
CSC1013 Programming Fundamentals
CSC2013 Data Structures and Algorithms
CSC2023 Database Systems
CSC2033 Web Programming
CSC3013 Software Engineering
"""


class ResultSlipAndCertificateTests(unittest.TestCase):
    def test_result_slip_without_the_word_transcript_is_refused(self):
        verdict = app_module.assess_resume_document(RESULTS_SLIP)
        self.assertFalse(verdict["is_resume"])
        self.assertIn("results_table", verdict["non_resume_signals"])
        # The printed name alone does not make it a resume.
        self.assertFalse(verdict["has_contact"])

    def test_exam_certificate_is_refused(self):
        verdict = app_module.assess_resume_document(EXAM_CERTIFICATE)
        self.assertFalse(verdict["is_resume"])
        self.assertIn("certificate", verdict["non_resume_signals"])

    def test_resume_with_longer_headings_passes_even_with_a_course_list(self):
        verdict = app_module.assess_resume_document(RESUME)
        self.assertTrue(verdict["is_resume"])
        self.assertTrue({"education", "skills", "experience"}.issubset(verdict["sections"]))
        with_courses = app_module.assess_resume_document(RESUME + COURSE_LIST)
        self.assertIn("results_table", with_courses["non_resume_signals"])
        self.assertTrue(with_courses["is_resume"])

    def test_headings_with_extra_words_count_but_result_words_do_not(self):
        for line, section in (
            ("ACADEMIC BACKGROUND", "education"),
            ("TECHNICAL SKILLS", "skills"),
            ("Key Accomplishments", "achievements"),
            ("Core Strengths", "skills"),
        ):
            with self.subTest(line=line):
                self.assertEqual(app_module.detect_loose_resume_heading(line), section)
        for line in ("EXAMINATION RESULTS", "Semester 1 Results", "SUBJECT GRADE", "MATA PELAJARAN", "Total Credits"):
            with self.subTest(line=line):
                self.assertEqual(app_module.detect_loose_resume_heading(line), "")

    def test_course_codes_are_told_apart_from_dates_and_exam_years(self):
        pattern = app_module.RESUME_COURSE_ROW_PATTERN
        for line in ("CSC2013 Data Structures 3 A", "CSC 1013 Programming 3 A", "MTH1013 Discrete Mathematics 3 A-", "AZ-900 Azure Fundamentals"):
            with self.subTest(line=line):
                self.assertTrue(pattern.match(line))
        for line in ("SPM 2019 9A", "JAN 2024 - MAR 2025", "JAN2024 Intern", "Jun 2023 - Aug 2023", "UTS 2022 - 2026", "CGPA 3.68", "TEL 0123456789"):
            with self.subTest(line=line):
                self.assertFalse(pattern.match(line))


class PhoneNumberTests(unittest.TestCase):
    def test_ic_number_is_never_read_as_the_phone(self):
        self.assertEqual(app_module.extract_resume_phone("ALEX LIM\n990101-13-5678\nalexlim@example.com", "alexlim@example.com"), "")
        self.assertEqual(app_module.extract_resume_phone("ALEX LIM\nIC No: 990101-13-5678\nPhone: 012-345 6789", ""), "012-345 6789")
        self.assertEqual(app_module.extract_resume_phone("ALEX LIM\nPhone: +60 12-345 6789\n990101-13-5678", ""), "+60 12-345 6789")


class FileCheckEndpointTests(unittest.TestCase):
    def setUp(self):
        app_module.app.config.update(TESTING=True, SECRET_KEY="file-check-endpoint-secret")
        self.client = app_module.app.test_client()

    def post(self, filename="resume.pdf", data=b"%PDF-1.4 fictional"):
        return self.client.post(
            "/check-resume-file",
            data={"resume_file": (io.BytesIO(data), filename)},
            content_type="multipart/form-data",
        )

    def check(self, text=None, error=None, filename="resume.pdf"):
        extractor = patch.object(
            app_module,
            "extract_resume_text",
            side_effect=error,
            return_value=(text, {"file_type": "pdf"}),
        )
        with patch.object(app_module, "get_authenticated_session_user", return_value={"id": 7}), extractor as extract:
            response = self.post(filename)
        return response, extract

    def test_signed_out_users_cannot_check_files(self):
        with patch.object(app_module, "get_authenticated_session_user", return_value=None):
            response = self.post()
        self.assertEqual(response.status_code, 401)

    def test_unsupported_file_types_are_refused(self):
        response, extract = self.check("anything", filename="resume.docx")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["detail"], "Only PDF, PNG, JPG, or JPEG resumes are supported")
        extract.assert_not_called()

    def test_letter_is_refused_with_the_resume_message(self):
        response, _ = self.check(RESULTS_SLIP)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"is_resume": False, "reason": "not_a_resume", "detail": app_module.NOT_A_RESUME_MESSAGE},
        )

    def test_resume_is_accepted(self):
        response, extract = self.check(RESUME)
        self.assertEqual(response.get_json(), {"is_resume": True, "reason": "", "detail": ""})
        extract.assert_called_once()

    def test_unreadable_files_explain_what_to_do(self):
        response, _ = self.check("")
        self.assertEqual(response.get_json()["reason"], "unreadable")
        self.assertEqual(response.get_json()["detail"], app_module.resume_without_text_message("pdf"))
        response, _ = self.check(error=ValueError("The PDF could not be read."))
        self.assertEqual(
            response.get_json(),
            {"is_resume": False, "reason": "unreadable", "detail": "The PDF could not be read."},
        )

    def test_analysis_still_refuses_other_documents(self):
        with (
            patch.object(app_module, "get_authenticated_session_user", return_value={"id": 7}),
            patch.object(app_module, "extract_resume_text", return_value=(EXAM_CERTIFICATE, {"file_type": "png"})),
            patch.object(app_module, "persist_analysis") as persist,
        ):
            response = self.client.post(
                "/analyze-file",
                data={"resume_file": (io.BytesIO(b"fictional image"), "certificate.png")},
                content_type="multipart/form-data",
            )
        self.assertEqual(response.status_code, 422)
        persist.assert_not_called()


class ResumeTextCacheTests(unittest.TestCase):
    def setUp(self):
        app_module._resume_text_cache.clear()
        self.config = patch.dict(app_module.app.config, {"TESTING": True, "RESUME_TEXT_CACHE_IN_TESTS": True})
        self.config.start()

    def tearDown(self):
        self.config.stop()
        app_module._resume_text_cache.clear()

    @staticmethod
    def upload(data: bytes, filename="resume.pdf") -> FileStorage:
        return FileStorage(stream=io.BytesIO(data), filename=filename)

    def test_same_file_is_read_once_and_left_ready_to_save(self):
        with patch.object(app_module, "extract_resume_text", return_value=(RESUME, {"file_type": "pdf"})) as extract:
            first = self.upload(b"%PDF same bytes")
            text, info = app_module.extract_resume_text_cached(first, first.filename)
            info["file_type"] = "changed by the caller"
            second = self.upload(b"%PDF same bytes")
            again, again_info = app_module.extract_resume_text_cached(second, second.filename)
        self.assertEqual(extract.call_count, 1)
        self.assertEqual((text, again), (RESUME, RESUME))
        self.assertEqual(again_info, {"file_type": "pdf"})
        self.assertEqual(second.stream.tell(), 0)

    def test_other_files_and_unreadable_files_are_read_again(self):
        with patch.object(app_module, "extract_resume_text", return_value=(RESUME, {"file_type": "pdf"})) as extract:
            for data in (b"%PDF one", b"%PDF two"):
                upload = self.upload(data)
                app_module.extract_resume_text_cached(upload, upload.filename)
        self.assertEqual(extract.call_count, 2)
        with patch.object(app_module, "extract_resume_text", side_effect=ValueError("unreadable")) as extract:
            for _ in range(2):
                upload = self.upload(b"%PDF unreadable")
                with self.assertRaises(ValueError):
                    app_module.extract_resume_text_cached(upload, upload.filename)
        self.assertEqual(extract.call_count, 2)

    def test_cache_keeps_a_few_recent_files_only(self):
        with patch.object(app_module, "extract_resume_text", return_value=(RESUME, {"file_type": "pdf"})):
            for number in range(app_module.RESUME_TEXT_CACHE_SIZE + 5):
                upload = self.upload(b"PDF file " + str(number).encode("ascii"))
                app_module.extract_resume_text_cached(upload, upload.filename)
        self.assertEqual(len(app_module._resume_text_cache), app_module.RESUME_TEXT_CACHE_SIZE)

    def test_tests_skip_the_cache_unless_they_ask_for_it(self):
        with patch.dict(app_module.app.config, {"RESUME_TEXT_CACHE_IN_TESTS": False}):
            with patch.object(app_module, "extract_resume_text", return_value=(RESUME, {"file_type": "pdf"})) as extract:
                for _ in range(2):
                    upload = self.upload(b"%PDF same bytes")
                    app_module.extract_resume_text_cached(upload, upload.filename)
        self.assertEqual(extract.call_count, 2)


class UploadWindowTests(unittest.TestCase):
    def test_file_is_checked_before_analyse_opens(self):
        self.assertIn("checkSelectedResumeFile(file);", HOME)
        self.assertIn("fetch(`${API_BASE_URL}/check-resume-file`", HOME)
        self.assertIn(
            'startEvaluationBtn.disabled = isAnalyzing || !selectedPdfFile || resumeCheckState === "checking" || resumeCheckState === "refused";',
            HOME,
        )
        # Pressing Enter or a stale click cannot start the analysis either.
        self.assertIn('if (resumeCheckState === "checking" || resumeCheckState === "refused") {', HOME)
        self.assertIn('showSelectedResumeStatus("Checking the file...", "checking");', HOME)
        self.assertIn('showSelectedResumeStatus("Ready to analyze: " + selectedPdfFileName, "ready");', HOME)
        # A file removed or replaced mid-check cancels the old check.
        self.assertIn("if (runId !== resumeCheckRunId) return;", HOME)

    def test_messages_have_malay_translations(self):
        self.assertIn('"Checking the file...": "Menyemak fail..."', COMMON)
        self.assertIn("[/^Ready to analyze: (.+)$/, (match) => `Sedia untuk dianalisis: ${match[1]}`]", COMMON)
        for extension in ("pdf", "png"):
            with self.subTest(extension=extension):
                self.assertIn(json.dumps(app_module.resume_without_text_message(extension)) + ": ", COMMON)


class TemplateCatalogueTests(unittest.TestCase):
    def setUp(self):
        self.client = app_module.app.test_client()

    def catalogue(self):
        response = self.client.get("/resume-templates")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Cache-Control"], "public, max-age=3600")
        return response.get_json()

    def test_every_field_has_three_templates(self):
        catalogue = self.catalogue()
        self.assertEqual(len(catalogue["fields"]), 12)
        self.assertEqual(len(catalogue["templates"]), 36)
        self.assertEqual(len({template["id"] for template in catalogue["templates"]}), 36)
        for field in catalogue["fields"]:
            templates = [template for template in catalogue["templates"] if template["field"] == field["id"]]
            with self.subTest(field=field["id"]):
                self.assertEqual([template["level"] for template in templates], ["intern", "graduate", "experienced"])
                self.assertEqual([template["style"] for template in templates], ["classic", "modern", "compact"])

    def test_each_template_is_a_one_column_word_file_matching_its_preview(self):
        for template in self.catalogue()["templates"]:
            with self.subTest(template=template["id"]):
                response = self.client.get("/resume-templates/" + template["id"] + ".docx")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.mimetype, app_module.DOCX_MIMETYPE)
                self.assertIn("filename=" + template["file_name"], response.headers["Content-Disposition"])
                document = zipfile.ZipFile(io.BytesIO(response.data)).read("word/document.xml").decode("utf-8")
                # No tables, pictures or columns: an ATS reads it top to bottom.
                for layout in ("<w:tbl", "<w:drawing", "<w:cols w:num"):
                    self.assertNotIn(layout, document)
                text = "".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", document))
                for _, line, right in template["lines"]:
                    self.assertIn(escape(line), text)
                    self.assertIn(escape(right), text)
                self.assertNotIn("Resume Worded", text)

    def test_unknown_templates_are_not_found_and_the_old_link_still_works(self):
        for path in ("/resume-templates/unknown-intern.docx", "/resume-templates/software-engineer-senior.docx"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)
        with self.assertRaises(KeyError):
            resume_template.build_resume_template_docx("unknown-intern")
        old = self.client.get("/resume-template.docx")
        self.assertEqual(old.status_code, 200)
        self.assertEqual(old.data, resume_template.build_resume_template_docx("software-engineer-intern"))


class TemplatesSectionTests(unittest.TestCase):
    def test_home_page_has_a_templates_section_with_field_tabs(self):
        self.assertIn('<section class="career-section career-templates-section" id="resume-templates" aria-labelledby="templates-heading">', HOME)
        self.assertIn('<div class="career-templates-tabs" id="templateFieldTabs" role="tablist" aria-label="Fields"></div>', HOME)
        self.assertIn('<div class="career-templates-grid" id="templateCards" role="tabpanel" aria-labelledby="templates-heading">', HOME)
        # The header links to it after Resume draft (on phones from the menu, with an icon).
        self.assertRegex(
            HOME,
            r'<a href="#resume-draft-preview">.*?<span>Resume draft</span></a>\n      <a href="#resume-templates"><svg class="site-menu-icon"[^>]*>.*?</svg><span>Templates</span></a>',
        )
        # The templates load when the section comes near, from the API host.
        self.assertIn('fetch(API_BASE_URL + "/resume-templates", { credentials: "same-origin" })', HOME)
        self.assertIn('rootMargin: "900px 0px"', HOME)
        self.assertIn('link.href = API_BASE_URL + "/resume-templates/" + encodeURIComponent(template.id) + ".docx";', HOME)
        # Previews are written as text only and are not translated (the files are English).
        self.assertIn('frame.setAttribute("data-no-translate", "");', HOME)
        self.assertIn("line.textContent = value;", HOME)
        self.assertNotIn("paper.innerHTML", HOME)

    def test_draft_example_button_opens_the_templates(self):
        self.assertIn('<a class="career-draft-download" href="#resume-templates">', HOME)
        self.assertIn(" Download a template</a>", HOME)
        self.assertNotIn("Download PDF</span>", HOME)
        self.assertIn("a.career-draft-download { text-decoration: none; }", HOME)

    def test_phones_scroll_the_fields_and_templates_sideways(self):
        phone_css = HOME_LIGHT_CSS[HOME_LIGHT_CSS.index("/* Phones: the fields and the three templates scroll sideways. */"):]
        self.assertIn(".career-templates-tabs { flex-wrap: nowrap; overflow-x: auto;", phone_css)
        # The snap keeps the 16px page edge before the first card.
        self.assertIn(".career-templates-grid { display: flex; gap: 14px; margin: 0 -16px; padding: 4px 16px 12px; overflow-x: auto; scroll-snap-type: x mandatory; scroll-padding-inline: 16px;", phone_css)
        self.assertIn(".career-template-card { flex: 0 0 78%; scroll-snap-align: start; }", phone_css)

    def test_template_pages_stay_white_in_dark_mode(self):
        self.assertIn('".career-template-frame", ".career-template-paper"', DARK_TOOL)
        self.assertIn('html[data-theme="dark"] .career-template-paper{background-image:none;background-color:#fff;color:#1f2937}', HOME)
        self.assertIn('html[data-theme="dark"] .career-templates-tabs button{', HOME)

    def test_labels_have_malay_translations(self):
        for english, malay in (
            ("Templates", "Templat"),
            ("Resume templates", "Templat resume"),
            ("Download Word", "Muat turun Word"),
            ("Download a template", "Muat turun templat"),
            ("Loading templates...", "Memuatkan templat..."),
            ("Templates could not be loaded.", "Templat tidak dapat dimuatkan."),
            ("Internship", "Latihan industri"),
            ("Fresh graduate", "Graduan baharu"),
            ("Experienced", "Berpengalaman"),
            ("Classic layout", "Susun atur klasik"),
        ):
            with self.subTest(english=english):
                self.assertIn(f'"{english}": "{malay}"', COMMON)
        for field in resume_template.list_resume_templates()["fields"]:
            with self.subTest(field=field["label"]):
                self.assertIn('    "' + field["label"] + '": "', COMMON)


class FooterAndSampleTests(unittest.TestCase):
    def test_templates_link_sits_under_explore_on_both_pages(self):
        self.assertIn('<a href="analysis_result.html?sample=1">Full sample report</a>\n        <a href="#resume-templates">Resume templates</a>', HOME)
        self.assertIn(
            '<a href="analysis_result.html?sample=1">Full sample report</a>\n        <a href="home_page.html#resume-templates">Resume templates</a>',
            REPORT,
        )
        for page in (HOME, REPORT):
            self.assertNotIn("data-resume-template-link", page)
        self.assertNotIn("Resume template (Word)", COMMON)

    def test_sample_area_keeps_one_link_and_one_short_line(self):
        sample = HOME[HOME.index('id="sample-results"'):HOME.index('<section', HOME.index('id="sample-results"'))]
        self.assertEqual(sample.count('href="analysis_result.html?sample=1"'), 1)
        self.assertIn('<p class="career-phone-note">The same sections your own report shows, with fictional data.</p>', sample)
        self.assertIn(".career-sample-copy > p.career-phone-note { display: block; max-width: 40ch; }", HOME_LIGHT_CSS)
        # The score card still says what the score is not.
        self.assertIn("<p>Evidence match and ATS feedback. Not a hiring probability.</p>", sample)
        self.assertIn("This is fictional sample data, never an analysis of your resume.", sample)
        for removed in ("career-sample-caveat", "career-sample-source", "View full report"):
            self.assertNotIn(removed, HOME)


if __name__ == "__main__":
    unittest.main()
