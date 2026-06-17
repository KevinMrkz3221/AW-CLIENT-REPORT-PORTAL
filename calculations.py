"""Calculation engine — pure arithmetic, no AI, per PRD (Confidence Score notes
'this is a structured data entry + calculation + PDF generation tool').

Every rule below is a direct quote/paraphrase from the transcript so it's
auditable against source:

- Excess = Inflow - Outflow                                    (PRD 2b)
- Private Reserve Target = 6 x monthly expenses + sum(insurance
  deductibles)                                                  ("Rebecca: six
  months of their normal expenses ... and all of their insurance deductibles")
- Client 1 / Client 2 retirement totals = sum of each spouse's
  retirement accounts only (never mixed between spouses)
- Non-retirement total = sum of non-retirement accounts ONLY,
  trust excluded                          ("we do not add the trust in...
  the non-retirement total is only the accounts, not the trust")
- Grand Total = Client1 Retirement + Client2 Retirement +
  Non-Retirement + Trust                  ("we add the three boxes plus
  the trust, and that is the grand total of their net worth")
- Liabilities total is a SEPARATE figure, never subtracted from
  net worth                               ("we do not subtract liabilities
  from their net worth, they're just a separate box")
"""


def calculate_report(client, accounts, balances_by_account_id):
    """
    client: sqlite3.Row from clients table
    accounts: list of sqlite3.Row from accounts table (active only)
    balances_by_account_id: dict {account_id: {"balance": float, "cash_balance": float|None, "is_stale": bool}}

    Returns a dict with every computed figure needed for both SACS and TCC,
    plus the raw per-account balance list, ready to persist or render.
    """
    inflow = float(client["monthly_salary"] or 0)
    outflow = float(client["monthly_expense_budget"] or 0)
    excess = inflow - outflow
    private_reserve_target = (6 * outflow) + float(client["insurance_deductibles_total"] or 0)

    client1_retirement_total = 0.0
    client2_retirement_total = 0.0
    non_retirement_total = 0.0
    trust_value = 0.0
    liabilities_total = 0.0

    enriched_accounts = []
    for acc in accounts:
        bal_entry = balances_by_account_id.get(acc["id"], {"balance": 0.0, "cash_balance": None, "is_stale": False})
        balance = float(bal_entry.get("balance") or 0)
        cash_balance = bal_entry.get("cash_balance")
        is_stale = bool(bal_entry.get("is_stale"))

        if acc["category"] == "retirement":
            if acc["owner"] == "client1":
                client1_retirement_total += balance
            elif acc["owner"] == "client2":
                client2_retirement_total += balance
            # Note: a retirement account literally cannot be 'joint' by definition
            # (confirmed: "the ones on the top cannot be mixed") — enforced in the UI.
        elif acc["category"] == "non_retirement":
            non_retirement_total += balance
        elif acc["category"] == "trust":
            trust_value += balance
        elif acc["category"] == "liability":
            liabilities_total += balance

        enriched_accounts.append({
            "account": dict(acc),
            "balance": balance,
            "cash_balance": cash_balance,
            "is_stale": is_stale,
        })

    grand_total = client1_retirement_total + client2_retirement_total + non_retirement_total + trust_value

    # Convenience lookups the PDF generator needs directly (avoids re-scanning
    # the account list in pdf_generator.py).
    private_reserve_balance = 0.0
    schwab_account = None
    for item in enriched_accounts:
        if item["account"]["role"] == "private_reserve":
            private_reserve_balance = item["balance"]
        if item["account"]["show_on_sacs_page2"]:
            schwab_account = item

    return {
        "inflow": inflow,
        "outflow": outflow,
        "excess": excess,
        "private_reserve_target": private_reserve_target,
        "private_reserve_balance": private_reserve_balance,
        "schwab_account": schwab_account,
        "client1_retirement_total": client1_retirement_total,
        "client2_retirement_total": client2_retirement_total,
        "non_retirement_total": non_retirement_total,
        "trust_value": trust_value,
        "grand_total": grand_total,
        "liabilities_total": liabilities_total,
        "accounts": enriched_accounts,
    }
