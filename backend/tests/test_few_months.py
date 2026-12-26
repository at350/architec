import unittest

from backend.tests.test_audit_pipeline import ocr_readings, run_audit, saved


class FewMonthTests(unittest.TestCase):
    def test_three_winter_months_do_not_show_cooling(self):
        repository = run_audit(ocr_readings()[:3])
        analysis = saved(repository, "save_analysis")
        self.assertEqual(analysis.prism.modeled_months, [])
        self.assertEqual((analysis.heatingPercent, analysis.coolingPercent), (0, 0))
        self.assertFalse(any(row.isAnomaly for row in analysis.monthlyBreakdown))

        # Without a weather model, the audit knows nothing about cooling or about constant use.
        end_uses = {hypothesis.end_use for hypothesis in saved(repository, "save_hypotheses")}
        self.assertFalse(end_uses & {"heating", "cooling", "baseload"})
        report = saved(repository, "save_report").markdown
        self.assertIn("too few monthly bills", report)
        self.assertNotIn("Baseload share", report)

    def test_six_months_are_sufficient(self):
        analysis = saved(run_audit(ocr_readings()[:6]), "save_analysis")
        self.assertEqual(len(analysis.prism.modeled_months), 6)
        self.assertGreater(analysis.heatingPercent, 0)


if __name__ == "__main__":
    unittest.main()
