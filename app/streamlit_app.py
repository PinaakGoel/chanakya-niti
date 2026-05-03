from __future__ import annotations

from decimal import Decimal
from pathlib import Path
import sys

import pandas as pd
import streamlit as st

CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.services.insights import generate_insights
from app.services.parser import CSVParseError, parse_bank_statement


CURRENCY_FORMAT = "Rs. {:,.2f}"
SAMPLE_PATH = CURRENT_DIR / "samples" / "sample_statement.csv"
RENT_KEYWORDS = {"rent", "landlord", "flat rent", "house rent"}


def main() -> None:
    st.set_page_config(
        page_title="Spend Insights",
        layout="wide",
    )

    st.title("Spend Insights")
    st.caption("A simple way to understand where your money went.")

    _render_privacy_notice()

    uploaded_file, use_sample_data = _render_input_section()
    if use_sample_data:
        st.session_state["use_sample_data"] = True
    if uploaded_file is not None:
        st.session_state["use_sample_data"] = False

    should_use_sample_data = st.session_state.get("use_sample_data", False)
    if uploaded_file is None and not should_use_sample_data:
        _render_empty_state()
        return

    try:
        transactions = parse_transactions(uploaded_file, should_use_sample_data)
        transactions = categorize_transactions(transactions)
    except CSVParseError:
        st.error("We couldn't process this file. Please try another format.")
        return

    everyday_transactions = filter_everyday_transactions(transactions)
    rent_spend = calculate_rent_spend(transactions)
    all_spend_insights = generate_insights(transactions)
    everyday_insights = generate_insights(everyday_transactions)
    _render_month_summary(everyday_insights, all_spend_insights, rent_spend)
    _render_plain_english_insights(everyday_insights.actionable_insights)
    _render_category_breakdown(everyday_insights)
    _render_transactions_expander(transactions, everyday_transactions)


def parse_transactions(uploaded_file, use_sample_data: bool):
    # Uploaded files are read from Streamlit's in-memory buffer only.
    if use_sample_data:
        return parse_bank_statement(SAMPLE_PATH.read_bytes())

    return parse_bank_statement(uploaded_file.getvalue())


def categorize_transactions(transactions):
    # Categorization already happens during parsing; this wrapper keeps the UI flow explicit.
    return transactions


def filter_everyday_transactions(transactions):
    return [
        transaction
        for transaction in transactions
        if transaction.type == "debit" and not is_rent_transaction(transaction)
    ]


def calculate_rent_spend(transactions) -> Decimal:
    return sum(
        (
            transaction.amount
            for transaction in transactions
            if transaction.type == "debit" and is_rent_transaction(transaction)
        ),
        Decimal("0"),
    )


def is_rent_transaction(transaction) -> bool:
    merchant = transaction.merchant.casefold()
    return any(keyword in merchant for keyword in RENT_KEYWORDS)


def _render_privacy_notice() -> None:
    with st.container(border=True):
        st.subheader("Your data is safe")
        st.write("Your file is processed temporarily and not stored.")
        st.write("We do not save or share your financial data.")


def _render_input_section():
    left, right = st.columns([2, 1])

    with left:
        uploaded_file = st.file_uploader(
            "Upload your bank statement CSV",
            type=["csv"],
            accept_multiple_files=False,
        )

    with right:
        st.write("")
        st.write("")
        use_sample_data = st.button(
            "Try with sample data",
            width="stretch",
        )

    return uploaded_file, use_sample_data


def _render_empty_state() -> None:
    st.info("Upload a CSV or use sample data to see your spending summary.")

    if SAMPLE_PATH.exists():
        st.download_button(
            "Download sample CSV",
            SAMPLE_PATH.read_bytes(),
            file_name="sample_statement.csv",
            mime="text/csv",
        )


def _render_month_summary(
    everyday_insights,
    all_spend_insights,
    rent_spend: Decimal,
) -> None:
    st.header("Here's where your money is going")
    st.caption(
        "This view focuses on the frequent, spread-out expenses that are easy to lose track of."
    )

    first, second, third, fourth = st.columns(4)
    first.metric(
        "Total spend after rent",
        _format_money(everyday_insights.total_spend),
    )
    second.metric(
        "Top category",
        _top_category_metric(everyday_insights, 0),
    )
    third.metric(
        "Second category",
        _top_category_metric(everyday_insights, 1),
    )
    fourth.metric("Total outflow", _format_money(all_spend_insights.total_spend))

    rent_col, daily_col = st.columns(2)
    rent_col.metric("Rent separated out", _format_money(rent_spend))
    daily_col.metric(
        "Average per spending day",
        _format_money(everyday_insights.average_daily_spend),
    )


def _top_category_metric(insights, index: int) -> str:
    if len(insights.top_categories) <= index:
        return "-"

    category = insights.top_categories[index]
    return f"{category.category.title()} - {_format_money(category.total_spend)}"


def generate_plain_english_insights(transactions, insights) -> list[str]:
    return insights.actionable_insights[:3]


def generate_suggestions(transactions, insights) -> list[str]:
    return insights.actionable_insights[:3]


def _render_plain_english_insights(messages: list[str]) -> None:
    st.subheader("Top insights")
    for index, message in enumerate(messages[:3], start=1):
        st.info(f"{index}. {message}")


def _render_category_breakdown(insights) -> None:
    st.subheader("After-rent category breakdown")

    category_rows = [
        {"Category": category.title(), "Spend": float(amount)}
        for category, amount in sorted(
            insights.category_breakdown.items(),
            key=lambda item: item[1],
            reverse=True,
        )
    ]
    category_frame = pd.DataFrame(category_rows)

    if category_frame.empty:
        st.caption("No after-rent spending transactions found.")
        return

    st.bar_chart(category_frame, x="Category", y="Spend", height=280)


def _render_transactions_expander(transactions, everyday_transactions) -> None:
    everyday_frame = _transactions_frame(everyday_transactions)
    full_frame = _transactions_frame(transactions)

    with st.expander("View after-rent transactions"):
        st.dataframe(everyday_frame, width="stretch", hide_index=True)

    with st.expander("View all cleaned transactions"):
        st.dataframe(full_frame, width="stretch", hide_index=True)


def _transactions_frame(transactions) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Date": transaction.date.isoformat(),
                "Merchant": transaction.merchant,
                "Amount": _format_money(transaction.amount),
                "Type": transaction.type.title(),
                "Category": transaction.category.title(),
            }
            for transaction in transactions
        ]
    )


def _format_money(amount: Decimal) -> str:
    return CURRENCY_FORMAT.format(float(amount))


if __name__ == "__main__":
    main()
