import os
from datetime import date
from flask import Flask, render_template, request, redirect, url_for, flash, send_file, jsonify, abort

import database as db
import calculations
import pdf_generator

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")

ACCOUNT_TYPE_SUGGESTIONS = {
    "retirement": ["IRA", "Roth IRA", "401K", "Pension"],
    "non_retirement": ["Brokerage", "Checking", "Savings", "Joint Brokerage", "E-Trade / Stock Options"],
    "liability": ["Primary Mortgage", "Secondary Mortgage", "Auto Loan", "Personal Loan", "Credit Line"],
}


@app.context_processor
def inject_helpers():
    return {"money": pdf_generator.money}


@app.route("/")
def index():
    clients = db.list_clients()
    return render_template("index.html", clients=clients)


# ---------------------------------------------------------------------------
# Clients
# ---------------------------------------------------------------------------

@app.route("/clients/new", methods=["GET", "POST"])
def client_new():
    if request.method == "POST":
        client_id = db.create_client(request.form)
        flash("Client created. Now add their accounts below.", "success")
        return redirect(url_for("client_detail", client_id=client_id))
    return render_template("client_form.html", client=None)


@app.route("/clients/<int:client_id>")
def client_detail(client_id):
    client = db.get_client(client_id)
    if not client:
        abort(404)
    accounts = db.list_accounts(client_id)
    grouped = {"retirement": [], "non_retirement": [], "trust": [], "liability": []}
    for a in accounts:
        grouped[a["category"]].append(a)
    reports = db.list_report_snapshots(client_id)
    return render_template("client_detail.html", client=client, grouped=grouped,
                            reports=reports, type_suggestions=ACCOUNT_TYPE_SUGGESTIONS)


@app.route("/clients/<int:client_id>/edit", methods=["GET", "POST"])
def client_edit(client_id):
    client = db.get_client(client_id)
    if not client:
        abort(404)
    if request.method == "POST":
        db.update_client(client_id, request.form)
        flash("Client details updated.", "success")
        return redirect(url_for("client_detail", client_id=client_id))
    return render_template("client_form.html", client=client)


@app.route("/clients/<int:client_id>/delete", methods=["POST"])
def client_delete(client_id):
    db.delete_client(client_id)
    flash("Client removed.", "success")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# Accounts
# ---------------------------------------------------------------------------

@app.route("/clients/<int:client_id>/accounts/add", methods=["POST"])
def account_add(client_id):
    f = request.form
    owner = f["owner"]
    category = f["category"]
    if category == "retirement" and owner == "joint":
        flash("Retirement accounts cannot be jointly owned.", "error")
        return redirect(url_for("client_detail", client_id=client_id))
    data = {
        "owner": owner,
        "category": category,
        "account_type": f["account_type"],
        "account_number_last4": f.get("account_number_last4"),
        "interest_rate": f.get("interest_rate"),
        "has_cash_balance": f.get("has_cash_balance") == "on",
        "show_on_sacs_page2": f.get("show_on_sacs_page2") == "on",
    }
    db.add_account(client_id, data)
    flash("Account added.", "success")
    return redirect(url_for("client_detail", client_id=client_id))


@app.route("/accounts/<int:account_id>/archive", methods=["POST"])
def account_archive(account_id):
    acc = db.get_account(account_id)
    db.archive_account(account_id)
    flash("Account archived.", "success")
    return redirect(url_for("client_detail", client_id=acc["client_id"]))


# ---------------------------------------------------------------------------
# Quarterly report generation
# ---------------------------------------------------------------------------

def _gather_balances_from_form(form):
    """Parses balance_<account_id>, cash_<account_id>, stale_<account_id> fields."""
    balances = {}
    for key, value in form.items():
        if key.startswith("balance_"):
            acc_id = int(key.split("_", 1)[1])
            balances.setdefault(acc_id, {})["balance"] = float(value or 0)
    for key, value in form.items():
        if key.startswith("cash_"):
            acc_id = int(key.split("_", 1)[1])
            balances.setdefault(acc_id, {})["cash_balance"] = float(value) if value else None
    for key in form:
        if key.startswith("stale_"):
            acc_id = int(key.split("_", 1)[1])
            balances.setdefault(acc_id, {})["is_stale"] = True
    return balances


