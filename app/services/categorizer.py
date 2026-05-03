from __future__ import annotations


CATEGORY_KEYWORDS: dict[str, set[str]] = {
    "food": {
        "cafe",
        "coffee",
        "dominos",
        "doordash",
        "dunkin",
        "food",
        "freshmenu",
        "grocery",
        "kfc",
        "mcdonald",
        "pizza",
        "restaurant",
        "starbucks",
        "swiggy",
        "ubereats",
        "zomato",
    },
    "groceries": {
        "bigbasket",
        "blinkit",
        "dmart",
        "fresh",
        "grocery",
        "groceries",
        "instamart",
        "more supermarket",
        "reliance fresh",
        "reliance smart",
        "spencer",
        "supermarket",
        "zepto",
    },
    "travel": {
        "airbnb",
        "airline",
        "airport",
        "auto",
        "booking",
        "bus",
        "fastag",
        "flight",
        "fuel",
        "gas",
        "goibibo",
        "hotel",
        "indigo",
        "irctc",
        "lyft",
        "makemytrip",
        "metro",
        "ola",
        "petrol",
        "rapido",
        "taxi",
        "train",
        "uber",
    },
    "shopping": {
        "ajio",
        "amazon",
        "big bazaar",
        "best buy",
        "dmart",
        "flipkart",
        "myntra",
        "nykaa",
        "reliance digital",
        "costco",
        "ebay",
        "mall",
        "meesho",
        "shop",
        "store",
        "target",
        "walmart",
    },
    "lifestyle": {
        "bar",
        "barbeque nation",
        "beer",
        "bookmyshow",
        "cinema",
        "club",
        "clubbing",
        "decathlon",
        "drinks",
        "gym",
        "liquor",
        "movie",
        "pvr",
        "salon",
        "spa",
        "sports",
        "theatre",
    },
    "bills": {
        "act fibernet",
        "airtel",
        "bill",
        "broadband",
        "bsnl",
        "dth",
        "electric",
        "electricity",
        "gas bill",
        "insurance",
        "internet",
        "jio",
        "mobile",
        "phone",
        "postpaid",
        "prepaid",
        "rent",
        "subscription",
        "tata play",
        "utility",
        "vi",
        "vodafone",
        "water",
    },
    "subscriptions": {
        "apple",
        "google play",
        "hotstar",
        "netflix",
        "prime video",
        "spotify",
        "subscription",
        "youtube premium",
    },
    "healthcare": {
        "apollo",
        "clinic",
        "diagnostic",
        "doctor",
        "hospital",
        "medical",
        "medicine",
        "pharmacy",
    },
    "household help": {
        "cook",
        "driver",
        "househelp",
        "maid",
        "nanny",
        "salary",
        "security",
    },
    "banking": {
        "bank charge",
        "charges",
        "emi",
        "fee",
        "interest",
        "loan",
        "penalty",
    },
    "cash withdrawal": {
        "atm",
        "cash withdrawal",
        "nwd",
    },
}

CATEGORY_PRIORITY = (
    "groceries",
    "lifestyle",
    "food",
    "travel",
    "shopping",
    "subscriptions",
    "bills",
    "healthcare",
    "household help",
    "banking",
    "cash withdrawal",
)


def categorize_transaction(description: str) -> str:
    normalized_description = description.casefold()

    for category in CATEGORY_PRIORITY:
        keywords = CATEGORY_KEYWORDS[category]
        if any(keyword in normalized_description for keyword in keywords):
            return category

    return _fallback_category(normalized_description)


def _fallback_category(normalized_description: str) -> str:
    if any(token in normalized_description for token in {"upi", "p2m", "pos", "card"}):
        return "local payments"
    if any(token in normalized_description for token in {"imps", "neft", "rtgs", "p2a"}):
        return "bank transfers"
    if any(token in normalized_description for token in {"refund", "reversal", "cashback"}):
        return "refunds"

    return "uncategorized spend"
