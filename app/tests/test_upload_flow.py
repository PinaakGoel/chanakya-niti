from decimal import Decimal
from pathlib import Path
import sys
import unittest

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from app.main import app
from app.services.insights import generate_insights
from app.services.parser import parse_bank_statement


class UploadFlowTests(unittest.TestCase):
    def test_upload_returns_transactions_and_insights(self) -> None:
        client = TestClient(app)
        raw_csv = (
            b"Date,Description,Amount,Type\n"
            b"2026-04-01,UPI/P2M/123/ZOMATO LTD/ICICI,450,debit\n"
            b"2026-04-02,UPI/P2M/124/AIRTEL PREPAID/ICICI,799,debit\n"
            b"2026-04-03,SALARY CREDIT,100000,credit\n"
        )

        response = client.post(
            "/upload",
            files={"file": ("statement.csv", raw_csv, "text/csv")},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["count"], 3)
        self.assertEqual(payload["insights"]["total_spend"], 1249.0)
        self.assertEqual(
            payload["insights"]["category_breakdown"],
            {"bills": 799.0, "food": 450.0},
        )
        self.assertEqual(payload["transactions"][0]["merchant"], "Zomato Ltd")

    def test_parser_supports_bank_style_debit_credit_columns(self) -> None:
        raw_csv = (
            b"Txn Date,Narration,Withdrawal Amount,Deposit Amount\n"
            b"01/04/2026,UPI-P2M-123-SWIGGY-ICICI,325.50,\n"
            b"02/04/2026,NEFT SALARY,,90000\n"
            b"03/04/2026,POS DMART,2100,\n"
        )

        transactions = parse_bank_statement(raw_csv)
        insights = generate_insights(transactions)

        self.assertEqual([transaction.type for transaction in transactions], [
            "debit",
            "credit",
            "debit",
        ])
        self.assertEqual(transactions[0].merchant, "Swiggy")
        self.assertEqual(transactions[2].merchant, "Dmart")
        self.assertEqual(insights.total_spend, Decimal("2425.50"))


if __name__ == "__main__":
    unittest.main()
