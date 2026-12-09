"""Phones fold the header links into a menu button.

Up to 700px wide, the home page and report page headers show one row: the
brand, a menu button and the account button. The menu button's bars turn into
a cross and the links drop down from under the header with an icon each.
Tablets and computers keep the links in the header.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path


FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
HOME = (FRONTEND_DIR / "home_page.html").read_text(encoding="utf-8")
REPORT = (FRONTEND_DIR / "analysis_result.html").read_text(encoding="utf-8")
COMMON = (FRONTEND_DIR / "app_common.js").read_text(encoding="utf-8")
SHARED_CSS = (FRONTEND_DIR / "account_workspace.css").read_text(encoding="utf-8")
SHARED_LIGHT_CSS = SHARED_CSS[:SHARED_CSS.index("/* dark-theme:generated:start")]
HOME_LIGHT_CSS = HOME[HOME.index("<style>"):HOME.index("</style>")]
REPORT_LIGHT_CSS = REPORT[REPORT.index("<style>"):REPORT.index("</style>")]

MENU_BUTTON = (
    '<button class="site-menu-button" id="siteMenuButton" type="button" aria-label="Menu" '
    'aria-expanded="false" aria-controls="siteMenu"><span class="site-menu-bars" aria-hidden="true">'
    "<span></span><span></span><span></span></span></button>"
)
SCRIM = '<div class="site-menu-scrim" data-site-menu-scrim></div>'


def header(page: str, nav_class: str) -> str:
    start = page.index('<nav class="' + nav_class + '"')
    return page[start:page.index("</nav>", start)]


HOME_HEADER = header(HOME, "career-nav")
REPORT_HEADER = header(REPORT, "report-nav")


class MenuMarkupTests(unittest.TestCase):
    def test_both_headers_put_the_menu_button_between_the_brand_and_the_links(self):
        for name, nav, brand, links, actions in (
            ("home", HOME_HEADER, 'class="career-brand"', '<div class="career-nav-links site-menu" id="siteMenu">', 'class="career-nav-actions"'),
            ("report", REPORT_HEADER, 'class="report-brand"', '<div class="report-nav-links site-menu" id="siteMenu">', 'class="report-nav-actions"'),
        ):
            with self.subTest(page=name):
                self.assertEqual(nav.count(MENU_BUTTON), 1)
                # Tab order on phones: brand, menu button, the open links, account button.
                self.assertLess(nav.index(brand), nav.index(MENU_BUTTON))
                self.assertLess(nav.index(MENU_BUTTON), nav.index(links))
                self.assertLess(nav.index(links), nav.index(actions))
                self.assertIn(SCRIM, nav)

    def test_every_link_keeps_its_target_and_gets_a_phone_icon(self):
        for name, nav, prefix, labels in (
            ("home", HOME_HEADER, "#", {
                "how-it-works": "How it works", "feedback-overview": "Feedback", "sample-results": "Sample results",
                "resume-draft-preview": "Resume draft", "resume-templates": "Templates"}),
            ("report", REPORT_HEADER, "home_page.html#", {
                "how-it-works": "How it works", "feedback-overview": "Feedback", "sample-results": "Sample results"}),
        ):
            for target, label in labels.items():
                with self.subTest(page=name, link=target):
                    pattern = (
                        r'<a href="' + re.escape(prefix + target) + r'"><svg class="site-menu-icon"[^>]*aria-hidden="true">'
                        r".*?</svg><span>" + re.escape(label) + r"</span></a>"
                    )
                    self.assertRegex(nav, pattern)
            with self.subTest(page=name, link="admin"):
                self.assertRegex(nav, r'<a class="hidden" href="job_data_insights.html" data-admin-link><svg class="site-menu-icon"[^>]*>.*?</svg><span>Admin insights</span></a>')

    def test_your_report_link_keeps_its_id_and_is_highlighted_in_the_menu(self):
        self.assertIn('<a class="career-resume-report-link site-menu-report hidden" id="headerResumeReportLink" href="analysis_result.html"', HOME_HEADER)
        self.assertIn('<a class="report-nav-return site-menu-report hidden" id="returnToRealReportLink" href="analysis_result.html"', REPORT_HEADER)
        # Its document icon is not phone-only: computers show it in the header pill.
        for nav in (HOME_HEADER, REPORT_HEADER):
            report_link = nav[nav.index("site-menu-report"):]
            self.assertTrue(report_link[report_link.index("<svg"):].startswith('<svg viewBox="0 0 24 24"'))


class MenuStyleTests(unittest.TestCase):
    def test_button_scrim_and_icons_only_show_on_phones(self):
        hidden = SHARED_LIGHT_CSS.index(".site-menu-button, .site-menu-scrim, .site-menu-icon { display: none; }")
        phone = SHARED_LIGHT_CSS.index("@media (max-width: 700px) {\n  .site-menu-button {")
        self.assertLess(hidden, phone)
        phone_rules = SHARED_LIGHT_CSS[phone:]
        self.assertIn("nav .site-menu { position: absolute; top: calc(100% + 1px); left: 0; right: 0;", phone_rules)
        self.assertIn("nav.is-menu-open .site-menu, nav.is-menu-closing .site-menu { display: flex; }", phone_rules)
        self.assertIn("nav .site-menu > a > svg { display: block;", phone_rules)

    def test_bars_draw_in_and_turn_into_a_cross(self):
        self.assertIn('.site-menu-button[aria-expanded="true"] .site-menu-bars > span:nth-child(1) { translate: 0 6px; rotate: 45deg; }', SHARED_LIGHT_CSS)
        self.assertIn('.site-menu-button[aria-expanded="true"] .site-menu-bars > span:nth-child(2) { opacity: 0; }', SHARED_LIGHT_CSS)
        self.assertIn('.site-menu-button[aria-expanded="true"] .site-menu-bars > span:nth-child(3) { translate: 0 -6px; rotate: -45deg; }', SHARED_LIGHT_CSS)
        for keyframes in ("siteMenuBarIn", "siteMenuUnfold", "siteMenuFold", "siteMenuItemIn", "siteMenuIconIn", "siteMenuFadeIn", "siteMenuFadeOut"):
            with self.subTest(keyframes=keyframes):
                self.assertIn("@keyframes " + keyframes + " ", SHARED_LIGHT_CSS)
        # The rows arrive one after another.
        self.assertIn("animation-delay: calc(70ms + var(--site-menu-step, 0) * 45ms);", SHARED_LIGHT_CSS)

    def test_reduced_motion_turns_the_menu_animations_off(self):
        reduced = SHARED_LIGHT_CSS[SHARED_LIGHT_CSS.rindex("@media (prefers-reduced-motion: reduce)"):]
        self.assertIn(".site-menu-bars > span, nav .site-menu, nav .site-menu > a, nav .site-menu > a > svg, nav .site-menu-scrim { animation: none !important; }", reduced)
        self.assertIn(".site-menu-button, .site-menu-bars > span, nav .site-menu > a::after { transition: none !important; }", reduced)

    def test_phone_headers_are_one_row(self):
        self.assertIn(".career-nav-inner { min-height: 0; grid-template-columns: minmax(0, 1fr) auto auto; gap: 8px; padding-block: 10px; }", HOME_LIGHT_CSS)
        self.assertIn(".career-nav-inner > .site-menu-button { grid-column: 2; grid-row: 1; }", HOME_LIGHT_CSS)
        self.assertIn(".career-nav-actions { grid-column: 3; grid-row: 1; justify-content: flex-end; gap: 8px; }", HOME_LIGHT_CSS)
        self.assertIn(".report-nav-inner > .site-menu-button { grid-column: 2; grid-row: 1; }", REPORT_LIGHT_CSS)
        self.assertIn(".report-nav-actions { grid-column: 3; grid-row: 1; gap: 8px; }", REPORT_LIGHT_CSS)
        # The report's sticky tabs follow the shorter header.
        self.assertIn(".report-tabs { top: var(--report-nav-height, 3.9rem); }", REPORT_LIGHT_CSS)
        self.assertNotIn(".report-tabs { top: 6rem; }", REPORT_LIGHT_CSS)

    def test_old_link_rows_are_gone(self):
        for text in ("is-scrollable", "markScrollableNav", "One row of links that scrolls sideways"):
            with self.subTest(text=text):
                self.assertNotIn(text, HOME)
        self.assertNotIn(".report-nav-links { grid-column: 1 / -1; grid-row: 2;", REPORT)

    def test_dark_theme_colours_the_menu(self):
        self.assertIn('html[data-theme="dark"] nav .site-menu{', SHARED_CSS)
        self.assertIn('html[data-theme="dark"] .site-menu-button{', SHARED_CSS)
        hand_tuned = SHARED_CSS[SHARED_CSS.index("/* dark-theme:generated:end */"):]
        self.assertIn('html[data-theme="dark"] nav .site-menu-scrim { background-color: rgba(2, 6, 12, .58); }', hand_tuned)


class MenuScriptTests(unittest.TestCase):
    def test_menu_is_set_up_on_every_page_load(self):
        start = COMMON.index('document.addEventListener("DOMContentLoaded", () => {\n    initializeHeaderAccountControls();')
        self.assertIn("initializeHeaderMenu();", COMMON[start:start + 200])
        self.assertIn('const button = document.getElementById("siteMenuButton");', COMMON)
        self.assertIn('const menu = button ? document.getElementById(button.getAttribute("aria-controls")) : null;', COMMON)

    def test_button_reports_whether_the_menu_is_open(self):
        self.assertIn('button.setAttribute("aria-expanded", "true");', COMMON)
        self.assertIn('button.setAttribute("aria-expanded", "false");', COMMON)
        self.assertIn('nav.classList.add("is-menu-open");', COMMON)

    def test_menu_closes_on_a_link_a_tap_outside_escape_focus_and_wider_screens(self):
        self.assertIn('if (event.target.closest("a")) closeMenu();', COMMON)
        self.assertIn("if (isOpen() && !menu.contains(event.target) && !button.contains(event.target)) closeMenu();", COMMON)
        self.assertIn('if (event.key === "Escape" && isOpen()) closeMenu({ focusButton: true });', COMMON)
        self.assertIn("if (isOpen() && next && !menu.contains(next) && next !== button) closeMenu();", COMMON)
        self.assertIn('const phone = window.matchMedia("(max-width: 700px)");', COMMON)
        self.assertIn("if (!phone.matches) closeMenu({ instant: true });", COMMON)
        self.assertIn('window.addEventListener("pageshow", () => closeMenu({ instant: true }));', COMMON)

    def test_closing_waits_for_the_fold_unless_motion_is_reduced(self):
        self.assertIn("if (instant || reduceMotion.matches || !phone.matches) {", COMMON)
        self.assertIn('closeTimer = window.setTimeout(() => nav.classList.remove("is-menu-closing"), 240);', COMMON)
        self.assertIn("nav.is-menu-closing .site-menu { animation: siteMenuFold .22s", SHARED_LIGHT_CSS)

    def test_only_links_that_show_are_numbered(self):
        self.assertIn('.filter((link) => !link.hidden && !link.classList.contains("hidden"))', COMMON)
        self.assertIn('.forEach((link, index) => link.style.setProperty("--site-menu-step", String(index)));', COMMON)


if __name__ == "__main__":
    unittest.main()
