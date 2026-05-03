from pathlib import Path
import sys
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from app import streamlit_app


class StreamlitFocusTests(unittest.TestCase):
    def test_everyday_focus_excludes_rent_from_main_insights(self) -> None:
        raw_csv = (
            b"Date,Description,Amount,Type\n"
            b"2026-04-01,Flat Rent April,25000,debit\n"
            b"2026-04-02,Zomato Dinner,720,debit\n"
            b"2026-04-03,Swiggy Lunch,390,debit\n"
        )

        transactions = streamlit_app.parse_bank_statement(raw_csv)
        everyday_transactions = streamlit_app.filter_everyday_transactions(transactions)
        everyday_insights = streamlit_app.generate_insights(everyday_transactions)
        rent_spend = streamlit_app.calculate_rent_spend(transactions)

        self.assertEqual(len(everyday_transactions), 2)
        self.assertEqual(rent_spend, streamlit_app.Decimal("25000.00"))
        self.assertEqual(everyday_insights.total_spend, streamlit_app.Decimal("1110.00"))
        self.assertEqual(everyday_insights.category_breakdown, {
            "food": streamlit_app.Decimal("1110.00"),
        })


if __name__ == "__main__":
    unittest.main()
