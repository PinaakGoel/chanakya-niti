from decimal import Decimal
from pathlib import Path
import sys
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from app.services.categorizer import categorize_transaction
from app.services.insights import generate_insights
from app.services.parser import parse_bank_statement


class IntelligenceLayerTests(unittest.TestCase):
    def test_categorizer_uses_specific_categories_instead_of_others(self) -> None:
        examples = {
            "UPI/P2M/ZOMATO LTD": "food",
            "UPI/GPay/blinkit@upi": "groceries",
            "CARD/AMAZON PAY INDIA": "shopping",
            "UPI/ola@upi": "travel",
            "UPI/liquor.store@upi": "lifestyle",
            "UPI/random-local-merchant@upi": "local payments",
        }

        for description, expected_category in examples.items():
            with self.subTest(description=description):
                self.assertEqual(
                    categorize_transaction(description),
                    expected_category,
                )

    def test_actionable_insights_are_prioritized_numeric_and_limited(self) -> None:
        raw_csv = (
            b"Date,Description,Amount,Type\n"
            b"2026-04-01,Zomato Dinner,720,debit\n"
            b"2026-04-02,Swiggy Lunch,390,debit\n"
            b"2026-04-03,Zomato Lunch,430,debit\n"
            b"2026-04-04,Blinkit Groceries,1240,debit\n"
            b"2026-04-05,Amazon Shopping,2899,debit\n"
            b"2026-04-06,Liquor Store Purchase,2200,debit\n"
            b"2026-04-07,Unknown UPI Merchant,550,debit\n"
        )

        insights = generate_insights(parse_bank_statement(raw_csv))

        self.assertLessEqual(len(insights.actionable_insights), 3)
        self.assertNotIn("others", insights.category_breakdown)
        self.assertEqual(insights.top_categories[0].category, "shopping")
        self.assertEqual(insights.top_categories[0].total_spend, Decimal("2899.00"))
        self.assertTrue(
            any("flexible" in insight for insight in insights.actionable_insights),
            insights.actionable_insights,
        )
        for insight in insights.actionable_insights:
            self.assertIn("Rs.", insight)
            self.assertIn("This stands out because", insight)
            self.assertNotIn("It matters because", insight)
            self.assertTrue(
                "save about" in insight
                or "24-hour pause" in insight
                or "set one monthly cap" in insight,
                insight,
            )

    def test_insights_detect_recurring_food_habit(self) -> None:
        rows = [b"Date,Description,Amount,Type"]
        for day in range(1, 13):
            merchant = b"Zomato" if day % 2 else b"Swiggy"
            rows.append(
                b"2026-04-%02d,%s Order,%d,debit"
                % (day, merchant, 400 + day * 10)
            )
        rows.extend(
            [
                b"2026-04-13,Electricity Bill,2100,debit",
                b"2026-04-14,Amazon Shopping,1800,debit",
            ]
        )

        insights = generate_insights(parse_bank_statement(b"\n".join(rows)))
        primary_insight = insights.actionable_insights[0]

        self.assertIn("Food is the habit to look at", primary_insight)
        self.assertIn("12 transactions", primary_insight)
        self.assertIn("times/week", primary_insight)
        self.assertLessEqual(len(insights.actionable_insights), 3)


if __name__ == "__main__":
    unittest.main()
