"""The report contradicted itself when the AI saw the first savings estimates and the final total."""
import json
import unittest
from dataclasses import replace
from unittest.mock import patch

from backend.app.services import reasoning
from backend.tests.test_audit_pipeline import ocr_readings, run_audit, saved


class SavingsInPromptsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.prompts: dict[str, str] = {}

        def reply(_service, prompt: str, *, operation: str, schema=None) -> str:
            cls.prompts[operation] = prompt
            if operation == "reasoning.diagnose":
                return json.dumps({"hypotheses": [{"title": "High baseload", "confidence": 4}]})
            if operation == "reasoning.select_recommendations":
                keys = ("retro_commissioning", "lighting_controls", "ventilation_scheduling")
                return json.dumps({"selected": [{"key": key, "priority": 1, "rationale": "Fits."} for key in keys]})
            return "# Report"

        with (
            patch.object(reasoning, "settings", replace(reasoning.settings, prod=False)),
            patch.object(reasoning.ReasoningService, "_request_ai", reply),
        ):
            cls.repository = run_audit(ocr_readings())

    def test_first_estimate_is_in_no_prompt(self) -> None:
        first = self.repository.save_analysis.call_args_list[0].args[1].annualSavingsOpportunity
        final = saved(self.repository, "save_analysis").annualSavingsOpportunity
        self.assertNotEqual(first, final)
        self.assertEqual(len(self.prompts), 3)
        for operation, prompt in self.prompts.items():
            with self.subTest(operation):
                self.assertNotIn(str(first), prompt)

    def test_report_gets_the_final_total(self) -> None:
        final = saved(self.repository, "save_analysis").annualSavingsOpportunity
        prompt = self.prompts["reasoning.write_report"]
        self.assertIn(f'"annualSavingsOpportunity": {final}', prompt)
        self.assertEqual(final, sum(item.estimated_savings_usd for item in saved(self.repository, "save_recommendations")))

    def test_earlier_steps_must_not_state_savings(self) -> None:
        self.assertIn("Do not state or estimate savings", self.prompts["reasoning.diagnose"])
        self.assertIn("Do not state savings", self.prompts["reasoning.select_recommendations"])


if __name__ == "__main__":
    unittest.main()
