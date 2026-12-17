"""Personal expense and budget tracker. Run: streamlit run app.py"""
import io
import os
import sqlite3
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

CATEGORIES = ["Food", "Travel", "Bills", "Shopping", "Health", "Education", "Entertainment", "Other"]
DB_PATH = Path(os.getenv("EXPENSE_DB", "expenses.db"))


def connect():
    conn = sqlite3.connect(DB_PATH, timeout=20)
    conn.execute("PRAGMA busy_timeout = 20000")
    conn.execute("""CREATE TABLE IF NOT EXISTS expenses (
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       spent_on TEXT NOT NULL,
       category TEXT NOT NULL,
       description TEXT NOT NULL DEFAULT '',
       amount REAL NOT NULL CHECK(amount > 0)
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS budgets (
       month TEXT PRIMARY KEY,
       amount REAL NOT NULL CHECK(amount > 0)
    )""")
    conn.commit()
    return conn


def expenses_df(conn):
    return pd.read_sql_query("SELECT id, spent_on, category, description, amount FROM expenses ORDER BY spent_on DESC, id DESC", conn)


def money(value):
    return f"₹{value:,.2f}"


def import_csv(conn, uploaded):
    df = pd.read_csv(uploaded, dtype=str).fillna("")
    required = {"spent_on", "category", "description", "amount"}
    if not required.issubset(df.columns):
        raise ValueError("CSV must have columns: spent_on, category, description, amount")
    if len(df) > 10000:
        raise ValueError("Maximum 10,000 rows per import")
    records = []
    for i, row in df.iterrows():
        try:
            when = date.fromisoformat(row["spent_on"].strip())
            category = row["category"].strip()
            amount = float(row["amount"])
            if category not in CATEGORIES or not (0 < amount <= 1_000_000_000) or not pd.notna(amount):
                raise ValueError("invalid category or amount")
            notes = row["description"].strip()[:300]
            records.append((when.isoformat(), category, notes, amount))
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Invalid data at CSV row {i+2}: {exc}") from exc
    with conn:
        conn.executemany("INSERT INTO expenses(spent_on, category, description, amount) VALUES(?,?,?,?)", records)
    return len(records)


st.set_page_config(page_title="Expense & Budget Tracker", page_icon="💸", layout="wide")
st.title("💸 Personal Expense & Budget Tracker")
st.caption("Log expenses • Set monthly limits • Visualize spending • Export your data")
st.info("This project uses a local SQLite file. On public/shared hosting, the database may be shared or reset. Do not enter real sensitive financial data without private storage and authentication.", icon="🔒")
conn = connect()
with st.sidebar:
    st.subheader("Settings")
    today = date.today()
    month = st.text_input("Month (YYYY-MM)", value=today.strftime("%Y-%m"), max_chars=7)
    try:
        selected_month = date.fromisoformat(month + "-01").strftime("%Y-%m")
        if selected_month != month:
            raise ValueError()
    except ValueError:
        st.error("Enter a valid month, e.g. 2026-12")
        st.stop()
    st.caption("Currency: INR (₹)")

all_expenses = expenses_df(conn)
monthly = all_expenses[all_expenses["spent_on"].str.startswith(selected_month)].copy()
total = float(monthly["amount"].sum())
row = conn.execute("SELECT amount FROM budgets WHERE month = ?", (selected_month,)).fetchone()
budget = float(row[0]) if row else 0.0
balance = budget - total

c1,c2,c3,c4 = st.columns(4)
c1.metric("Spent this month", money(total))
c2.metric("Monthly budget", money(budget) if budget else "Not set")
c3.metric("Remaining", money(balance) if budget else "Not set")
c4.metric("Transactions", len(monthly))
if budget:
    st.progress(min(total / budget, 1.0), text=f"{total / budget:.0%} of monthly budget used")
    if total > budget:
        st.error(f"⚠️ Budget exceeded by {money(total - budget)}")
    elif total >= budget * 0.8:
        st.warning("⚠️ You have used at least 80% of your budget")

