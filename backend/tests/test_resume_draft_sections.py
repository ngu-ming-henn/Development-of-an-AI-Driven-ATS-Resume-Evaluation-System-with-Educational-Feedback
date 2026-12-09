"""Generated resume drafts keep the student's own sections: schools and SPM,
skill rows, project roles, competitions, activities, availability and spoken
languages, without PDF spacing artefacts. All resume text is fictional."""

from __future__ import annotations

import importlib
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

with patch.dict(
    os.environ,
    {
        "APP_ENV": "testing",
        "FLASK_SECRET_KEY": "resume-draft-sections-tests-only-secret-key-value-1234567890",
        "ACCURACY_TESTING_AUTO_EXPORT": "0",
    },
    clear=False,
):
    app_module = importlib.import_module("app")


JOB_DESCRIPTION = "Software engineer building web applications with Python, SQL and REST APIs."

# Text as pypdf gives it for a Word resume: bullet glyphs become a blank line.
FULL_STACK_RESUME = """DANIEL ONG WEI MING
Full Stack Developer Intern
012-3456789 | daniel.ong.example@gmail.com | Sibu, Sarawak | linkedin.com/in/daniel-ong-
example
PROFESSIONAL SUMMARY
Computer Science undergraduate with hands-on experience building full stack web and mobile
applications using React, Node.js and Firebase. Comfortable with REST APIs, relational
databases and Git-based team workflows.
TECHNICAL SKILLS
Languages: JavaScript, TypeScript, Python, Java, SQL
Frameworks: React, Node.js, Express.js, Flutter
Databases: MySQL, Firebase, MongoDB
Tools: Git, GitHub, Docker, Postman, Figma
PROJECTS
Campus Food Ordering Web App | React, Node.js, MySQL | 2025

 Built a responsive ordering website that lets students browse stall menus, place orders
and track pickup status.

 Designed REST APIs with Express.js and a normalised MySQL schema for orders,
menus and payments.
FINAL YEAR PROJECT (FYP)
Vision-Based Student Attention Classification via Facial Feature Extraction | 2026 -
Present

 Exploring attention classification from facial and body cues in classroom video data.

 Evaluating machine learning models including Random Forest, SVM, and XGBoost for
classification accuracy and cross-dataset generalisation.
EDUCATION
University of Technology Sarawak (UTS) | 2023 - Present
Bachelor of Computer Science (Hons), School of Computing and Creative Media | Current
CGPA: 3.13
Foundation in Art | 2022 - 2023

SMK Taman Jaya, Sarawak | 2017 - 2022
Malaysian Certificate of Education (SPM)
HACKATHON & ACTIVITIES
Sibu Hack Weekend 2026 - Participant (Theme: Smart City) | 2026

 Contributed to a proposed smart parking software architecture combining CCTV-based
licence plate recognition with automated parking payment.
"""

TESTER_RESUME = """TAN WEI JIE
System Tester Intern
tanweijie.example@gmail.com | 011-2345 6789 | Sibu, Sarawak
PROFESSIONAL SUMMARY
Second-year Computer Science student with practical experience in Python, Flutter, Pandas, SQLite, and
Git/GitHub, and eager to contribute to software quality assurance, functional verification, defect
documentation, and system reliability testing.
EDUCATION
University of Technology Sarawak (UTS) Expected Graduation: November 2027
Computer System
Relevant Coursework: Web Technology, Data Analytics, Embedded Systems
Internship Availability: March 2027 - August 2027 (24 Weeks)
TECHNICAL SKILLS
Category Technologies & Tools
Programming Languages Python
Frameworks & Libraries Flutter, Pandas
Databases & Tools SQLite, Git / GitHub, VS Code, Jupyter Notebook
ACADEMIC PROJECTS
Mobile Inventory Tracking Application Flutter, SQLite
Developed a lightweight mobile inventory tracker with local SQLite storage for item entry, updates, and
search queries.
Performed functional and boundary testing across input forms, verifying data persistence and resolving
UI layout defects.
LANGUAGES
Language Proficiency
Mandarin Fluent (Spoken & Written)
English Basic Working Proficiency
Bahasa Melayu Basic Working Proficiency
"""

