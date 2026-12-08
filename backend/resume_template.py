"""Downloadable resume templates: original one-column ATS layouts.

Twelve fields (the same fields as the role examples the project collected),
each in three versions: an internship resume, a fresh-graduate resume and an
experienced resume. Every version is a Word file (DOCX) built from plain
WordprocessingML, so no extra package is needed and the same bytes come out
every time. The website preview is drawn from the same lines.

Square brackets mark what the student replaces. Nothing here describes a
real person, company or result.
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape

DOCX_MIMETYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
RESUME_TEMPLATE_FILE_NAME = "ats-resume-template.docx"

# A4 with 1.27 cm margins, in twentieths of a point.
PAGE_WIDTH = 11906
PAGE_HEIGHT = 16838
PAGE_MARGIN = 720
RIGHT_TAB = PAGE_WIDTH - 2 * PAGE_MARGIN
INK = "1F2937"


@dataclass(frozen=True)
class TemplateStyle:
    key: str
    label: str
    font: str
    accent: str
    header_align: str  # "center" or "left"
    heading: str  # "rule-below", "accent" or "rule-above"


STYLES = {
    "classic": TemplateStyle("classic", "Classic", "Calibri", INK, "center", "rule-below"),
    "modern": TemplateStyle("modern", "Modern", "Arial", "1D4E89", "left", "accent"),
    "compact": TemplateStyle("compact", "Compact", "Cambria", "111827", "left", "rule-above"),
}

# (level key, label, layout)
LEVELS = (
    ("intern", "Internship", "classic"),
    ("graduate", "Fresh graduate", "modern"),
    ("experienced", "Experienced", "compact"),
)

CONTACT_LINE = "[name@email.com] | [+60 12-345 6789] | [City, State] | [linkedin.com/in/your-name] | [github.com/your-name]"
DEGREE = "[Bachelor of Computer Science (Hons)]"


@dataclass(frozen=True)
class Project:
    name: str
    tools: str
    bullets: tuple[str, str]


@dataclass(frozen=True)
class Field:
    id: str
    label: str
    titles: tuple[str, str, str]  # internship, graduate, experienced
    focus: str
    goal: str
    strengths: str
    courses: str
    skills: tuple[tuple[str, str], ...]
    projects: tuple[Project, Project]
    internship: tuple[str, str]
    job: tuple[str, str, str]
    earlier_job_title: str
    earlier_job: tuple[str, str]
    certifications: tuple[str, str]


FIELDS: tuple[Field, ...] = (
    Field(
        "software-engineer", "Software engineer",
        ("Software Engineering Intern", "Graduate Software Engineer", "Software Engineer"),
        "back-end services and web applications", "build reliable, well-tested software",
        "Java, Python and SQL", "Data Structures, Software Engineering, Databases",
        (("Languages", "Java, Python, JavaScript, SQL"), ("Frameworks", "Spring Boot, React, Flask"),
         ("Tools", "Git, Docker, Jenkins, Jira"), ("Practices", "OOP, REST APIs, unit testing, Agile")),
        (Project("[Course registration system]", "Java, Spring Boot, MySQL",
                 ("Built REST APIs for course sign-up used by [120] students.",
                  "Wrote [45] JUnit tests and kept coverage above [80]%.")),
         Project("[Team task tracker]", "React, Node.js, PostgreSQL",
                 ("Designed the database and the task board for a team of [4].",
                  "Set up GitHub Actions to run the tests on every pull request."))),
        ("Fixed [12] bugs in a Java web service and added a test for each fix.",
         "Wrote API documentation used by [3] other teams."),
        ("Built and maintained [3] Spring Boot services that handle [20,000] requests a day.",
         "Cut page load time by [40]% by caching slow database queries.",
         "Reviewed pull requests and mentored [2] junior engineers."),
        "Junior Software Engineer",
        ("Added features to a web app used by [5,000] customers.",
         "Moved local setup to Docker, cutting onboarding from [2 days] to [2 hours]."),
        ("[Oracle Certified Associate, Java SE]", "[AWS Certified Cloud Practitioner]"),
    ),
    Field(
        "software-developer", "Software developer",
        ("Software Developer Intern", "Junior Software Developer", "Software Developer"),
        "desktop, web and mobile applications", "turn user needs into working features",
        "C#, Java and SQL", "Object-Oriented Programming, Mobile Development, Databases",
        (("Languages", "C#, Java, Kotlin, SQL"), ("Frameworks", ".NET, ASP.NET Core, Android"),
         ("Tools", "Git, Visual Studio, Azure DevOps, Postman"), ("Practices", "OOP, MVC, code review, Scrum")),
        (Project("[Clinic booking app]", "C#, ASP.NET Core, SQL Server",
                 ("Built online booking and reminders for a clinic with [300] patients.",
                  "Stopped double bookings with a slot-locking check.")),
         Project("[Expense tracker for Android]", "Kotlin, Room, Firebase",
                 ("Built offline storage that syncs when the phone is back online.",
                  "Shared it with [25] testers and fixed [10] issues from their feedback."))),
        ("Built [4] report screens in an internal .NET system used by [60] staff.",
         "Wrote SQL queries that cut a monthly report from [3 hours] to [10 minutes]."),
        ("Delivered [8] features for an inventory system used across [5] branches.",
         "Wrote unit tests that raised coverage from [35]% to [70]%.",
         "Worked with users to turn [20] support requests into fixes."),
        "Junior Software Developer",
        ("Maintained a C# desktop app and fixed [30] reported bugs.",
         "Automated data imports, saving [5] hours of manual work a week."),
        ("[Microsoft Certified: Azure Fundamentals]", "[Associate Android Developer]"),
    ),
    Field(
        "full-stack", "Full-stack developer",
        ("Full-Stack Developer Intern", "Junior Full-Stack Developer", "Full-Stack Developer"),
        "React front ends and Node.js APIs", "ship features from the database to the screen",
        "JavaScript, TypeScript and SQL", "Web Programming, Databases, Software Engineering",
        (("Front end", "React, TypeScript, HTML, CSS, Tailwind"), ("Back end", "Node.js, Express, REST APIs, GraphQL"),
         ("Databases", "PostgreSQL, MongoDB, Redis"), ("Tools", "Git, Docker, Vercel, GitHub Actions")),
        (Project("[Campus marketplace]", "React, Node.js, PostgreSQL",
                 ("Built listings, chat and search for [200] student users.",
                  "Added image resizing on upload, cutting page weight by [60]%.")),
         Project("[Event check-in app]", "Next.js, Express, MongoDB",
                 ("Built QR check-in used at [3] faculty events with [500] guests.",
                  "Wrote end-to-end tests with Playwright for the check-in flow."))),
        ("Built [5] React pages and the Express APIs behind them.",
         "Fixed slow queries, bringing API response times under [200] ms."),
        ("Led the rebuild of a customer portal in React and Node.js for [10,000] users.",
         "Designed REST and GraphQL APIs used by the web and mobile apps.",
         "Set up CI/CD that deploys [15] times a week with automated tests."),
        "Junior Full-Stack Developer",
        ("Built dashboard features from database tables to React charts.",
         "Cut the front-end bundle size by [35]% with code splitting."),
        ("[Meta Front-End Developer Certificate]", "[MongoDB Associate Developer]"),
    ),
    Field(
        "web-developer", "Web developer",
        ("Web Developer Intern", "Junior Web Developer", "Web Developer"),
        "responsive websites and content management systems", "build fast, accessible websites",
        "HTML, CSS, JavaScript and PHP", "Web Programming, Human-Computer Interaction, Databases",
        (("Front end", "HTML, CSS, JavaScript, Bootstrap"), ("Back end", "PHP, Laravel, MySQL"),
         ("CMS", "WordPress, Shopify"), ("Tools", "Git, Figma, Lighthouse, cPanel")),
        (Project("[Faculty club website]", "WordPress, PHP, MySQL",
                 ("Built a responsive site with an events calendar for [400] members.",
                  "Raised the Lighthouse performance score from [55] to [92].")),
         Project("[Online shop for a local business]", "Laravel, MySQL, Bootstrap",
                 ("Built product pages, a cart and order emails for [80] products.",
                  "Made every page pass colour-contrast checks for accessibility."))),
        ("Updated [15] client websites and fixed their mobile layouts.",
         "Built landing pages that raised sign-ups by [20]%."),
        ("Built and maintained [12] client websites in Laravel and WordPress.",
         "Cut average page load time from [4.2 s] to [1.6 s].",
         "Wrote reusable page templates that halved build time for new sites."),
        "Junior Web Developer",
        ("Turned [30] Figma designs into responsive pages.",
         "Set up backups and updates for [20] WordPress sites."),
        ("[Responsive Web Design certification]", "[Google UX Design Certificate]"),
    ),
    Field(
        "java-developer", "Java developer",
        ("Java Developer Intern", "Junior Java Developer", "Java Developer"),
        "Java and Spring Boot back-end systems", "write clean, well-tested Java services",
        "Java, Spring Boot and SQL", "Object-Oriented Programming, Data Structures, Distributed Systems",
        (("Languages", "Java, SQL, Kotlin"), ("Frameworks", "Spring Boot, Spring Data JPA, Hibernate, JUnit"),
         ("Tools", "Maven, Git, IntelliJ IDEA, Docker"), ("Practices", "REST APIs, design patterns, test-driven development")),
        (Project("[Library management system]", "Java, Spring Boot, MySQL",
                 ("Built loan, return and fine rules for [2,000] books.",
                  "Wrote [60] JUnit and Mockito tests for the service layer.")),
         Project("[Multiplayer quiz server]", "Java, WebSocket, Redis",
                 ("Handled [100] players at once with a WebSocket server.",
                  "Used Redis to keep scores in sync across [2] server instances."))),
        ("Added [3] REST endpoints to a Spring Boot payment service.",
         "Refactored a legacy module and removed [1,500] lines of duplicate code."),
        ("Built Spring Boot microservices that process [50,000] orders a day.",
         "Cut memory use by [30]% after profiling the services.",
         "Introduced contract tests that caught [5] breaking API changes."),
        "Junior Java Developer",
        ("Fixed [40] production bugs in a Java EE system.",
         "Wrote nightly data-loading jobs with Spring Batch."),
        ("[Oracle Certified Professional, Java SE 17]", "[Spring Professional Certification]"),
    ),
    Field(
        "python-developer", "Python developer",
        ("Python Developer Intern", "Junior Python Developer", "Python Developer"),
        "Python APIs, automation and data processing", "automate work and build reliable APIs",
        "Python, SQL and Django", "Programming, Databases, Data Analytics",
        (("Languages", "Python, SQL, Bash"), ("Frameworks", "Django, Flask, FastAPI, pandas"),
         ("Tools", "Git, Docker, PyCharm, Linux"), ("Testing", "pytest, unit tests, CI")),
        (Project("[Timetable clash checker]", "Python, Flask, PostgreSQL",
                 ("Built a tool that finds timetable clashes for [1,200] students in seconds.",
                  "Wrote pytest tests for [30] scheduling rules.")),
         Project("[Price tracker bot]", "Python, BeautifulSoup, Telegram API",
                 ("Tracked prices on [50] products and sent alerts when they dropped.",
                  "Ran the bot on a schedule with GitHub Actions."))),
        ("Wrote Python scripts that automated a weekly report, saving [6] hours.",
         "Built a Django admin page for [4] support staff."),
        ("Built FastAPI services used by [3] internal apps.",
         "Automated data pipelines with pandas, cutting manual work by [70]%.",
         "Kept test coverage above [85]% with pytest."),
        "Junior Python Developer",
        ("Maintained Django apps and fixed [25] bugs.",
         "Merged [4] separate scheduled scripts into one monitored pipeline."),
        ("[PCAP Certified Associate in Python Programming]", "[Google IT Automation with Python]"),
    ),
    Field(
        "qa-tester", "QA tester",
        ("QA Intern", "Junior QA Engineer", "QA Engineer"),
        "manual and automated testing of web and mobile apps", "find bugs early and make releases safer",
        "Selenium, Postman and SQL", "Software Testing, Software Engineering, Databases",
        (("Testing", "test cases, regression, API testing, UAT"), ("Automation", "Selenium, Playwright, Cypress, pytest"),
         ("Tools", "Jira, TestRail, Postman, Git"), ("Languages", "Python, JavaScript, SQL")),
        (Project("[Automated tests for a booking site]", "Selenium, Python, pytest",
                 ("Automated [40] test cases for sign-up, search and booking.",
                  "Cut a regression run from [3 hours] to [15 minutes].")),
         Project("[API test suite]", "Postman, Newman, GitHub Actions",
                 ("Wrote [60] API tests covering errors and edge cases.",
                  "Ran the tests on every pull request in GitHub Actions."))),
        ("Wrote and ran [120] test cases for a mobile banking release.",
         "Logged [35] bugs in Jira with clear steps to reproduce."),
        ("Built a Playwright suite of [300] tests for [2] web apps.",
         "Reduced bugs found after release by [45]%.",
         "Ran user acceptance testing with [10] business users before each release."),
        "Junior QA Engineer",
        ("Tested [8] releases and kept the regression pack up to date.",
         "Checked report data with SQL queries for [20] reports."),
        ("[ISTQB Certified Tester Foundation Level]", "[Postman API Fundamentals Student Expert]"),
    ),
    Field(
        "cybersecurity", "Cybersecurity analyst",
        ("Cybersecurity Intern", "Junior Security Analyst", "Cybersecurity Analyst"),
        "security monitoring, vulnerability checks and incident response",
        "protect systems and respond quickly to threats",
        "network security, Linux and Python", "Network Security, Cryptography, Ethical Hacking",
        (("Security", "SIEM, vulnerability scanning, incident response, OWASP Top 10"),
         ("Tools", "Wireshark, Nmap, Burp Suite, Splunk, Nessus"),
         ("Systems", "Linux, Windows Server, Active Directory, firewalls"), ("Scripting", "Python, Bash, PowerShell")),
        (Project("[Home security lab]", "pfSense, Splunk, Kali Linux",
                 ("Built a lab with a firewall, a SIEM and [3] test machines.",
                  "Wrote [10] detection rules for brute-force and port-scan attacks.")),
         Project("[Web app security review]", "Burp Suite, OWASP ZAP",
                 ("Found [6] issues in a student web app, including an SQL injection.",
                  "Wrote a fix guide the team used to close all [6] issues."))),
        ("Reviewed [200] SIEM alerts a week and escalated [12] real incidents.",
         "Ran vulnerability scans on [40] servers and tracked the fixes."),
        ("Monitored alerts for [1,500] devices and led [20] incident responses.",
         "Cut critical vulnerabilities by [60]% in [6] months.",
         "Ran phishing awareness training for [300] staff."),
        "Junior Security Analyst",
        ("Triaged SIEM alerts and wrote incident reports.",
         "Reviewed firewall rules and removed [50] that were no longer used."),
        ("[CompTIA Security+]", "[Cisco Certified CyberOps Associate]"),
    ),
    Field(
        "network-engineer", "Network engineer",
        ("Network Engineering Intern", "Junior Network Engineer", "Network Engineer"),
        "designing, configuring and troubleshooting enterprise networks", "build fast, secure and reliable networks",
        "routing, switching and Cisco IOS", "Data Communication and Networking, Network Security, Cloud Computing",
        (("Networking", "TCP/IP, OSPF, BGP, VLANs, VPN"), ("Equipment", "Cisco routers and switches, Fortinet, Aruba"),
         ("Tools", "Packet Tracer, GNS3, Wireshark, SolarWinds"), ("Scripting", "Python, Ansible")),
        (Project("[Campus network design]", "Cisco Packet Tracer",
                 ("Designed a network for [3] buildings with VLANs and OSPF.",
                  "Planned IP addressing for [600] devices with room to grow.")),
         Project("[Network automation scripts]", "Python, Netmiko, Ansible",
                 ("Automated configuration backups for [20] devices.",
                  "Cut a configuration change across all switches from [1 hour] to [5 minutes]."))),
        ("Configured [25] switches and access points for a new office floor.",
         "Traced and fixed [15] connection problems with Wireshark."),
        ("Designed and ran a WAN linking [8] branch offices.",
         "Raised network uptime to [99.9]% with redundant links.",
         "Moved [5] sites to SD-WAN, cutting link costs by [25]%."),
        "Junior Network Engineer",
        ("Set up VLANs and VPNs for [3] new branches.",
         "Updated firmware on [60] devices with no unplanned downtime."),
        ("[Cisco CCNA]", "[Fortinet NSE 4]"),
    ),
    Field(
        "network-admin", "Network administrator",
        ("IT Network Intern", "Junior Network Administrator", "Network Administrator"),
        "running day-to-day networks, servers and user support", "keep networks and users running smoothly",
        "Windows Server, Active Directory and networking", "Computer Networks, Operating Systems, System Administration",
        (("Networking", "LAN/WAN, DHCP, DNS, VLANs, Wi-Fi"), ("Systems", "Windows Server, Active Directory, Linux, VMware"),
         ("Tools", "PRTG, Wireshark, PuTTY, Microsoft 365 admin centre"), ("Support", "ticketing, backups, user accounts")),
        (Project("[Small office network setup]", "Windows Server, pfSense",
                 ("Set up DHCP, DNS and file sharing for an office of [15] users.",
                  "Wrote a one-page guide so staff could fix common problems.")),
         Project("[Network monitoring dashboard]", "PRTG, SNMP",
                 ("Monitored [30] devices and set alerts for downtime.",
                  "Spotted a failing switch [2] days before it stopped working."))),
        ("Handled [150] support tickets for network and account problems.",
         "Created and managed [80] Active Directory user accounts."),
        ("Ran the network and servers for [400] users across [2] sites.",
         "Cut ticket resolution time by [30]% with a shared knowledge base.",
         "Set up daily backups and tested a restore every month."),
        "Junior Network Administrator",
        ("Installed and configured [40] access points and switches.",
         "Patched [100] Windows computers each month."),
        ("[CompTIA Network+]", "[Microsoft Certified: Azure Administrator Associate]"),
    ),
    Field(
        "devops", "DevOps engineer",
        ("DevOps Intern", "Junior DevOps Engineer", "DevOps Engineer"),
        "CI/CD pipelines, cloud infrastructure and monitoring", "make releases fast, repeatable and safe",
        "Linux, Docker and AWS", "Cloud Computing, Operating Systems, Software Engineering",
        (("Cloud", "AWS (EC2, S3, RDS), Azure"), ("Containers", "Docker, Kubernetes, Helm"),
         ("CI/CD", "GitHub Actions, Jenkins, GitLab CI"), ("Infrastructure", "Terraform, Ansible, Linux, Prometheus, Grafana")),
        (Project("[CI/CD pipeline for a web app]", "GitHub Actions, Docker, AWS",
                 ("Built a pipeline that tests and deploys the app on every merge.",
                  "Cut deploy time from [30 minutes] to [6 minutes].")),
         Project("[Kubernetes home lab]", "k3s, Helm, Prometheus, Grafana",
                 ("Ran [5] services on a [3]-node cluster with dashboards.",
                  "Set alerts that fire when a service is down for [1] minute."))),
        ("Packaged [4] older apps in Docker containers.",
         "Wrote Terraform for test environments, cutting setup from [1 day] to [20 minutes]."),
        ("Ran Kubernetes clusters hosting [40] services for [3] product teams.",
         "Raised releases from [2] a week to [20] a week with CI/CD.",
         "Cut cloud costs by [28]% with right-sizing and autoscaling."),
        "Junior DevOps Engineer",
        ("Maintained Jenkins pipelines for [12] projects.",
         "Set up monitoring and on-call alerts with Prometheus and Grafana."),
        ("[AWS Certified Solutions Architect - Associate]", "[Certified Kubernetes Administrator]"),
    ),
    Field(
        "it-manager", "IT manager",
        ("IT Support Intern", "IT Executive", "IT Manager"),
        "IT operations, projects, budgets and support teams", "run IT services the business can rely on",
        "IT support, networks and project planning", "IT Project Management, Information Systems, Computer Networks",
        (("Management", "IT strategy, budgets, vendor management, ITIL"),
         ("Projects", "planning, risk, Agile and Waterfall, progress reports"),
         ("Systems", "Microsoft 365, Active Directory, ERP, backups"), ("Tools", "Jira, ServiceNow, Excel, Power BI")),
        (Project("[IT asset tracking system]", "Excel, Power BI",
                 ("Built a register for [250] laptops and licences with a dashboard.",
                  "Found [30] unused licences, saving [RM 9,000] a year.")),
         Project("[Help desk process redesign]", "ServiceNow, ITIL",
                 ("Mapped the ticket flow and set priority levels with response targets.",
                  "Cut average first response time by [40]% in a pilot."))),
        ("Resolved [200] hardware, software and account tickets.",
         "Set up [35] laptops for new staff with a checklist."),
        ("Led an IT team of [6] supporting [500] staff across [3] sites.",
         "Managed a yearly budget of [RM 1.2 million] and [10] vendors.",
         "Delivered an ERP upgrade on time and [8]% under budget."),
        "IT Executive",
        ("Coordinated [15] IT projects, from hardware refreshes to software rollouts.",
         "Wrote IT policies for passwords, backups and acceptable use."),
        ("[ITIL 4 Foundation]", "[CAPM or PMP]"),
    ),
)
FIELDS_BY_ID = {field.id: field for field in FIELDS}


def _summary(field: Field, level: str) -> str:
    if level == "intern":
        return (
            f"[Third-year] Computer Science student looking for a {field.titles[0]} placement from "
            f"[Month Year]. Skilled in {field.strengths}, with [2] projects in {field.focus}."
        )
    if level == "graduate":
        return (
            f"Computer Science graduate ([Year]) with a [6-month] internship in {field.focus}. "
            f"Looking for a {field.titles[1]} role to {field.goal}."
        )
    return (
        f"{field.titles[2]} with [3] years of experience in {field.focus}. "
        "[Add one result you are proud of, with a number.]"
    )


def _project_lines(project: Project) -> list[tuple[str, str, str]]:
    return [("entry", f"{project.name} | {project.tools}", "[Month Year]")] + [
        ("bullet", bullet, "") for bullet in project.bullets
    ]


def build_template_lines(field: Field, level: str) -> list[tuple[str, str, str]]:
    """The lines of one template: (kind, text, right-aligned text)."""

    title = {"intern": field.titles[0], "graduate": field.titles[1]}.get(level, field.titles[2])
    lines: list[tuple[str, str, str]] = [
        ("name", "[YOUR FULL NAME]", ""),
        ("role", title, ""),
        ("contact", CONTACT_LINE, ""),
        ("heading", "Summary", ""),
        ("text", _summary(field, level), ""),
    ]
    skills = [("heading", "Skills", "")] + [("text", f"{label}: {values}", "") for label, values in field.skills]
    education_dates = "[Year - Year]" if level == "experienced" else "[Month Year - Month Year]"
    education = [
        ("heading", "Education", ""),
        ("entry", DEGREE, education_dates),
        ("text", "[University name], [City]", ""),
    ]
    if level != "experienced":
        education.append(("text", f"CGPA: [3.xx / 4.00] | Relevant courses: {field.courses}", ""))
    certifications = [("heading", "Certifications", "")] + [
        ("entry", certificate, "[Year]") for certificate in field.certifications
    ]
    projects = [("heading", "Projects", "")]
    for project in field.projects[: 1 if level == "experienced" else 2]:
        projects.extend(_project_lines(project))

    if level == "intern":
        activities = [
            ("heading", "Activities and leadership", ""),
            ("entry", "[Role], [Club, society or event]", "[Year]"),
            ("bullet", "[What you organised or led, and how many people took part.]", ""),
        ]
        return lines + education + skills + projects + activities + certifications
    if level == "graduate":
        experience = [
            ("heading", "Experience", ""),
            ("entry", f"{field.titles[0]}, [Company name], [City]", "[Month Year - Month Year]"),
        ] + [("bullet", bullet, "") for bullet in field.internship]
        return lines + skills + experience + projects + education + certifications
    experience = [
        ("heading", "Experience", ""),
        ("entry", f"{field.titles[2]}, [Company name], [City]", "[Month Year - Present]"),
    ] + [("bullet", bullet, "") for bullet in field.job] + [
        ("entry", f"{field.earlier_job_title}, [Company name], [City]", "[Month Year - Month Year]"),
    ] + [("bullet", bullet, "") for bullet in field.earlier_job]
    return lines + experience + skills + projects + education + certifications


def template_id(field: Field, level: str) -> str:
    return f"{field.id}-{level}"


def template_file_name(field: Field, level_label: str) -> str:
    return f"{field.id}-{level_label.lower().replace(' ', '-')}-resume-template.docx"


def list_resume_templates() -> dict[str, Any]:
    """Fields and templates for the website: labels, layout and preview lines."""

    templates = []
    for field in FIELDS:
        for level, level_label, style_key in LEVELS:
            style = STYLES[style_key]
            templates.append({
                "id": template_id(field, level),
                "field": field.id,
                "level": level,
                "level_label": level_label,
                "style": style.key,
                "style_label": style.label,
                "file_name": template_file_name(field, level_label),
                "lines": [list(line) for line in build_template_lines(field, level)],
            })
    return {"fields": [{"id": field.id, "label": field.label} for field in FIELDS], "templates": templates}


def find_resume_template(template_key: str) -> tuple[Field, str, str, TemplateStyle] | None:
    for field in FIELDS:
        for level, level_label, style_key in LEVELS:
            if template_id(field, level) == template_key:
                return field, level, level_label, STYLES[style_key]
    return None


def _run(text: str, style: TemplateStyle, size: int = 21, bold: bool = False, caps: bool = False,
         color: str = INK, italic: bool = False) -> str:
    properties = f'<w:rFonts w:ascii="{style.font}" w:hAnsi="{style.font}" w:cs="{style.font}"/>'
    properties += "<w:b/>" if bold else ""
    properties += "<w:i/>" if italic else ""
    properties += "<w:caps/>" if caps else ""
    properties += f'<w:color w:val="{color}"/><w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
    return f'<w:r><w:rPr>{properties}</w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def _paragraph(runs: str, properties: str = "") -> str:
    return f"<w:p><w:pPr>{properties}</w:pPr>{runs}</w:p>"


def _template_paragraph(kind: str, text: str, right_text: str, style: TemplateStyle) -> str:
    align = f'<w:jc w:val="{style.header_align}"/>'
    spacing = '<w:spacing w:before="0" w:after="40" w:line="264" w:lineRule="auto"/>'
    if kind == "name":
        size = 40 if style.key == "modern" else 36
        return _paragraph(_run(text, style, size, bold=True, color=style.accent), f'{align}<w:spacing w:after="20"/>')
    if kind == "role":
        return _paragraph(
            _run(text, style, 23, bold=style.key == "modern", color=style.accent, italic=style.key == "compact"),
            f'{align}<w:spacing w:after="20"/>',
        )
    if kind == "contact":
        return _paragraph(_run(text, style, 19), f'{align}<w:spacing w:after="80"/>')
    if kind == "heading":
        if style.heading == "rule-above":
            border = f'<w:pBdr><w:top w:val="single" w:sz="8" w:space="4" w:color="{style.accent}"/></w:pBdr>'
        else:
            color = style.accent if style.heading == "accent" else INK
            border = f'<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="{color}"/></w:pBdr>'
        return _paragraph(
            _run(text, style, 23, bold=True, caps=True, color=style.accent),
            f'<w:keepNext/>{border}<w:spacing w:before="200" w:after="80"/>',
        )
    if kind == "entry":
        tabs = f'<w:tabs><w:tab w:val="right" w:pos="{RIGHT_TAB}"/></w:tabs>'
        runs = _run(text, style, bold=True) + (("<w:r><w:tab/></w:r>" + _run(right_text, style)) if right_text else "")
        return _paragraph(runs, f'<w:keepNext/>{tabs}<w:spacing w:before="60" w:after="20"/>')
    if kind == "bullet":
        return _paragraph(
            _run("•", style) + "<w:r><w:tab/></w:r>" + _run(text, style),
            f'<w:tabs><w:tab w:val="left" w:pos="284"/></w:tabs><w:ind w:left="284" w:hanging="284"/>{spacing}',
        )
    return _paragraph(_run(text, style), spacing)


def build_resume_template_document_xml(field_id: str = "software-engineer", level: str = "intern") -> str:
    field = FIELDS_BY_ID[field_id]
    style = STYLES[dict((key, layout) for key, _, layout in LEVELS)[level]]
    body = "".join(_template_paragraph(*line, style) for line in build_template_lines(field, level))
    section = (
        f'<w:sectPr><w:pgSz w:w="{PAGE_WIDTH}" w:h="{PAGE_HEIGHT}"/>'
        f'<w:pgMar w:top="{PAGE_MARGIN}" w:right="{PAGE_MARGIN}" w:bottom="{PAGE_MARGIN}" '
        f'w:left="{PAGE_MARGIN}" w:header="0" w:footer="0" w:gutter="0"/></w:sectPr>'
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}{section}</w:body></w:document>"
    )


def _styles_xml(font: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:docDefaults><w:rPrDefault><w:rPr>"
        f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/>'
        '<w:sz w:val="21"/><w:szCs w:val="21"/><w:lang w:val="en-GB"/>'
        "</w:rPr></w:rPrDefault>"
        '<w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="264" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
        "</w:docDefaults>"
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
        "</w:styles>"
    )


CONTENT_TYPES_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    '<Override PartName="/word/styles.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
    '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
    '<Override PartName="/docProps/app.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
    "</Types>"
)
PACKAGE_RELS_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
    '<Relationship Id="rId2" '
    'Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
    '<Relationship Id="rId3" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
    "</Relationships>"
)
DOCUMENT_RELS_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    "</Relationships>"
)
APP_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
    "<Application>UTS CS Career Navigator</Application></Properties>"
)


def _core_xml(title: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<dc:title>{escape(title)}</dc:title><dc:creator>UTS CS Career Navigator</dc:creator>"
        "</cp:coreProperties>"
    )


@lru_cache(maxsize=64)
def build_resume_template_docx(template_key: str = "software-engineer-intern") -> bytes:
    found = find_resume_template(template_key)
    if found is None:
        raise KeyError(template_key)
    field, level, level_label, style = found
    parts = (
        ("[Content_Types].xml", CONTENT_TYPES_XML),
        ("_rels/.rels", PACKAGE_RELS_XML),
        ("word/document.xml", build_resume_template_document_xml(field.id, level)),
        ("word/_rels/document.xml.rels", DOCUMENT_RELS_XML),
        ("word/styles.xml", _styles_xml(style.font)),
        ("docProps/core.xml", _core_xml(f"{field.label} resume template ({level_label.lower()})")),
        ("docProps/app.xml", APP_XML),
    )
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in parts:
            # A fixed date keeps the file identical between builds.
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, content.encode("utf-8"))
    return buffer.getvalue()
