# AW Client Report Portal

Internal tool for EF Financial Planning (Atlanta) — generates quarterly SACS and TCC PDF reports from manually entered client balances.

## Quick Start

```bash
cd aw-portal
pip install -r requirements.txt
python app.py
# Open http://localhost:5050
```

The app creates `aw_portal.db` (SQLite) on first run. Set `RAILWAY_DATABASE_PATH` to an absolute file path to place the database elsewhere (defaults to `./aw_portal.db`).

## Stack

- **Backend:** Python, Flask, SQLite (no ORM), ReportLab (PDF generation)
- **Frontend:** Vanilla HTML/CSS/JS (no bundler/framework per PRD)
- **Hosting target:** Railway

## Two Reports

### SACS (Simple Automated Cashflow System)

2-page PDF:
- **Page 1:** 3-circle diagram (green INFLOW → red OUTFLOW → blue PRIVATE RESERVE) showing monthly cashflow
- **Page 2:** Private Reserve current balance + target, and a Schwab/investment account balance

### TCC (Total Client Chart)

Single-page net worth circle chart with retirement/non-retirement account bubbles, trust oval, and liabilities box.

## Calculation Rules

These are direct quotes/paraphrases from the call transcript, verbatim in `calculations.py`:

| Rule | Formula |
|---|---|
| Excess | Inflow − Outflow |
| Private Reserve Target | (6 × monthly expense budget) + sum of insurance deductibles |
| Client 1 / Client 2 Retirement | Sum of each spouse's retirement accounts only (never joint) |
| Non-Retirement Total | Sum of non-retirement accounts only (trust excluded) |
| Grand Total | Client1 Retirement + Client2 Retirement + Non-Retirement Total + Trust Value |
| Liabilities Total | Separate figure, never subtracted from net worth |

## Known Limitations / Judgment Calls

1. **No auth/login.** Not requested in the PRD (team is 3 people). Flagged for a follow-up.
2. **Canva export out of scope.** Rebecca explicitly said they don't want Canva or Word — PDF is the only export path.
3. **SACS page 2 layout** is a best-effort reconstruction from the call transcript. No reference screenshot was provided.
4. **TCC layout algorithm** adapts to variable account counts (PRD states 1-6 per category). The layout gets denser beyond 6 accounts per side but does not clip or overlap.
5. **No API integrations.** RightCapital is unreliable, Schwab is compliance-restricted, Pinnacle balances come via secure email per PRD. Pure manual data entry.
6. **Retirement accounts cannot be "joint"** — enforced in both the UI (owner dropdown excludes Joint for retirement) and server-side validation.