# A Canva-style two-column resume: the sidebar comes first and the town and
# dates printed on the right are glued onto the school and qualification.
CANVA_RESUME = """CONTACT
+6012 345 6789
wilsontan.example@gmail.com
No 12, Taman Example 3, 93250 Kuching
SKILLS
Hard Skills

 Visual Studio Code

 Android Studio

 Java

 Python
Soft Skills

 Teamwork

 Time Management
LANGUAGES

 English

 Chinese

 Malay
Wilson Tan Kah Wei
PROFESSIONAL SUMMARY
Motivated third-year Computer Science student at the University of Technology, Sarawak with experience
using Java, Python, Visual Studio Code and Android Studio through coursework and academic projects.
Seeking an internship to apply programming knowledge, contribute to team projects and develop pratical
skills in software development.
EDUCATION
University of Technology SarawakSibu, Sarawak
Bachelor of Computer Science2024 - PRESENT

 GPA: 3.14
University of Technology SarawakSibu, Sarawak
Foundation Studies in Arts2022 - 2023

 GPA: 3.28
SMK Sungai ExampleKuching, Sarawak
Art Stream2017 - 2022

 Recognition: Archieved 2 A 3 B 3 C 1 E in Malaysia Certification of Education (SPM)
PROJECTS / ACADEMIC WORKS

 NutriFit: A mobile application for smart recipe scaling and adherence tracking to support fitness goals.

 Farm Crop Management: A mobile application to help farmers manage their farm more easily.
WORK EXPERIENCE
Promoter (Part-time)

 Provided customer service and assisted with product information.
AVAILABILITY & GRADUATION
Available for Internship: March 2027
Expected Graduation: September 2027
"""

CYBER_RESUME = """CHONG KAI XIN
GRADUATING STUDENT | BACHELOR OF COMPUTER SCIENCE (HONS)
Email: chongkx.example@gmail.com | Linkedin | Expected Internship Date: March 2027 (six month)
| Expected Graduation Date: September 2027
PROFESSIONAL SUMMARY
A computer science student with a strong interest in cybersecurity and information security.
EDUCATIONAL BACKGROUND

 FOUNDATION IN ART
o Universoty of Technology Sarawak | September 2022 - September 2023

 BACHELOR OF COMPUTER SCIENCE (HONS)
o Universoty of Technology Sarawak | February 2024 - September 2027
PROJECTS

 REAL-TIME DEEPFAKE DETECTION FOR VIDEO CONFERENCING
o Final Year Project | Individual Project

 Developed a desktop-based deepfake detection application designed to help
university students identify potential AI-generated face manipulation during
online video conferencing sessions, particularly when using Google Meet.

 FITZO
o Virtual Clothing Fit & Styling App | Group Project

 Developed a virtual clothing fit and styling app concept to address online
shoppers' difficulties in choosing clothing sizes, visualizing fit, and reducing
costly returns, particularly in Sarawak.
COMPETITIONS | HACKATHONS

 YANTAI FRIENDLY COMPETITION (CTF) 2025
o Cybersecurity challenges involving Cryptography, Network Security, and Reverse
Engineering

 Won 3 rd Prize among 38 participants

 TALENTBANK TECH HACKATHON 2026
o Developed a web application prototype connecting job seekers, companies, and
universities through recruitment and employment management features

 shortlisted among the Top 80 teams across Asia (1,000+ participants), with a
certificate of recognition.
SKILLS

 Programming Languages:

 Python, C++, C#, JavaScript.

 Databases:

 SQLite, MySQL, Firebase.

 Soft Skills:

 Analytical Thinking, Attention to Detail, Teamwork, Communication, Time Management,
Adaptability.
LEADERSHIP & ACTIVITIES

 Treasurer, UTS Photography and Videography Club | 2025
o Served as club treasurer and contributed to club administration.
CERTIFICATIONS AND AWARDS

 Talentbank Tech Hackathon 2026 - Finalist (Top 80)
"""


