# Spend Insights

A minimal Streamlit app for understanding everyday spending from a bank statement CSV.

The main view separates rent from the rest of the month, then focuses insights on frequent after-rent expenses like food delivery, groceries, shopping, travel, and bills.

## Run Locally

From this directory:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## CSV Input

The app accepts CSV files with either:

```csv
Date,Description,Amount,Type
2026-04-01,UPI/P2M/123/ZOMATO LTD/ICICI,450,debit
```

or bank-style debit and credit columns:

```csv
Txn Date,Narration,Withdrawal Amount,Deposit Amount
01/04/2026,UPI-P2M-123-SWIGGY-ICICI,325.50,
```

## Privacy

Uploaded files are processed in memory. The app does not store uploaded files or write transaction data to logs.

## Streamlit Cloud

Use `app.py` as the app entrypoint and `requirements.txt` as the dependency file.
