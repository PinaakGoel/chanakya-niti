from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from app.models.schemas import CategorySpend, Insights, MerchantSpend, Transaction

MONEY_QUANT = Decimal("0.01")
DISCRETIONARY_CATEGORIES = {
    "food",
    "groceries",
    "shopping",
    "travel",
    "lifestyle",
    "subscriptions",
    "personal care",
    "local payments",
}
FIXED_CATEGORIES = {
    "bills",
    "household help",
    "rent",
    "banking",
}
CATEGORY_ACTIONS = {
    "food": "Reducing just 2 orders per week can save about {savings}/month.",
    "groceries": "Planning one consolidated grocery run each week can save about {savings}/month.",
    "shopping": "Pausing one non-essential purchase cycle can save about {savings}/month.",
    "travel": "Bundling nearby errands or choosing lower-cost rides can save about {savings}/month.",
    "lifestyle": "Putting a hard cap on outings can save about {savings}/month.",
    "subscriptions": "Cancelling or downgrading one unused subscription can save about {savings}/month.",
    "local payments": "Reviewing these uncategorized local payments can reveal about {savings}/month of controllable spend.",
}


def generate_insights(transactions: list[Transaction]) -> Insights:
    debit_transactions = [
        transaction for transaction in transactions if transaction.type == "debit"
    ]

    total_spend = _quantize_money(
        sum((transaction.amount for transaction in debit_transactions), Decimal("0"))
    )
    category_breakdown = _category_breakdown(debit_transactions)
    top_categories = _top_categories(debit_transactions, total_spend)
    top_merchants = _top_merchants(debit_transactions)
    average_daily_spend = _average_daily_spend(debit_transactions, total_spend)
    actionable_insights = _actionable_insights(
        debit_transactions,
        total_spend,
        top_categories,
        top_merchants,
    )

    return Insights(
        total_spend=total_spend,
        category_breakdown=category_breakdown,
        top_categories=top_categories,
        top_merchants=top_merchants,
        average_daily_spend=average_daily_spend,
        actionable_insights=actionable_insights,
    )


def _category_breakdown(transactions: list[Transaction]) -> dict[str, Decimal]:
    totals: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    for transaction in transactions:
        totals[transaction.category] += transaction.amount

    return {
        category: _quantize_money(amount)
        for category, amount in sorted(totals.items())
    }


def _top_merchants(transactions: list[Transaction], limit: int = 3) -> list[MerchantSpend]:
    totals: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    counts: dict[str, int] = defaultdict(int)

    for transaction in transactions:
        totals[transaction.merchant] += transaction.amount
        counts[transaction.merchant] += 1

    ranked_merchants = sorted(
        totals.items(),
        key=lambda item: (item[1], counts[item[0]], item[0].casefold()),
        reverse=True,
    )

    return [
        MerchantSpend(
            merchant=merchant,
            total_spend=_quantize_money(amount),
            transaction_count=counts[merchant],
        )
        for merchant, amount in ranked_merchants[:limit]
    ]


def _top_categories(
    transactions: list[Transaction],
    total_spend: Decimal,
    limit: int = 2,
) -> list[CategorySpend]:
    totals: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    counts: dict[str, int] = defaultdict(int)

    for transaction in transactions:
        totals[transaction.category] += transaction.amount
        counts[transaction.category] += 1

    ranked_categories = sorted(
        totals.items(),
        key=lambda item: (item[1], counts[item[0]], item[0].casefold()),
        reverse=True,
    )

    return [
        CategorySpend(
            category=category,
            total_spend=_quantize_money(amount),
            transaction_count=counts[category],
            spend_share_percent=_percentage(amount, total_spend),
        )
        for category, amount in ranked_categories[:limit]
    ]


def _average_daily_spend(
    transactions: list[Transaction],
    total_spend: Decimal,
) -> Decimal:
    spend_dates = {transaction.date for transaction in transactions}
    if not spend_dates:
        return Decimal("0.00")

    return _quantize_money(total_spend / Decimal(len(spend_dates)))