def build_draft(resume_text: str) -> dict:
    analysis = app_module.build_analysis_payload(
        resume_text, JOB_DESCRIPTION, "resume.pdf", None, "Software Engineer", {}
    )
    return app_module.build_generated_resume_payload(analysis, resume_text, "Software Engineer", "")


def skill_rows(draft: dict) -> dict[str, list[str]]:
    return {group["label"]: group["items"] for group in draft["sections"]["skill_groups"]}


class EducationTests(unittest.TestCase):
    def test_school_spm_foundation_and_university_are_all_kept(self):
        education = build_draft(FULL_STACK_RESUME)["sections"]["education_entries"]

        self.assertEqual(
            [(entry["credential"], entry["institution"], entry["dates"]) for entry in education],
            [
                (
                    "Bachelor of Computer Science (Hons)",
                    "University of Technology Sarawak (UTS), School of Computing and Creative Media",
                    "2023 - Present",
                ),
                # The university printed once above both qualifications applies to the foundation too.
                ("Foundation in Art", "University of Technology Sarawak (UTS)", "2022 - 2023"),
                ("Malaysian Certificate of Education (SPM)", "SMK Taman Jaya, Sarawak", "2017 - 2022"),
            ],
        )
        self.assertEqual(education[0]["grade"], "CGPA: 3.13")

    def test_spm_is_education_not_a_certification(self):
        draft = build_draft(FULL_STACK_RESUME)
        self.assertEqual(draft["sections"]["certifications"], [])
        self.assertNotIn("CERTIFICATIONS", draft["plain_text"])

    def test_programme_named_without_bachelor_is_the_qualification(self):
        education = build_draft(TESTER_RESUME)["sections"]["education_entries"]

        self.assertEqual(len(education), 1)
        self.assertEqual(education[0]["credential"], "Computer System")
        self.assertEqual(education[0]["institution"], "University of Technology Sarawak (UTS)")
        self.assertEqual(education[0]["dates"], "Expected graduation: November 2027")
        # The availability line belongs in the summary, not under the degree.
        self.assertFalse(any("Internship" in detail for detail in education[0]["details"]))

    def test_right_column_town_and_year_are_separated(self):
        education = build_draft(CANVA_RESUME)["sections"]["education_entries"]

        self.assertEqual(
            [(entry["credential"], entry["institution"], entry["dates"], entry["grade"]) for entry in education],
            [
                ("Bachelor of Computer Science", "University of Technology Sarawak, Sibu, Sarawak", "2024 - Present", "GPA: 3.14"),
                ("Foundation Studies in Arts", "University of Technology Sarawak, Sibu, Sarawak", "2022 - 2023", "GPA: 3.28"),
                ("Art Stream", "SMK Sungai Example, Kuching, Sarawak", "2017 - 2022", ""),
            ],
        )
        self.assertEqual(
            education[2]["details"],
            ["Recognition: Achieved 2A 3B 3C 1E in Malaysia Certification of Education (SPM)."],
        )

    def test_capitals_and_misspelt_university_are_tidied(self):
        education = build_draft(CYBER_RESUME)["sections"]["education_entries"]

        self.assertEqual(
            [(entry["credential"], entry["institution"]) for entry in education],
            [
                ("Bachelor of Computer Science (Hons)", "University of Technology Sarawak"),
                ("Foundation in Art", "University of Technology Sarawak"),
            ],
        )

    def test_malay_school_names_campus_pngk_and_muet(self):
        text = (
            "ACADEMIC HISTORY\n"
            "Diploma in Computer Science September 2024 - Present\n"
            "Universiti Example Malaysia (UEM)\n\n"
            "Kota Samarahan Campus, Sarawak\n\n"
            "PNGK: 3.36\n"
            "Malaysian University English Test (MUET) Band 4\n\n"
            "Sijil Pelajaran Malaysia (SPM) Jan 2019 - March 2024\n"
            "Sek. Men. Kebangsaan Example Town\n"
        )
        education = app_module.parse_structured_resume_sections(text)["education"]

        self.assertEqual(
            [(entry["credential"], entry["institution"], entry["grade"]) for entry in education],
            [
                ("Diploma in Computer Science", "Universiti Example Malaysia (UEM), Kota Samarahan Campus, Sarawak", "PNGK: 3.36"),
                ("Sijil Pelajaran Malaysia (SPM)", "Sek. Men. Kebangsaan Example Town", ""),
            ],
        )
        # MUET is a detail of the diploma, not another university.
        self.assertEqual(education[0]["details"], ["Malaysian University English Test (MUET) Band 4."])

    def test_tilde_ranges_leading_years_and_date_line_leftovers(self):
        text = (
            "EDUCATION\n"
            "BACHELOR DEGREE OF COMPUTER SCIENCE\n"
            "Universiti Example Malaysia (UEM), Example Town\n"
            "2024.Now | CGPA 3.48 (8 Semesters)\n\n"
            "DIPLOMA IN COMPUTER SCIENCE\n"
            "Universiti Example Malaysia (UEM), Example Town\n"
            "2020 ~ 2022 | CGPA 3.34\n\n"
            "SIJIL PELAJARAN MALAYSIA (SPM)\n"
            "2016 | SMK Example Town\n"
        )
        education = app_module.parse_structured_resume_sections(text)["education"]

        self.assertEqual(
            [(entry["credential"], entry["institution"], entry["dates"]) for entry in education],
            [
                ("Bachelor Degree of Computer Science", "Universiti Example Malaysia (UEM), Example Town", ""),
                ("Diploma in Computer Science", "Universiti Example Malaysia (UEM), Example Town", "2020 - 2022"),
                ("Sijil Pelajaran Malaysia (SPM)", "SMK Example Town", "2016"),
            ],
        )

    def test_school_is_kept_when_the_education_section_cannot_be_split(self):
        # Two columns printed side by side: `EDUCATION SKILLS` and interleaved lines.
        text = (
            "NUR EXAMPLE\nnur.example@gmail.com | 012-345 6789\n"
            "EDUCATION SKILLS\n"
            "Diploma in Information Technology * Teamwork\n"
            "Politeknik Example | Expected Graduation: 2027 * Time Management\n"
            "Sijil Pelajaran Malaysia (SPM)\n"
            "SMK Example, Example Town, Sarawak | 2023\n"
            "PROJECTS\nCampus Event App\n"
            "Built a mobile app for students to register for campus events using Flutter and Firebase.\n"
        )
        education = build_draft(text)["sections"]["education"]
        self.assertIn("Sijil Pelajaran Malaysia (SPM) - SMK Example, Example Town, Sarawak (2023).", education)

    def test_school_level_lines_prefer_the_qualification_over_a_passing_mention(self):
        lines = app_module.extract_school_level_education_lines(
            "SPM leaver seeking an internship\n"
            "MALAYSIAN CERTIFICATE OF EDUCATION (SPM)\n"
            "2016 | SMK Example Town\n"
            "Example High School\n2012 - 2014\nUnified Examination Certificate (UEC)\n"
        )
        self.assertEqual(
            lines,
            [
                "Malaysian Certificate of Education (SPM) - SMK Example Town (2016).",
                "Unified Examination Certificate (UEC) - Example High School (2012 - 2014).",
            ],
        )

    def test_town_comma_needs_a_full_school_name(self):
        add_comma = app_module.add_education_town_comma
        self.assertEqual(add_comma("Universiti Malaysia Sarawak Kota Samarahan, Sarawak"), "Universiti Malaysia Sarawak, Kota Samarahan, Sarawak")
        self.assertEqual(add_comma("Politeknik Mukah, Sarawak"), "Politeknik Mukah, Sarawak")
        self.assertEqual(add_comma("SMK Sibu, Sarawak"), "SMK Sibu, Sarawak")


