# Personal Finance Insights API

FastAPI MVP for uploading a bank statement CSV, cleaning transactions, and returning categorized JSON.

## Folder Structure

```text
app/
  api/
    routes.py
  models/
    schemas.py
  services/
    categorizer.py
    parser.py
  main.py
requirements.txt
```

## Run Locally

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Upload Endpoint

`POST /upload`

Form field:

- `file`: CSV file with columns `Date`, `Description`, `Amount`, `Type`

Example response:

```json
{
  "count": 1,
  "transactions": [
    {
      "date": "2026-04-01",
      "merchant": "Starbucks",
      "amount": "5.75",
      "transaction_type": "debit",
      "category": "food"
    }
  ]
}
```
