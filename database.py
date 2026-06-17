"""Database access layer for the AW Client Report Portal.

Plain sqlite3 — no ORM. The team has 6 clients (maybe 12 someday); this is
intentionally lightweight per the PRD's "no framework overhead" philosophy.
"""
import os
import sqlite3
from pathlib import Path
from datetime import date

DB_PATH = Path(os.environ.get("RAILWAY_DATABASE_PATH", Path(__file__).parent / "aw_portal.db"))
SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    with open(SCHEMA_PATH) as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Clients
# ---------------------------------------------------------------------------

def list_clients():
    conn = get_db()
    rows = conn.execute("""
        SELECT c.*,
               (SELECT MAX(report_date) FROM report_snapshots r WHERE r.client_id = c.id) AS last_report_date
        FROM clients c
        ORDER BY c.client1_name COLLATE NOCASE
    """).fetchall()
    conn.close()
    return rows


def get_client(client_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
    conn.close()
    return row


def create_client(data):
    conn = get_db()
    cur = conn.execute("""
        INSERT INTO clients (client1_name, client1_dob, client1_ssn4,
                              client2_name, client2_dob, client2_ssn4,
                              monthly_salary, monthly_expense_budget,
                              insurance_deductibles_total, trust_property_address, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data["client1_name"], data.get("client1_dob"), data.get("client1_ssn4"),
        data.get("client2_name") or None, data.get("client2_dob"), data.get("client2_ssn4"),
        float(data.get("monthly_salary") or 0), float(data.get("monthly_expense_budget") or 0),
        float(data.get("insurance_deductibles_total") or 0),
        data.get("trust_property_address"), data.get("notes"),
    ))
    client_id = cur.lastrowid

    # Auto-create the three Pinnacle bank accounts every client has, per the
    # TCC reference (Pinnacle Inflow / Outflow / Private Reserve). This saves
    # the team from re-adding these manually for every single client.
    for role, label in [("inflow", "Pinnacle Inflow"), ("outflow", "Pinnacle Outflow"),
                         ("private_reserve", "Pinnacle Private Reserve")]:
        conn.execute("""
            INSERT INTO accounts (client_id, owner, category, account_type, role, display_order)
            VALUES (?, 'joint', 'non_retirement', ?, ?, 0)
        """, (client_id, label, role))

    conn.commit()
    conn.close()
    return client_id


def update_client(client_id, data):
    conn = get_db()
    conn.execute("""
        UPDATE clients SET
            client1_name=?, client1_dob=?, client1_ssn4=?,
            client2_name=?, client2_dob=?, client2_ssn4=?,
            monthly_salary=?, monthly_expense_budget=?,
            insurance_deductibles_total=?, trust_property_address=?, notes=?,
            updated_at=datetime('now')
        WHERE id=?
    """, (
        data["client1_name"], data.get("client1_dob"), data.get("client1_ssn4"),
        data.get("client2_name") or None, data.get("client2_dob"), data.get("client2_ssn4"),
        float(data.get("monthly_salary") or 0), float(data.get("monthly_expense_budget") or 0),
        float(data.get("insurance_deductibles_total") or 0),
        data.get("trust_property_address"), data.get("notes"),
        client_id,
    ))
    conn.commit()
    conn.close()


def delete_client(client_id):
    conn = get_db()
    conn.execute("DELETE FROM clients WHERE id=?", (client_id,))
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Accounts
# ---------------------------------------------------------------------------

def list_accounts(client_id, include_archived=False):
    conn = get_db()
    q = "SELECT * FROM accounts WHERE client_id = ?"
    if not include_archived:
        q += " AND archived = 0"
    q += " ORDER BY category, display_order, id"
    rows = conn.execute(q, (client_id,)).fetchall()
    conn.close()
    return rows


def get_account(account_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM accounts WHERE id=?", (account_id,)).fetchone()
    conn.close()
    return row


def add_account(client_id, data):
    conn = get_db()
    cur = conn.execute("""
        INSERT INTO accounts (client_id, owner, category, account_type, account_number_last4,
                               interest_rate, has_cash_balance, role, show_on_sacs_page2, is_stale_default, display_order)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        client_id, data["owner"], data["category"], data["account_type"],
        data.get("account_number_last4"),
        float(data["interest_rate"]) if data.get("interest_rate") else None,
        1 if data.get("has_cash_balance") else 0,
        data.get("role") or None,
        1 if data.get("show_on_sacs_page2") else 0,
        1 if data.get("is_stale_default") else 0,
        int(data.get("display_order") or 0),
    ))
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def update_account(account_id, data):
    conn = get_db()
    conn.execute("""
        UPDATE accounts SET owner=?, category=?, account_type=?, account_number_last4=?,
            interest_rate=?, has_cash_balance=?, show_on_sacs_page2=?, is_stale_default=?
        WHERE id=?
    """, (
        data["owner"], data["category"], data["account_type"], data.get("account_number_last4"),
        float(data["interest_rate"]) if data.get("interest_rate") else None,
        1 if data.get("has_cash_balance") else 0,
        1 if data.get("show_on_sacs_page2") else 0,
        1 if data.get("is_stale_default") else 0,
        account_id,
    ))
    conn.commit()
    conn.close()