class SkillTests(unittest.TestCase):
    def test_labelled_rows_are_kept_as_printed(self):
        self.assertEqual(
            skill_rows(build_draft(FULL_STACK_RESUME)),
            {
                "Languages": ["JavaScript", "TypeScript", "Python", "Java", "SQL"],
                "Frameworks": ["React", "Node.js", "Express.js", "Flutter"],
                "Databases": ["MySQL", "Firebase", "MongoDB"],
                "Tools": ["Git", "GitHub", "Docker", "Postman", "Figma"],
            },
        )

    def test_table_rows_without_colons(self):
        rows = skill_rows(build_draft(TESTER_RESUME))
        self.assertEqual(rows["Programming Languages"], ["Python"])
        self.assertEqual(rows["Frameworks & Libraries"], ["Flutter", "Pandas"])
        self.assertIn("Jupyter Notebook", rows["Databases & Tools"])

    def test_label_lines_with_items_below_keep_c_sharp(self):
        draft = build_draft(CYBER_RESUME)
        rows = skill_rows(draft)
        self.assertEqual(rows["Programming Languages"], ["Python", "C++", "C#", "JavaScript"])
        self.assertEqual(rows["Databases"], ["SQLite", "MySQL", "Firebase"])
        self.assertIn("Adaptability", rows["Soft Skills"])
        # One `Label: items` line per group, so a long label never wraps in a column.
        self.assertIn(
            '<p class="skill-row"><strong>Programming Languages:</strong> <span>Python, C++, C#, JavaScript</span></p>',
            draft["html"],
        )

    def test_hard_and_soft_skill_lists_in_a_sidebar(self):
        rows = skill_rows(build_draft(CANVA_RESUME))
        self.assertEqual(rows["Hard Skills"], ["Visual Studio Code", "Android Studio", "Java", "Python"])
        self.assertEqual(rows["Soft Skills"], ["Teamwork", "Time Management"])

    def test_spoken_languages_get_their_own_row(self):
        self.assertEqual(skill_rows(build_draft(CANVA_RESUME))["Spoken Languages"], ["English", "Chinese", "Malay"])
        self.assertEqual(
            skill_rows(build_draft(TESTER_RESUME))["Spoken Languages"],
            ["Mandarin (Fluent)", "English (Basic Working Proficiency)", "Bahasa Melayu (Basic Working Proficiency)"],
        )
        # A programming `Languages` row is never read as spoken languages.
        self.assertNotIn("Spoken Languages", skill_rows(build_draft(FULL_STACK_RESUME)))


