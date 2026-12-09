"""Files that share words with resumes (application forms, learning guides,
job adverts, course outlines, company profiles, event posters and reports)
are refused; the refusal message is short; repeated lines are gone from the
home page and upload window; the templates section moves on its own.

All names, numbers and documents here are fictional.
"""

from __future__ import annotations

import importlib
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


BACKEND_DIR = Path(__file__).resolve().parents[1]
WEB_DIR = BACKEND_DIR.parent
FRONTEND_DIR = WEB_DIR / "frontend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

with patch.dict(
    os.environ,
    {
        "APP_ENV": "testing",
        "FLASK_SECRET_KEY": "document-type-tests-only-secret-key-1234567890",
        "ACCURACY_TESTING_AUTO_EXPORT": "0",
    },
    clear=False,
):
    app_module = importlib.import_module("app")

HOME = (FRONTEND_DIR / "home_page.html").read_text(encoding="utf-8")
COMMON = (FRONTEND_DIR / "app_common.js").read_text(encoding="utf-8")
HOME_LIGHT_CSS = HOME[HOME.index("<style>"):HOME.index("</style>")]

# A company's internship form: resume headings, a phone and an email, but
# blanks, yes/no questions and a form declaration.
INTERNSHIP_FORM = """NEXORA DIGITAL SDN BHD
INTERNSHIP APPLICATION FORM
Please complete all sections in block letters.
PERSONAL PARTICULARS
Full Name: ALEX LIM WEI JIE
Date of Birth (DD/MM/YYYY): 01/01/1999
Email: alexlim@example.com
Phone: 012-345 6789
EDUCATION
University of Example Technology, Bachelor of Computer Science
SKILLS
Python, JavaScript
EXPERIENCE
Part-time tutor
PROJECTS
Smart parking app
Do you have your own transport? Yes / No
If yes, please specify: ____________
DECLARATION
I declare that the information given in this form is true and correct.
Signature: ____________ Date: ____________
"""

# A learning guide written for this test. A wrapped sentence leaves
# "projects," on its own line, which is not a heading.
LEARNING_GUIDE = """Frontend Developer Roadmap 2026
A step-by-step plan for new web developers
Phase 1: Foundations
In this phase you will learn how web pages are built with HTML and CSS.
Checkpoints:
Build a personal page and three small
projects,
then share them with a friend.
Phase 2: JavaScript
You will learn variables, loops and the DOM.
Glossary
DOM - the tree of elements on a page
Thanks for reading! Stay connected for the next part.
"""

COURSE_OUTLINE = """UNIVERSITY OF EXAMPLE TECHNOLOGY
COURSE OUTLINE
Course Code: CSC2013
Credit Hours: 3
Lecturer: Dr. Example Lecturer
Email: lecturer@example.edu.my
Synopsis
This course introduces data structures.
Course Learning Outcomes
CLO1 Explain basic data structures.
Transferable Skills
Problem solving and teamwork.
Assessment
Assignment 20%
Final Examination 50%
Week 1 - Arrays and lists
"""

JOB_ADVERT = """Junior Web Developer
Nexora Digital Sdn Bhd
Requirements:
Candidates must possess at least a Diploma in Computer Science.
At least 1 year of working experience in web development.
Skills: HTML, CSS, JavaScript
Experience: 1-2 years
Education: Diploma or Degree
Knowledge of React is an advantage.
Interested candidates may email their resume to jobs@example.com.
"""

COMPANY_PROFILE = """NEXORA DIGITAL SDN BHD
Company Profile
About Us
Nexora Digital is a web agency founded in 2015.
Our Services
Websites, mobile apps and online marketing.
Our Projects
Tourism portal and an online bakery shop.
Awards
Best Digital Agency 2022
Contact Us
Tel: 082-555 123 | hello@example.com
"""

EVENT_POSTER = """CODING BOOTCAMP 2026
Join us for two days of workshops!
Date: 12 March 2026
Time: 9.00 am - 5.00 pm
Venue: Dewan Example
WORKSHOPS
Python for beginners
Free admission, limited seats.
Register now at example.com/bootcamp
Contact: 012-345 6789
"""

INTERNSHIP_REPORT = """INTERNSHIP REPORT
Name: Alex Lim
Email: alexlim@example.com
Introduction
This report describes my internship at a software company.
Experience
I worked on the inventory module with the web team.
Projects
Inventory dashboard and stock alerts.
Skills
Laravel, MySQL and Git.
Conclusion
The internship improved my programming skills.
"""