def archive_account(account_id):
    conn = get_db()
    conn.execute("UPDATE accounts SET archived=1 WHERE id=?", (account_id,))
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Report snapshots / balances
# ---------------------------------------------------------------------------

def latest_balance_for_account(client_id, account_id):
    """Return the most recent entered balance for this account, if any."""
    conn = get_db()
    row = conn.execute("""
        SELECT ab.balance, ab.cash_balance, rs.report_date
        FROM account_balances ab
        JOIN report_snapshots rs ON rs.id = ab.report_snapshot_id
        WHERE ab.account_id = ?
        ORDER BY rs.report_date DESC, rs.id DESC
        LIMIT 1
    """, (account_id,)).fetchone()
    conn.close()
    return row


def latest_balances_map(client_id):
    """account_id -> {balance, cash_balance, report_date} for the most recent snapshot per account."""
    conn = get_db()
    rows = conn.execute("""
        SELECT ab.account_id, ab.balance, ab.cash_balance, rs.report_date
        FROM account_balances ab
        JOIN report_snapshots rs ON rs.id = ab.report_snapshot_id
        JOIN accounts a ON a.id = ab.account_id
        WHERE a.client_id = ?
        AND rs.id = (
            SELECT rs2.id FROM report_snapshots rs2
            JOIN account_balances ab2 ON ab2.report_snapshot_id = rs2.id
            WHERE ab2.account_id = ab.account_id
            ORDER BY rs2.report_date DESC, rs2.id DESC LIMIT 1
        )
    """, (client_id,)).fetchall()
    conn.close()
    return {row["account_id"]: dict(row) for row in rows}


def create_report_snapshot(client_id, computed, balances):
    """
    computed: dict with inflow, outflow, excess, private_reserve_target,
              client1_retirement_total, client2_retirement_total,
              non_retirement_total, trust_value, grand_total, liabilities_total
    balances: list of dicts {account_id, balance, cash_balance, is_stale}
    """
    conn = get_db()
    cur = conn.execute("""
        INSERT INTO report_snapshots (client_id, report_date, inflow, outflow, excess,
            private_reserve_target, client1_retirement_total, client2_retirement_total,
            non_retirement_total, trust_value, grand_total, liabilities_total)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        client_id, date.today().isoformat(),
        computed["inflow"], computed["outflow"], computed["excess"],
        computed["private_reserve_target"],
        computed["client1_retirement_total"], computed["client2_retirement_total"],
        computed["non_retirement_total"], computed["trust_value"],
        computed["grand_total"], computed["liabilities_total"],
    ))
    snapshot_id = cur.lastrowid
    for b in balances:
        conn.execute("""
            INSERT INTO account_balances (report_snapshot_id, account_id, balance, cash_balance, is_stale)
            VALUES (?, ?, ?, ?, ?)
        """, (snapshot_id, b["account_id"], b["balance"], b.get("cash_balance"), 1 if b.get("is_stale") else 0))
    conn.commit()
    conn.close()
    return snapshot_id


def get_report_snapshot(snapshot_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM report_snapshots WHERE id=?", (snapshot_id,)).fetchone()
    conn.close()
    return row


def list_report_snapshots(client_id):
    conn = get_db()
    rows = conn.execute("""
        SELECT * FROM report_snapshots WHERE client_id=? ORDER BY report_date DESC, id DESC
    """, (client_id,)).fetchall()
    conn.close()
    return rows


def get_snapshot_balances(snapshot_id):
    conn = get_db()
    rows = conn.execute("""
        SELECT ab.*, a.owner, a.category, a.account_type, a.account_number_last4,
               a.interest_rate, a.has_cash_balance, a.role
        FROM account_balances ab
        JOIN accounts a ON a.id = ab.account_id
        WHERE ab.report_snapshot_id = ?
    """, (snapshot_id,)).fetchall()
    conn.close()
    return rows