@app.route("/clients/<int:client_id>/report/new", methods=["GET", "POST"])
def report_new(client_id):
    client = db.get_client(client_id)
    if not client:
        abort(404)
    accounts = db.list_accounts(client_id)

    if request.method == "POST":
        balances_by_account = _gather_balances_from_form(request.form)
        computed = calculations.calculate_report(client, accounts, balances_by_account)
        balances_list = [
            {"account_id": acc["id"],
             "balance": balances_by_account.get(acc["id"], {}).get("balance", 0),
             "cash_balance": balances_by_account.get(acc["id"], {}).get("cash_balance"),
             "is_stale": balances_by_account.get(acc["id"], {}).get("is_stale", False)}
            for acc in accounts
        ]
        snapshot_id = db.create_report_snapshot(client_id, computed, balances_list)
        flash("Report generated.", "success")
        return redirect(url_for("report_detail", snapshot_id=snapshot_id))

    last_balances = db.latest_balances_map(client_id)
    grouped = {"retirement": [], "non_retirement": [], "trust": [], "liability": []}
    for a in accounts:
        grouped[a["category"]].append(a)
    return render_template("report_form.html", client=client, grouped=grouped, last_balances=last_balances)


@app.route("/api/clients/<int:client_id>/calculate", methods=["POST"])
def api_calculate(client_id):
    """Real-time totals preview as the form is filled in (PRD 2b: 'all totals
    update in real-time as balances are entered')."""
    client = db.get_client(client_id)
    accounts = db.list_accounts(client_id)
    balances_by_account = _gather_balances_from_form(request.form)
    computed = calculations.calculate_report(client, accounts, balances_by_account)
    return jsonify({
        "inflow": computed["inflow"],
        "outflow": computed["outflow"],
        "excess": computed["excess"],
        "private_reserve_target": computed["private_reserve_target"],
        "private_reserve_balance": computed["private_reserve_balance"],
        "client1_retirement_total": computed["client1_retirement_total"],
        "client2_retirement_total": computed["client2_retirement_total"],
        "non_retirement_total": computed["non_retirement_total"],
        "trust_value": computed["trust_value"],
        "grand_total": computed["grand_total"],
        "liabilities_total": computed["liabilities_total"],
    })


@app.route("/reports/<int:snapshot_id>")
def report_detail(snapshot_id):
    snapshot = db.get_report_snapshot(snapshot_id)
    if not snapshot:
        abort(404)
    client = db.get_client(snapshot["client_id"])
    return render_template("report_detail.html", snapshot=snapshot, client=client)


def _rebuild_computed_for_snapshot(snapshot_id):
    snapshot = db.get_report_snapshot(snapshot_id)
    client = db.get_client(snapshot["client_id"])
    accounts = db.list_accounts(client["id"], include_archived=True)
    balances_rows = db.get_snapshot_balances(snapshot_id)
    balances_by_account = {
        row["account_id"]: {"balance": row["balance"], "cash_balance": row["cash_balance"], "is_stale": row["is_stale"]}
        for row in balances_rows
    }
    computed = calculations.calculate_report(client, accounts, balances_by_account)
    return client, computed


@app.route("/reports/<int:snapshot_id>/sacs.pdf")
def report_sacs_pdf(snapshot_id):
    client, computed = _rebuild_computed_for_snapshot(snapshot_id)
    buf = pdf_generator.generate_sacs_pdf(client, computed)
    fname = f"SACS_{client['client1_name'].replace(' ', '_')}_{date.today().isoformat()}.pdf"
    return send_file(buf, mimetype="application/pdf", as_attachment=False, download_name=fname)


@app.route("/reports/<int:snapshot_id>/tcc.pdf")
def report_tcc_pdf(snapshot_id):
    client, computed = _rebuild_computed_for_snapshot(snapshot_id)
    buf = pdf_generator.generate_tcc_pdf(client, computed)
    fname = f"TCC_{client['client1_name'].replace(' ', '_')}_{date.today().isoformat()}.pdf"
    return send_file(buf, mimetype="application/pdf", as_attachment=False, download_name=fname)


if __name__ == "__main__":
    db.init_db()
    port = int(os.environ.get("PORT", 5050))
    app.run(host="0.0.0.0", port=port, debug=True)
