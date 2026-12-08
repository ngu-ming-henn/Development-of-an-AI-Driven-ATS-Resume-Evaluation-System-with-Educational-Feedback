"""Report with less text (user's 7-8 Dec 2026 markups, all screen sizes).

- The hero has no "Compared with <role>. Start with the suggested edits below."
  line; it only shows the human-review warning when one applies.
- "Your progress" has no "Check 3 for <role> / Compared with your check on
  <date>" line, no sentence repeating the numbers, and no per-part +points line.
- "How the score is worked out" has no "Latest dated title ... (advisory)" line
  (the downloaded report still has it).
- The progress bar is filled in green from the left up to the shared score, with
  the change in a deeper green (gained) or red (lost).
- "Your next 3 edits" and the Priority Improvement Plan no longer repeat each
  other: the plan lists only the edits after the first three, without the small
  type label, badge or "Resume Generator Strategy" label, and the top link says
  how many more edits there are.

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


class EditsAreNotRepeatedTests(unittest.TestCase):
    def test_top_edits_and_plan_share_one_list(self):
        self.assertIn("const QUICK_EDIT_COUNT = 3;", REPORT)
        shared = function_source("getPriorityActions")
        self.assertIn("item && (item.action || item.title || item.detail)", shared)
        quick = function_source("renderQuickActions")
        self.assertIn("const actions = getPriorityActions(recommendationModule);", quick)
        self.assertIn("actions.slice(0, QUICK_EDIT_COUNT)", quick)
        plan = function_source("renderRecommendationPlan")
        self.assertIn("priorityActions.slice(QUICK_EDIT_COUNT)", plan)
        # Older results without priority actions keep their full fallback list.
        self.assertIn(": buildFallbackRecommendationActions(context);", plan)
        self.assertIn("actionList.hidden = !actions.length;", plan)

    def test_top_link_counts_the_remaining_edits(self):
        self.assertIn('<a id="quickMoreLink" href="#improve" hidden>', REPORT)
        quick = function_source("renderQuickActions")
        self.assertIn('"See 1 more edit" : "See " + moreCount + " more edits"', quick)
        self.assertIn("moreLink.hidden = actions.length > 0 && !moreCount;", quick)
        self.assertIn("[/^See (\\d+) more edits?$/, (match) => `Lihat ${match[1]} suntingan lagi`]", COMMON)

    def test_plan_has_less_small_text(self):
        plan = function_source("renderRecommendationPlan")
        self.assertNotIn("<small>", plan)
        self.assertNotIn("item.category", plan)
        self.assertNotIn("recommendationPlanBadge", REPORT)
        self.assertNotIn("Ready for user action", REPORT)
        self.assertNotIn(">Resume Generator Strategy<", REPORT)
        self.assertNotIn(".priority-action-title small", REPORT)
        # An opened row shows one line (what to do), like the top edits.
        self.assertIn("escapeHtml(item.action || item.detail || ", plan)
        # Only edit 1 at the top is filled; the plan continues from edit 4.
        self.assertNotIn(".priority-action:first-child .priority-action-number", REPORT)

    def test_empty_keyword_groups_are_hidden(self):
        pills = function_source("renderKeywordPills")
        self.assertIn("container.parentElement.hidden = !cleanItems.length;", pills)
        self.assertNotIn("No priority keyword gaps.", REPORT)
        plan = function_source("renderRecommendationPlan")
        self.assertIn("strategyCard.hidden = !hasKeywordTargets && !hasEvidence;", plan)


if __name__ == "__main__":
    unittest.main()