class SummaryTests(unittest.TestCase):
    def test_availability_and_graduation_join_the_summary(self):
        self.assertIn(
            "Available for internship from March 2027 to August 2027 (24 weeks) and expected to graduate in November 2027.",
            build_draft(TESTER_RESUME)["sections"]["professional_summary"],
        )
        self.assertIn(
            "Available for internship from March 2027 and expected to graduate in September 2027.",
            build_draft(CANVA_RESUME)["sections"]["professional_summary"],
        )

    def test_no_availability_sentence_when_the_resume_gives_none(self):
        self.assertNotIn("Available for internship", build_draft(FULL_STACK_RESUME)["sections"]["professional_summary"])


class ProjectAndActivityTests(unittest.TestCase):
    def test_final_year_project_heading_is_a_project(self):
        projects = build_draft(FULL_STACK_RESUME)["sections"]["project_entries"]
        titles = [project["title"] for project in projects]

        self.assertIn("Vision-Based Student Attention Classification via Facial Feature Extraction", titles)
        fyp = projects[titles.index("Vision-Based Student Attention Classification via Facial Feature Extraction")]
        self.assertEqual(fyp["dates"], "2026 - Present")
        self.assertEqual(len(fyp["bullets"]), 2)

    def test_project_subtitle_and_role_stay_with_the_project(self):
        projects = build_draft(CYBER_RESUME)["sections"]["project_entries"]
        fitzo = next(project for project in projects if project["title"].upper().startswith("FITZO"))

        self.assertIn("Group Project", fitzo["role"])
        self.assertIn("Virtual Clothing Fit & Styling App", fitzo["title"] + " " + fitzo["role"])
        self.assertTrue(fitzo["bullets"][0].startswith("Developed a virtual clothing fit"))

    def test_title_and_technologies_on_one_row_are_split(self):
        project = build_draft(TESTER_RESUME)["sections"]["project_entries"][0]
        self.assertEqual(project["title"], "Mobile Inventory Tracking Application")
        self.assertEqual(project["technologies"], "Flutter, SQLite")

    def test_one_line_projects_become_entries(self):
        titles = [project["title"] for project in build_draft(CANVA_RESUME)["sections"]["project_entries"]]
        self.assertEqual(titles, ["NutriFit", "Farm Crop Management"])

    def test_competitions_and_activities_keep_their_own_sections(self):
        draft = build_draft(CYBER_RESUME)
        competitions = draft["sections"]["achievement_entries"]
        activity_text = " ".join(draft["sections"]["activities"])

        self.assertEqual(len(competitions), 2)
        self.assertIn("Won 3rd Prize among 38 participants.", competitions[0]["bullets"])
        # A lowercase line in the source still opens its bullet with a capital.
        self.assertTrue(any(bullet.startswith("Shortlisted among the Top 80") for bullet in competitions[1]["bullets"]))
        self.assertIn("Treasurer, UTS Photography and Videography Club", activity_text)
        self.assertIn("COMPETITIONS & HACKATHONS", draft["plain_text"])
        self.assertIn("LEADERSHIP & ACTIVITIES", draft["plain_text"])

    def test_hackathon_heading_is_not_mixed_into_projects(self):
        draft = build_draft(FULL_STACK_RESUME)
        titles = [project["title"] for project in draft["sections"]["project_entries"]]

        self.assertNotIn("Sibu Hack Weekend 2026 - Participant (Theme: Smart City)", titles)
        self.assertEqual(
            draft["sections"]["achievement_entries"][0]["title"], "Sibu Hack Weekend 2026 - Participant (Theme: Smart City)"
        )