def _actionable_insights(
    transactions: list[Transaction],
    total_spend: Decimal,
    top_categories: list[CategorySpend],
    top_merchants: list[MerchantSpend],
    limit: int = 3,
) -> list[str]:
    if not transactions or total_spend == Decimal("0.00"):
        return ["No debit spending was found, so there is nothing to optimize yet."]

    ranked_categories = _rank_categories_for_action(transactions)
    flexible_total = _flexible_spend(transactions)
    fixed_total = _fixed_spend(transactions)
    strongest_habit = _strongest_habit(ranked_categories, transactions)
    highest_avoidable = _highest_avoidable_category(ranked_categories)

    insights: list[str] = []
    primary = _primary_insight(
        strongest_habit,
        highest_avoidable,
        total_spend,
        transactions,
    )
    if primary:
        insights.append(primary)

    flexible_share = _percentage(flexible_total, total_spend)
    fixed_share = _percentage(fixed_total, total_spend)
    insights.append(
        f"{_format_money(flexible_total)} of your spending is flexible "
        f"({flexible_share}% of the total), while fixed spend is {_format_money(fixed_total)} "
        f"({fixed_share}%). This stands out because the flexible bucket is where cuts actually work; "
        "set one monthly cap for food, shopping, lifestyle, and rides together instead of reviewing them separately."
    )

    repeated_merchant = _top_repeated_merchant(top_merchants)
    if repeated_merchant is not None:
        average = _quantize_money(
            repeated_merchant.total_spend / Decimal(repeated_merchant.transaction_count)
        )
        weekly_frequency = _weekly_frequency(
            repeated_merchant.transaction_count,
            transactions,
        )
        savings = _quantize_money(average * Decimal(min(repeated_merchant.transaction_count, 4)))
        insights.append(
            f"{repeated_merchant.merchant} appears {repeated_merchant.transaction_count} times "
            f"(~{weekly_frequency} times/week) for {_format_money(repeated_merchant.total_spend)}. "
            f"This stands out because one repeated merchant has become a routine, not a one-off. "
            f"Skip one visit a week and you can save about {_format_money(savings)}/month."
        )

    if len(insights) < limit and highest_avoidable is not None:
        insights.append(
            _avoidable_category_message(highest_avoidable, total_spend, transactions)
        )

    unique_messages = _dedupe_insights(insights)
    if unique_messages:
        return unique_messages[:limit]

    top_category = _rank_categories_for_action(transactions)[0]
    category_name = str(top_category["category"])
    amount = _quantize_money(top_category["total"])
    count = int(top_category["count"])
    share = _percentage(amount, total_spend)
    average = _quantize_money(amount / Decimal(count))
    return [
        f"You spent {_format_money(amount)} on {category_name.title()} across "
        f"{count} transaction{_plural(count)}, averaging {_format_money(average)} each. "
        f"This stands out because it is {share}% of your spend even though it may be less flexible. "
        "Separate fixed payments from optional spends, then review the plan, vendor, or billing cycle."
    ]


def _primary_insight(
    strongest_habit: dict[str, object] | None,
    highest_avoidable: dict[str, object] | None,
    total_spend: Decimal,
    transactions: list[Transaction],
) -> str | None:
    if strongest_habit is None and highest_avoidable is None:
        return None

    if strongest_habit is None:
        return _avoidable_category_message(highest_avoidable, total_spend, transactions)
    if highest_avoidable is None:
        return _habit_message(strongest_habit, total_spend, transactions)

    habit_count = int(strongest_habit["count"])
    avoidable_amount = _quantize_money(highest_avoidable["total"])
    habit_amount = _quantize_money(strongest_habit["total"])

    if habit_count >= 6 or habit_amount >= avoidable_amount * Decimal("0.75"):
        return _habit_message(strongest_habit, total_spend, transactions)

    return _avoidable_category_message(highest_avoidable, total_spend, transactions)


def _habit_message(
    category: dict[str, object],
    total_spend: Decimal,
    transactions: list[Transaction],
) -> str:
    category_name = str(category["category"])
    amount = _quantize_money(category["total"])
    count = int(category["count"])
    average = _quantize_money(amount / Decimal(count))
    share = _percentage(amount, total_spend)
    weekly_frequency = _weekly_frequency(count, transactions)
    savings = _category_savings(category_name, average, count)
    action_template = CATEGORY_ACTIONS.get(
        category_name,
        "Setting a monthly cap here can save about {savings}/month.",
    )

    return (
        f"{category_name.title()} is the habit to look at: {count} transactions "
        f"(~{weekly_frequency} times/week) cost {_format_money(amount)}, averaging "
        f"{_format_money(average)} each. This stands out because it is {share}% of spend "
        "and repeats often enough to become invisible. "
        f"{action_template.format(savings=_format_money(savings))}"
    )


