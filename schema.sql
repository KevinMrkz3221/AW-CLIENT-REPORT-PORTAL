-- AW Client Report Portal — Schema v1
-- Design notes (judgment calls, since PRD doesn't specify exact data model):
--
-- 1. "Inflow"/"Outflow" in SACS are static MONTHLY RATES (salary, agreed expense
--    budget) stored on the client record — confirmed in transcript: "those numbers
--    are kind of set... not a big deal for us to manage". They rarely change.
--
-- 2. But the TCC screenshot ALSO shows three Pinnacle bank accounts ("Pinnacle
--    Inflow", "Pinnacle Outflow", "Pinnacle Private Reserve") with real CURRENT
--    BALANCES that DO change quarterly (the inflow/outflow accounts hover near the
--    $1,000 floor since money sweeps through them automatically; private reserve
--    accumulates). These are modeled as regular accounts with a `role` tag so the
--    quarterly entry form knows to surface them, separate from the static rate.
--
-- 3. Trust is modeled as a special account (category='trust') holding the Zillow
--    Zestimate value, re-entered each quarter.

CREATE TABLE IF NOT EXISTS clients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client1_name TEXT NOT NULL,
    client1_dob TEXT,
    client1_ssn4 TEXT,
    client2_name TEXT,                 -- NULL if single client
    client2_dob TEXT,
    client2_ssn4 TEXT,
    monthly_salary REAL NOT NULL DEFAULT 0,        -- SACS Inflow rate
    monthly_expense_budget REAL NOT NULL DEFAULT 0, -- SACS Outflow rate (the "X")
    insurance_deductibles_total REAL NOT NULL DEFAULT 0, -- for Private Reserve target
    trust_property_address TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- One row per account/bubble. Both retirement & non-retirement bubbles, the trust
-- bubble, and liability line-items all live here, distinguished by `category`.
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    owner TEXT NOT NULL CHECK(owner IN ('client1','client2','joint')),
    category TEXT NOT NULL CHECK(category IN ('retirement','non_retirement','trust','liability')),
    account_type TEXT NOT NULL,         -- e.g. "Roth IRA", "401K", "Brokerage", "Mortgage"
    account_number_last4 TEXT,
    interest_rate REAL,                 -- liabilities only
    has_cash_balance INTEGER NOT NULL DEFAULT 0,  -- investment accounts show a cash sub-bubble
    role TEXT CHECK(role IN ('inflow','outflow','private_reserve', NULL)), -- SACS-linked accounts
    show_on_sacs_page2 INTEGER NOT NULL DEFAULT 0, -- flags the Schwab/investment account shown on SACS pg.2
    is_stale_default INTEGER NOT NULL DEFAULT 0,  -- e.g. stock option valuations updated 1x/year
    display_order INTEGER NOT NULL DEFAULT 0,
    archived INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- One snapshot per "Generate Report" click. Stores the inflow/outflow rate used
-- (in case the static rate changes later, history stays accurate) plus computed totals.
CREATE TABLE IF NOT EXISTS report_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    report_date TEXT NOT NULL,
    inflow REAL NOT NULL,
    outflow REAL NOT NULL,
    excess REAL NOT NULL,
    private_reserve_target REAL NOT NULL,
    client1_retirement_total REAL NOT NULL,
    client2_retirement_total REAL NOT NULL,
    non_retirement_total REAL NOT NULL,
    trust_value REAL NOT NULL DEFAULT 0,
    grand_total REAL NOT NULL,
    liabilities_total REAL NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Balance entered for a given account at a given report snapshot.
CREATE TABLE IF NOT EXISTS account_balances (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_snapshot_id INTEGER NOT NULL REFERENCES report_snapshots(id) ON DELETE CASCADE,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    balance REAL NOT NULL DEFAULT 0,
    cash_balance REAL,
    is_stale INTEGER NOT NULL DEFAULT 0,
    UNIQUE(report_snapshot_id, account_id)
);

CREATE INDEX IF NOT EXISTS idx_accounts_client ON accounts(client_id);
CREATE INDEX IF NOT EXISTS idx_reports_client ON report_snapshots(client_id);
CREATE INDEX IF NOT EXISTS idx_balances_snapshot ON account_balances(report_snapshot_id);