# Resumes that carry a few of those words and must still pass.
MALAYSIAN_RESUME = """ALEX LIM WEI JIE
012-345 6789 | alexlim@example.com | Kuching, Sarawak
OBJECTIVE
Final year Computer Science student looking for an internship.
EDUCATION
Bachelor of Computer Science (Hons), University of Example Technology, 2023 - 2026
SKILLS
Python, JavaScript, SQL, Git
EXPERIENCE
Part-time Tutor, Example Tuition Centre, Jan 2024 - Dec 2024
Responsibilities:
- Taught Mathematics to Form 4 students
PROJECTS
Smart Parking App - Flutter and Firebase
PERSONAL DETAILS
Date of Birth: 01/01/1999
Marital Status: Single
Expected Salary: RM 3,000
REFERENCES
Dr. Example Lecturer, University of Example Technology, lecturer@example.edu.my
DECLARATION
I hereby declare that the information given above is true.
Date: ____________
"""

EXPERIENCED_RESUME = """MEI LING TAN
mltan@example.com | linkedin.com/in/example
PROFESSIONAL SUMMARY
Project manager with 8 years of experience in IT services.
WORK EXPERIENCE
Senior Project Manager, Example Sdn Bhd, 2019 - Present
- Managed our clients' cloud migration projects
- Led a team of 12 engineers; we delivered 15 projects on time
EDUCATION
Master of Business Administration, University of Example Technology, 2016
CERTIFICATIONS
PMP, Scrum Master
"""

LECTURER_CV = """DR. DANIEL WONG
Senior Lecturer, Faculty of Engineering
daniel.wong@example.edu.my | 082-123 456
EDUCATION
PhD in Electrical Engineering, University of Example Technology, 2015
EXPERIENCE
Senior Lecturer, University of Example Technology, 2018 - Present
- Course coordinator for Engineering Mathematics
PUBLICATIONS
Wong, D. (2021). A study of filters. Example Journal, 12(3), 45-60.
"""


def check(text: str) -> dict:
    return app_module.assess_resume_document(text)


class DocumentTypeTests(unittest.TestCase):
    def test_application_form_is_refused_even_with_resume_headings(self):
        result = check(INTERNSHIP_FORM)
        self.assertFalse(result["is_resume"])
        self.assertIn("application_form", result["non_resume_signals"])
        # Education, skills, experience and projects alone would have passed.
        self.assertGreaterEqual(len(set(result["sections"]) - {"other"}), 4)

    def test_learning_guide_is_refused(self):
        result = check(LEARNING_GUIDE)
        self.assertFalse(result["is_resume"])
        self.assertIn("guide", result["non_resume_signals"])

    def test_other_document_types_are_refused(self):
        cases = {
            "course_material": COURSE_OUTLINE,
            "job_posting": JOB_ADVERT,
            "company_profile": COMPANY_PROFILE,
            "event": EVENT_POSTER,
            "long_report": INTERNSHIP_REPORT,
        }
        for signal, text in cases.items():
            with self.subTest(signal=signal):
                result = check(text)
                self.assertFalse(result["is_resume"])
                self.assertIn(signal, result["non_resume_signals"])

    def test_resumes_with_a_few_of_those_words_still_pass(self):
        for name, text in (
            ("malaysian", MALAYSIAN_RESUME),
            ("experienced", EXPERIENCED_RESUME),
            ("lecturer", LECTURER_CV),
        ):
            with self.subTest(resume=name):
                result = check(text)
                self.assertTrue(result["is_resume"], result)
                self.assertFalse(
                    app_module.DECISIVE_NON_RESUME_SIGNALS.intersection(result["non_resume_signals"])
                )

    def test_a_wrapped_word_with_a_comma_is_not_a_heading(self):
        text = "Alex Lim\nalexlim@example.com\nI built three small\nprojects,\nand a blog.\n"
        self.assertNotIn("projects", check(text)["sections"])
        self.assertIn("projects", check(text.replace("projects,", "PROJECTS"))["sections"])

    def test_personal_details_and_references_alone_are_not_a_resume(self):
        text = """Alex Lim
alexlim@example.com
LANGUAGES
English, Malay
HOBBIES
Badminton
REFERENCES
Available on request
"""
        result = check(text)
        self.assertFalse(result["is_resume"])
        self.assertEqual(result["sections"], ["other"])

    def test_every_cue_group_is_decisive(self):
        names = {name for name, _needed, _cues in app_module.NON_RESUME_DOCUMENT_CUES}
        self.assertEqual(names, set(app_module.DECISIVE_NON_RESUME_SIGNALS))
        for name, needed, cues in app_module.NON_RESUME_DOCUMENT_CUES:
            with self.subTest(group=name):
                self.assertGreaterEqual(needed, 2)
                self.assertGreater(len(cues), needed)


class ShortRefusalMessageTests(unittest.TestCase):
    def test_message_is_short_and_the_same_everywhere(self):
        message = "This file does not look like a resume. Please upload your correct resume."
        self.assertEqual(app_module.NOT_A_RESUME_MESSAGE, message)
        self.assertIn('showSelectedResumeStatus(message || "' + message + '", "error");', HOME)
        self.assertIn(
            json.dumps(message) + ': "Fail ini tidak kelihatan seperti resume. Sila muat naik resume anda yang betul."',
            COMMON,
        )
        for page in (HOME, COMMON):
            self.assertNotIn("with your name, contact details and sections", page)


