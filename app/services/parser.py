from __future__ import annotations

import csv
from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import StringIO
import re

from app.models.schemas import Transaction
from app.services.categorizer import categorize_transaction

DATE_ALIASES = {
    "date",
    "posting date",
    "transaction date",
    "txn date",
    "value date",
}
DESCRIPTION_ALIASES = {
    "description",
    "details",
    "merchant",
    "narration",
    "particulars",
    "remarks",
    "transaction details",
}
AMOUNT_ALIASES = {
    "amount",
    "transaction amount",
}
TYPE_ALIASES = {
    "cr dr",
    "credit debit",
    "debit credit",
    "dr cr",
    "transaction type",
    "type",
}
DEBIT_ALIASES = {
    "debit",
    "debit amount",
    "paid out",
    "withdrawal",
    "withdrawal amount",
    "withdrawals",
}
CREDIT_ALIASES = {
    "credit",
    "credit amount",
    "deposit",
    "deposit amount",
    "deposits",
    "paid in",
}
MERCHANT_NOISE_TOKENS = {
    "imps",
    "inb",
    "neft",
    "p2a",
    "p2m",
    "pay",
    "pos",
    "rtgs",
    "upi",
}
OUTPUT_COLUMNS = ["date", "merchant", "amount", "type", "category"]


class CSVParseError(ValueError):
    pass


def parse_bank_statement(raw_csv: bytes) -> list[Transaction]:
    rows, fieldnames = _read_csv(raw_csv)
    columns = _resolve_columns(fieldnames)
    records = _clean_transactions(rows, columns)

    return [Transaction(**record) for record in records]


def _read_csv(raw_csv: bytes) -> tuple[list[dict[str, str]], list[str]]:
    try:
        decoded_csv = raw_csv.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CSVParseError("CSV must be UTF-8 encoded.") from exc

    try:
        reader = csv.DictReader(StringIO(decoded_csv))
        if not reader.fieldnames:
            raise CSVParseError("CSV contains no header row.")

        return list(reader), list(reader.fieldnames)
    except csv.Error as exc:
        raise CSVParseError("CSV could not be parsed. Check the file format.") from exc


def _resolve_columns(fieldnames: Sequence[str]) -> dict[str, str | None]:
    if not fieldnames:
        raise CSVParseError("CSV contains no rows.")

    columns = {
        "date": _find_column(fieldnames, DATE_ALIASES),
        "description": _find_column(fieldnames, DESCRIPTION_ALIASES),
        "amount": _find_column(fieldnames, AMOUNT_ALIASES),
        "type": _find_column(fieldnames, TYPE_ALIASES),
        "debit": _find_column(fieldnames, DEBIT_ALIASES),
        "credit": _find_column(fieldnames, CREDIT_ALIASES),
    }

    missing = []
    if columns["date"] is None:
        missing.append("date")
    if columns["description"] is None:
        missing.append("description")
    if columns["amount"] is None and columns["debit"] is None and columns["credit"] is None:
        missing.append("amount or debit/credit")

    if missing:
        available_columns = ", ".join(str(column) for column in fieldnames)
        required_columns = ", ".join(missing)
        raise CSVParseError(
            "CSV is missing required transaction column(s): "
            f"{required_columns}. Available columns: {available_columns}."
        )

    return columns


def _clean_transactions(
    rows: list[dict[str, str]],
    columns: dict[str, str | None],
) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []

    date_column = columns["date"]
    description_column = columns["description"]

    for row in rows:
        raw_date = row.get(date_column or "")
        raw_description = row.get(description_column or "")
        if _is_blank(raw_date) or _is_blank(raw_description):
            continue

        transaction_date = _parse_date(raw_date)
        merchant = _clean_merchant(raw_description)
        amount = _clean_amount(row, columns)
        if transaction_date is None or merchant is None or amount is None:
            continue

        records.append(
            {
                "date": transaction_date,
                "merchant": merchant,
                "amount": amount,
                "type": _clean_transaction_type(row, columns),
                "category": categorize_transaction(raw_description),
            }
        )

    if not records:
        raise CSVParseError("CSV does not contain any valid transactions.")

    return records


def _find_column(columns: Sequence[str], aliases: set[str]) -> str | None:
    normalized_aliases = {_normalize_header(alias) for alias in aliases}
    for column in columns:
        if _normalize_header(str(column)) in normalized_aliases:
            return str(column)

    return None