class TextRepairTests(unittest.TestCase):
    def test_bullets_never_start_lowercase_or_end_in_dots(self):
        for resume_text in (FULL_STACK_RESUME, TESTER_RESUME, CANVA_RESUME, CYBER_RESUME):
            draft = build_draft(resume_text)
            for line in draft["plain_text"].splitlines():
                stripped = line.strip()
                self.assertNotIn("...", stripped)
                if stripped.startswith("- "):
                    self.assertFalse(stripped[2:3].islower(), stripped)

    def test_kerned_and_ligature_splits_are_rejoined(self):
        repaired = app_module.repair_resume_text_for_generation(
            "Selected as a T op 9 Finalist in the Final Y ear Project.\n"
            "V irtual Clothing Fit app for shoppers' dif ficulties, of fering repair guides."
        )
        self.assertIn("Top 9 Finalist", repaired)
        self.assertIn("Final Year Project", repaired)
        self.assertIn("Virtual Clothing", repaired)
        self.assertIn("difficulties", repaired)
        self.assertIn("offering", repaired)

    def test_ordinals_and_grades_are_rejoined(self):
        restore = app_module.restore_resume_number_suffixes
        self.assertEqual(restore("Won 3 rd Prize and ranked 28 th"), "Won 3rd Prize and ranked 28th")
        self.assertEqual(restore("3 D modeling with 2 A 3 B results"), "3D modeling with 2A 3B results")

    def test_link_wrapped_at_a_hyphen_is_rejoined(self):
        draft = build_draft(FULL_STACK_RESUME)
        self.assertIn("https://linkedin.com/in/daniel-ong-example", draft["candidate"]["links"])

    def test_hyphen_does_not_glue_two_lines(self):
        cleaned = app_module.clean_resume_source_text("local storage -\nDeveloped a parser\nEDUCATION - BACHELOR")
        self.assertIn("storage -\nDeveloped", cleaned)
        self.assertIn("EDUCATION - BACHELOR", cleaned)


if __name__ == "__main__":
    unittest.main()