def _avoidable_category_message(
    category: dict[str, object],
    total_spend: Decimal,
    transactions: list[Transaction],
) -> str:
    category_name = str(category["category"])
    amount = _quantize_money(category["total"])
    count = int(category["count"])
    average = _quantize_money(amount / Decimal(count))
    share = _percentage(amount, total_spend)
    weekly_frequency = _weekly_frequency(count, transactions)
    savings = _category_savings(category_name, average, count)
    action_template = CATEGORY_ACTIONS.get(
        category_name,
        "Setting a monthly cap here can save about {savings}/month.",
    )

    return (
        f"Your biggest avoidable bucket is {category_name.title()}: {_format_money(amount)} "
        f"across {count} transaction{_plural(count)} (~{weekly_frequency} times/week). "
        f"This stands out because it absorbs {share}% of spend before fixed costs are even the issue. "
        f"{action_template.format(savings=_format_money(savings))}"
    )


def _rank_categories_for_action(transactions: list[Transaction]) -> list[dict[str, object]]:
    totals: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    counts: dict[str, int] = defaultdict(int)

    for transaction in transactions:
        totals[transaction.category] += transaction.amount
        counts[transaction.category] += 1

    return [
        {"category": category, "total": amount, "count": counts[category]}
        for category, amount in sorted(
            totals.items(),
            key=lambda item: (item[1], counts[item[0]], item[0].casefold()),
            reverse=True,
        )
    ]


def _flexible_spend(transactions: list[Transaction]) -> Decimal:
    return _quantize_money(
        sum(
            (
                transaction.amount
                for transaction in transactions
                if transaction.category in DISCRETIONARY_CATEGORIES
            ),
            Decimal("0"),
        )
    )


def _fixed_spend(transactions: list[Transaction]) -> Decimal:
    return _quantize_money(
        sum(
            (
                transaction.amount
                for transaction in transactions
                if transaction.category in FIXED_CATEGORIES
            ),
            Decimal("0"),
        )
    )


def _strongest_habit(
    ranked_categories: list[dict[str, object]],
    transactions: list[Transaction],
) -> dict[str, object] | None:
    candidates = [
        category
        for category in ranked_categories
        if category["category"] in DISCRETIONARY_CATEGORIES and int(category["count"]) >= 2
    ]
    if not candidates:
        return None

    return max(
        candidates,
        key=lambda category: (
            int(category["count"]),
            _weekly_frequency(int(category["count"]), transactions),
            category["total"],
        ),
    )


def _highest_avoidable_category(
    ranked_categories: list[dict[str, object]],
) -> dict[str, object] | None:
    for category in ranked_categories:
        if category["category"] in DISCRETIONARY_CATEGORIES:
            return category

    return None


def _top_repeated_merchant(
    top_merchants: list[MerchantSpend],
) -> MerchantSpend | None:
    repeated_merchants = [
        merchant for merchant in top_merchants if merchant.transaction_count >= 2
    ]
    if not repeated_merchants:
        return None

    return max(
        repeated_merchants,
        key=lambda merchant: (merchant.transaction_count, merchant.total_spend),
    )


def _weekly_frequency(count: int, transactions: list[Transaction]) -> Decimal:
    dates = [transaction.date for transaction in transactions]
    if not dates:
        return Decimal("0.0")

    day_span = max((max(dates) - min(dates)).days + 1, 7)
    weeks = Decimal(day_span) / Decimal("7")
    return (Decimal(count) / weeks).quantize(Decimal("0.1"))


def _category_savings(category: str, average_amount: Decimal, count: int) -> Decimal:
    monthly_reduction_count = Decimal("1")
    if count >= 8:
        monthly_reduction_count = Decimal("8")
    elif count >= 4:
        monthly_reduction_count = Decimal("4")
    elif count >= 2:
        monthly_reduction_count = Decimal("2")

    if category == "subscriptions":
        monthly_reduction_count = Decimal("1")

    return _quantize_money(average_amount * monthly_reduction_count)


def _dedupe_insights(messages: list[str]) -> list[str]:
    seen_topics: set[str] = set()
    unique_messages: list[str] = []
    for message in messages:
        topic = message.split(" across ", 1)[0].split(" repeated ", 1)[0]
        if topic in seen_topics:
            continue
        seen_topics.add(topic)
        unique_messages.append(message)

    return unique_messages


def _percentage(amount: Decimal, total: Decimal) -> int:
    if total == Decimal("0.00"):
        return 0

    return round(float(amount / total * Decimal("100")))


def _format_money(amount: Decimal) -> str:
    return f"Rs. {amount:,.2f}"


def _plural(count: int) -> str:
    return "" if count == 1 else "s"


def _quantize_money(amount: Decimal) -> Decimal:
    return amount.quantize(MONEY_QUANT)