def _normalize_header(header: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", " ", header.casefold())
    return " ".join(normalized.split())


def _parse_date(value: object) -> date | None:
    if _is_blank(value):
        return None

    raw_date = str(value).strip()
    date_formats = (
        "%Y-%m-%d",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%d.%m.%Y",
        "%d-%m-%y",
        "%d/%m/%y",
        "%d.%m.%y",
        "%d %b %Y",
        "%d-%b-%Y",
        "%d %B %Y",
        "%m/%d/%Y",
        "%m-%d-%Y",
    )

    for date_format in date_formats:
        try:
            return datetime.strptime(raw_date, date_format).date()
        except ValueError:
            continue

    try:
        return datetime.fromisoformat(raw_date).date()
    except ValueError:
        return None


def _clean_merchant(description: object) -> str | None:
    if _is_blank(description):
        return None

    merchant = " ".join(str(description).strip().split())
    merchant = _extract_merchant_from_description(merchant)
    return merchant or None


def _extract_merchant_from_description(description: str) -> str:
    tokens = [
        token.strip()
        for token in re.split(r"[/|\\:\-_]+", description)
        if token.strip()
    ]

    for token in tokens:
        token = _strip_leading_noise_words(token)
        normalized_token = _normalize_header(token)
        if normalized_token in MERCHANT_NOISE_TOKENS:
            continue
        if normalized_token.isdigit() or len(normalized_token) < 3:
            continue
        if not any(character.isalpha() for character in normalized_token):
            continue

        return " ".join(token.split()).title()

    return description.title()


def _strip_leading_noise_words(token: str) -> str:
    words = token.split()
    while words and _normalize_header(words[0]) in MERCHANT_NOISE_TOKENS:
        words = words[1:]

    return " ".join(words)


def _clean_amount(
    row: dict[str, str],
    columns: dict[str, str | None],
) -> Decimal | None:
    amount_column = columns["amount"]
    if amount_column is not None:
        amount = _parse_amount(row[amount_column])
        if amount is None:
            return None

        return abs(amount)

    debit_column = columns["debit"]
    credit_column = columns["credit"]
    debit_amount = _parse_amount(row[debit_column]) if debit_column is not None else None
    credit_amount = _parse_amount(row[credit_column]) if credit_column is not None else None

    if debit_amount is not None and debit_amount != Decimal("0.00"):
        return abs(debit_amount)
    if credit_amount is not None and credit_amount != Decimal("0.00"):
        return abs(credit_amount)

    return None


def _parse_amount(amount: object) -> Decimal | None:
    if _is_blank(amount):
        return None

    normalized_amount = str(amount).strip()
    if not normalized_amount:
        return None

    normalized_amount = (
        normalized_amount.replace("\u20b9", "")
        .replace("INR", "")
        .replace("Rs.", "")
        .replace("Rs", "")
        .replace("$", "")
        .replace(",", "")
        .replace("(", "-")
        .replace(")", "")
    )

    try:
        return Decimal(normalized_amount).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None


def _clean_transaction_type(
    row: dict[str, str],
    columns: dict[str, str | None],
) -> str:
    debit_column = columns["debit"]
    credit_column = columns["credit"]
    if debit_column is not None and _has_non_zero_amount(row[debit_column]):
        return "debit"
    if credit_column is not None and _has_non_zero_amount(row[credit_column]):
        return "credit"

    type_column = columns["type"]
    if type_column is not None:
        normalized_type = _normalize_transaction_type(row[type_column])
        if normalized_type != "unknown":
            return normalized_type

    amount_column = columns["amount"]
    if amount_column is not None:
        amount = _parse_amount(row[amount_column])
        if amount is not None and amount < Decimal("0"):
            return "debit"

    return "unknown"


def _normalize_transaction_type(transaction_type: object) -> str:
    if _is_blank(transaction_type):
        return "unknown"

    cleaned_type = _normalize_header(str(transaction_type))
    if cleaned_type in {"debit", "debited", "dr", "paid", "withdrawal"}:
        return "debit"
    if cleaned_type in {"credit", "credited", "cr", "deposit", "refund"}:
        return "credit"

    return "unknown"


def _has_non_zero_amount(amount: object) -> bool:
    parsed_amount = _parse_amount(amount)
    return parsed_amount is not None and parsed_amount != Decimal("0.00")


def _is_blank(value: object) -> bool:
    return value is None or not str(value).strip()