tab1, tab2, tab3, tab4 = st.tabs(["➕ Add expense", "📊 Dashboard", "🎯 Budget", "📁 Data management"])
with tab1:
    st.subheader("Log a new expense")
    with st.form("add_expense", clear_on_submit=True):
        col1, col2 = st.columns(2)
        when = col1.date_input("Date", value=today)
        category = col2.selectbox("Category", CATEGORIES)
        amount = col1.number_input("Amount (₹)", min_value=0.01, max_value=1_000_000_000.0, value=100.0, step=10.0)
        description = col2.text_input("Description (optional)", max_chars=300)
        submitted = st.form_submit_button("Save expense", type="primary")
        if submitted:
            with conn:
                conn.execute("INSERT INTO expenses(spent_on, category, description, amount) VALUES(?,?,?,?)", (when.isoformat(), category, description.strip(), amount))
            st.success("Expense saved!")
            st.rerun()

with tab2:
    st.subheader(f"Spending insights for {selected_month}")
    if monthly.empty:
        st.info("No expenses for this month. Add one to see charts.")
    else:
        grouped = monthly.groupby("category")["amount"].sum().sort_values(ascending=False)
        left, right = st.columns(2)
        with left:
            fig, ax = plt.subplots(figsize=(5.5, 4))
            ax.pie(grouped.values, labels=grouped.index, autopct=lambda p: f"{p:.1f}%" if p >= 3 else "", startangle=90)
            ax.set_title("Spending by category")
            st.pyplot(fig)
            plt.close(fig)
        with right:
            fig, ax = plt.subplots(figsize=(5.5, 4))
            ax.bar(grouped.index, grouped.values, color="#4472C4")
            ax.set_ylabel("Amount (₹)")
            ax.set_title("Category totals")
            ax.tick_params(axis="x", rotation=35)
            fig.tight_layout()
            st.pyplot(fig)
            plt.close(fig)
        daily = monthly.groupby("spent_on", as_index=False)["amount"].sum().sort_values("spent_on")
        st.subheader("Daily spending")
        st.line_chart(daily.set_index("spent_on")["amount"])
        st.subheader("This month's expenses")
        st.dataframe(monthly, hide_index=True, use_container_width=True)

with tab3:
    st.subheader(f"Set budget for {selected_month}")
    with st.form("budget_form"):
        limit = st.number_input("Monthly spending limit (₹)", min_value=1.0, max_value=1_000_000_000.0, value=budget if budget > 0 else 10000.0, step=500.0)
        if st.form_submit_button("Save monthly budget", type="primary"):
            with conn:
                conn.execute("INSERT INTO budgets(month, amount) VALUES(?, ?) ON CONFLICT(month) DO UPDATE SET amount=excluded.amount", (selected_month, limit))
            st.success("Budget saved")
            st.rerun()

with tab4:
    st.subheader("All expenses")
    st.dataframe(all_expenses, hide_index=True, use_container_width=True)
    csv = all_expenses[["spent_on", "category", "description", "amount"]].to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Download expenses CSV", data=csv, file_name="expenses.csv", mime="text/csv")
    st.markdown("**Import previously exported CSV**")
    st.caption("Columns: spent_on (YYYY-MM-DD), category, description, amount. Import appends rows, including duplicates if uploaded twice.")
    with st.form("import_form"):
        upload = st.file_uploader("Choose CSV", type=["csv"])
        if st.form_submit_button("Import CSV"):
            if upload is None:
                st.warning("Choose a CSV file first.")
            else:
                try:
                    count = import_csv(conn, upload)
                    st.success(f"Imported {count} expenses")
                    st.rerun()
                except (ValueError, pd.errors.ParserError, UnicodeDecodeError) as exc:
                    st.error(str(exc))
    st.markdown("**Delete an expense**")
    if not all_expenses.empty:
        choices = {f"#{int(row.id)} | {row.spent_on} | {row.category} | {money(row.amount)}": int(row.id) for row in all_expenses.itertuples()}
        with st.form("delete_form"):
            selected = st.selectbox("Expense to delete", list(choices))
            acknowledge = st.checkbox("I understand this cannot be undone")
            if st.form_submit_button("Delete selected expense"):
                if not acknowledge:
                    st.warning("Check the confirmation box first.")
                else:
                    with conn:
                        conn.execute("DELETE FROM expenses WHERE id = ?", (choices[selected],))
                    st.success("Expense deleted")
                    st.rerun()
conn.close()
