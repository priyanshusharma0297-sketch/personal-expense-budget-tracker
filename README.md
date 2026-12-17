# Personal Expense & Budget Tracker

A Python + Streamlit + SQLite web dashboard for daily expenses and monthly budgets.

## Features
- Create or delete expenses with category, date, amount, and description
- Individual monthly budgets and 80%/over-budget alerts
- Category pie and bar charts, daily spending chart, total and remaining balance
- Export expenses to CSV and import CSV records (each import appends; duplicates possible)
- INR (₹) currency formatting

## Run locally

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

## Put the web app online (Streamlit Community Cloud)
1. Create a GitHub repository and upload `app.py`, `requirements.txt`, and this README. **Do not upload** your `expenses.db` file.
2. Open https://share.streamlit.io/ and sign into GitHub.
3. Choose **Create app**, select the repository and branch, and set the main file path to `app.py`.
4. Select **Deploy**. You will receive a shareable `streamlit.app` address.

### Important storage and privacy limitation
The example uses `expenses.db` on the machine running the app. On shared public hosting, **all visitors can view and edit the same expense data**, and local files may disappear when the host restarts or redeploys. This is a **learning/demo project**, not a secure multi-user financial app. Do not enter real personal or sensitive financial records while publicly hosted. For production, add sign-in, verified per-user authorization, and a managed persistent database.

## CSV format

```csv
spent_on,category,description,amount
2026-12-01,Food,Lunch,150.00
2026-12-02,Travel,Bus fare,40.00
```
Amounts must be positive; categories: Food, Travel, Bills, Shopping, Health, Education, Entertainment, Other. Importing the same CSV twice duplicates records.
