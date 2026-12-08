"""Report with less text (user's 7-8 Dec 2026 markups, all screen sizes).

- The hero has no "Compared with <role>. Start with the suggested edits below."
  line; it only shows the human-review warning when one applies.
- "Your progress" has no "Check 3 for <role> / Compared with your check on
  <date>" line, no sentence repeating the numbers, and no per-part +points line.
- "How the score is worked out" has no "Latest dated title ... (advisory)" line
  (the downloaded report still has it).
- The progress bar is filled in green from the left up to the shared score, with
  the change in a deeper green (gained) or red (lost).
- Every edit sits in one numbered list under "Start here" (8 Dec, second
  markup): the heading counts them ("Your next 4 edits", "Your next edit"), a
  result with nothing to fix says well done, and the separate Priority
  Improvement Plan, its keyword card and the Improve tab are gone.

The checks read the page source.
"""
import unittest
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
REPORT = (FRONTEND / "analysis_result.html").read_text(encoding="utf-8")
COMMON = (FRONTEND / "app_common.js").read_text(encoding="utf-8")


def function_source(name: str) -> str:
    start = REPORT.index("function " + name + "(")
    return REPORT[start:REPORT.index("\n    }\n", start)]


class HeroAndProgressTextTests(unittest.TestCase):
    def test_hero_has_no_line_under_the_title(self):
        # 8 Dec (second batch): the human-review sentence went too; the result is
        # still labelled REVIEW REQUIRED in the role badge and headline.
        self.assertNotIn("Start with the suggested edits below.", REPORT)
        self.assertNotIn('id="reportSummaryRole"', REPORT)
        self.assertNotIn("needs human review. Use the findings below", REPORT)
        self.assertIn('setText("roleDecisionBadge", "REVIEW REQUIRED · NOT MATCH");', REPORT)
        self.assertIn('setText("recommendedRoleScoreDisplay", "Human review required before choosing a target role.");', REPORT)

    def test_progress_has_no_meta_summary_or_component_lines(self):
        progress = function_source("renderProgress")
        self.assertNotIn("Compared with your check on", progress)
        self.assertNotIn('"Check " +', progress)
        self.assertNotIn("progress.summary", progress)
        self.assertNotIn("progress.components", progress)
        self.assertNotIn("report-progress-components", REPORT)
        self.assertNotIn("function formatProgressDate(", REPORT)
        self.assertIn("meta.hidden = true;", progress)
        # A first check keeps its one short line.
        self.assertIn('"First check for " + role', progress)

    def test_score_fold_has_no_title_timeline_line(self):
        self.assertNotIn('id="scoreFormulaText"', REPORT)
        self.assertNotIn('"scoreFormulaText"', REPORT)
        explanation = function_source("buildScoreExplanation")
        # The downloaded report's method note still names the title and timeline.
        self.assertIn('" Latest dated title: " + recentTitle', explanation)
        self.assertIn("method: (formulaSentence + employmentText).trim()", explanation)
        self.assertNotIn("employment: employmentText", explanation)


class ProgressBarColourTests(unittest.TestCase):
    def test_bar_is_green_from_the_left(self):
        self.assertIn(".progress-track-kept { left: 0; width: var(--kept); background: #6cc596;", REPORT)
        self.assertIn(".progress-track-change { left: var(--kept); width: var(--change); background: #1f9560;", REPORT)
        self.assertIn('.progress-track-change[data-trend="declined"] { background: #d9534f; }', REPORT)

    def test_dark_theme_keeps_both_greens_visible(self):
        tweaks = REPORT[REPORT.index('<style id="darkThemeTweaks">'):]
        tweaks = tweaks[:tweaks.index("</style>")]
        self.assertIn('html[data-theme="dark"] .progress-track-kept { background-color: #2c7553; }', tweaks)
        self.assertIn('html[data-theme="dark"] .progress-track-change { background-color: #35b97c; }', tweaks)


class EditsAreOneListTests(unittest.TestCase):
    def test_every_edit_is_in_one_numbered_list(self):
        self.assertIn("const MAX_EDITS = 5;", REPORT)
        shared = function_source("getPriorityActions")
        self.assertIn("item && (item.action || item.title || item.detail)", shared)
        self.assertIn(".slice(0, MAX_EDITS)", shared)
        quick = function_source("renderQuickActions")
        self.assertIn("const actions = getPriorityActions(recommendationModule);", quick)
        self.assertIn("const quickActions = actions.map((item) => ({", quick)
        self.assertNotIn("QUICK_EDIT_COUNT", REPORT)
        # Results saved before the edit list existed build up to five from the
        # missing words and failed ATS checks.
        self.assertIn("if (!Array.isArray(recommendationModule && recommendationModule.priority_actions)) {", quick)
        self.assertIn("quickActions.length >= MAX_EDITS", quick)

    def test_heading_counts_the_edits(self):
        quick = function_source("renderQuickActions")
        self.assertIn('heading.textContent = quickActions.length === 1 ? "Your next edit" : "Your next " + quickActions.length + " edits";', quick)
        self.assertIn('<h2 id="quickActionsTitle">Your next edits</h2></div><button', REPORT)
        self.assertIn("[/^Your next (\\d+) edits$/, (match) => `${match[1]} suntingan seterusnya`]", COMMON)
        self.assertIn('"Your next edit": "Suntingan seterusnya"', COMMON)

    def test_nothing_to_fix_says_well_done(self):
        quick = function_source("renderQuickActions")
        self.assertIn('if (heading) heading.textContent = "Great work! Nothing to fix.";', quick)
        self.assertIn("This check found no edits for this role. Keep adding new projects and results.", quick)
        self.assertIn('syncCollapseToggle("quickActionList", false);', quick)
        self.assertNotIn("This analysis did not return prioritized edits.", REPORT)
        self.assertIn(".report-quick-list .quick-done-mark { display: grid;", REPORT)
        for english, malay in (
            ("Great work! Nothing to fix.", "Syabas! Tiada apa perlu dibaiki."),
            ("This check found no edits for this role. Keep adding new projects and results.",
             "Semakan ini tidak menemui suntingan untuk peranan ini. Teruskan menambah projek dan hasil baharu."),
        ):
            with self.subTest(english=english):
                self.assertIn(f'"{english}": "{malay}"', COMMON)

    def test_separate_plan_keyword_card_and_improve_tab_are_gone(self):
        for removed in ('id="improve"', 'href="#improve"', "priorityActionList", "resumeStrategyCard", "quickMoreLink",
                        "renderRecommendationPlan", "renderKeywordPills", "priority-action", "report-strategy",
                        "Keywords for your next draft", "Read the full improvement plan"):
            with self.subTest(removed=removed):
                self.assertNotIn(removed, REPORT)
        self.assertIn('<a href="#overview">Overview</a><a href="#job-match">Job match</a><a href="#ats-checks">ATS checks</a><a href="#resume-draft">Resume draft</a>', REPORT)
        self.assertNotIn("See (\\d+) more edits", COMMON)
        # The keyword edit still lists the words it means when opened.
        self.assertIn('<ul class="quick-keywords">', function_source("renderQuickActions"))
        # The downloaded report keeps its full plan.
        self.assertIn("Priority improvement plan", REPORT)
        self.assertNotIn("recommendationPlanBadge", REPORT)
        self.assertNotIn(">Resume Generator Strategy<", REPORT)
        self.assertNotIn("No priority keyword gaps.", REPORT)


if __name__ == "__main__":
    unittest.main()