class RepeatedLinesRemovedTests(unittest.TestCase):
    def test_signed_in_line_under_the_hero_buttons_is_gone(self):
        self.assertNotIn("Signed in as", HOME)
        self.assertNotIn("You can now check your resume", HOME + COMMON)
        self.assertIn(
            'uploadHint.textContent = currentUser ? "" : "Sign in to securely analyze and save your resume. '
            'PDF, PNG, JPG, and JPEG are supported.";',
            HOME,
        )
        # An empty line takes no space; errors still show there.
        self.assertIn(".career-upload-hint:empty, #selectedRoleText:empty { display: none; }", HOME_LIGHT_CSS)
        self.assertIn('uploadHint.className = isError ? "career-upload-hint text-error" : "career-upload-hint";', HOME)

    def test_account_note_in_the_upload_window_is_gone(self):
        self.assertNotIn("Your account is required to analyze and save a resume", HOME + COMMON)
        self.assertNotIn("Only upload information you have permission to share", HOME + COMMON)
        guide = HOME[HOME.index('<aside class="career-modal-guide'):]
        guide = guide[:guide.index("</aside>")]
        self.assertIn("Review evidence and improvements in your report.", guide)
        self.assertNotIn("border-t", guide)

    def test_role_hint_is_empty_until_a_role_is_chosen(self):
        self.assertNotIn("Type a role or choose a popular market role", HOME + COMMON)
        self.assertIn('id="selectedRoleText"></p>', HOME)
        self.assertIn('selectedRoleText.textContent = "";', HOME)
        # The step still says it is optional, and a chosen role is still named.
        self.assertIn("Search an available role, enter your own, or skip this step.", HOME)
        self.assertIn('selectedRoleText.textContent = "Selected database role: " + roleName;', HOME)

    def test_role_count_has_a_malay_translation(self):
        self.assertIn('rolePickerMeta.textContent = databaseRoles.length + " roles available";', HOME)
        self.assertIn("[/^(\\d+) roles available$/, (match) => `${match[1]} peranan tersedia`]", COMMON)


class LiveTemplatesTests(unittest.TestCase):
    def test_cards_rise_in_and_pages_write_themselves(self):
        for keyframes in ("careerTemplateCardIn", "careerTemplateLineIn", "careerTemplateScan", "careerTemplateTimer"):
            with self.subTest(keyframes=keyframes):
                self.assertIn("@keyframes " + keyframes + " ", HOME_LIGHT_CSS)
        self.assertIn('card.style.setProperty("--card-index", String(index || 0));', HOME)
        self.assertIn('line.style.setProperty("--line-index", String(Math.min(index, 50)));', HOME)
        self.assertIn("var(--card-index, 0) * 120ms + 220ms + var(--line-index, 0) * 16ms", HOME_LIGHT_CSS)

    def test_fields_change_on_their_own_until_the_visitor_takes_over(self):
        self.assertIn('if (event.animationName !== "careerTemplateTimer"', HOME)
        self.assertIn(
            '["pointerdown", "keydown"].forEach((type) => section.addEventListener(type, stopAutoPlay, { passive: true }));',
            HOME,
        )
        # Hovering pauses the timer; off screen it does not run.
        self.assertIn(".career-templates-section.is-auto:hover .career-templates-tabs button[aria-selected=\"true\"]::after", HOME_LIGHT_CSS)
        self.assertIn('section.classList.toggle("is-auto", onScreen && !autoStopped);', HOME)
        self.assertIn("keepTabInView(next);", HOME)

    def test_reduced_motion_keeps_the_templates_still(self):
        script = HOME[HOME.index("(function setUpResumeTemplates()"):]
        guard = script.index('if (!("IntersectionObserver" in window) || reduceMotion.matches) return;')
        self.assertLess(guard, script.index('grid.classList.add("is-waiting");'))
        reduced = HOME_LIGHT_CSS[HOME_LIGHT_CSS.rindex("@media (prefers-reduced-motion: reduce)"):]
        self.assertIn(".career-templates-grid.is-waiting .career-template-card { opacity: 1; }", reduced)
        self.assertIn(".career-template-paper > p", reduced)
        self.assertIn(".career-templates-tabs button::after { animation: none !important; }", reduced)

    def test_hover_lift_only_on_devices_that_hover(self):
        hover = HOME_LIGHT_CSS[HOME_LIGHT_CSS.index("@media (hover: hover) {\n            .career-template-frame"):]
        self.assertIn(".career-template-card:hover .career-template-frame { transform: translateY(-6px);", hover[:600])


if __name__ == "__main__":
    unittest.main()
