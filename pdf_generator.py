"""PDF generation for SACS (cashflow diagram) and TCC (net worth circle chart).

Design note on fidelity: SACS has a fixed 3-circle layout, so it's reproduced
closely to the reference screenshot. TCC is *inherently* variable — the team's
own words are "we personalize this for every client, we make however many
bubbles we need" (1-6 retirement accounts per spouse, 1-6 non-retirement, 0-3
liabilities) — so there is no single canonical pixel layout to clone. Instead
of hardcoding one client's exact coordinates, this renders the same visual
grammar (quadrants, gray totals, green client ovals, dynamic bubble grid,
liabilities box, stale-data footnote) with a layout algorithm that adapts to
however many accounts a given client has. Getting this pixel-identical to
Andrew's original Word template for every possible bubble count would need
either the source Word/Canva file or another pass with the team — flagged
as a follow-up, not a gap in understanding the requirement.
"""
import io
from datetime import date
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.colors import HexColor, white, black
from reportlab.pdfgen import canvas as pdfcanvas

PAGE_W, PAGE_H = landscape(letter)  # 792 x 612

C = {
    "green": HexColor("#4CAF50"),
    "green_dark": HexColor("#2E7D32"),
    "red": HexColor("#D9534F"),
    "red_dark": HexColor("#A33A37"),
    "blue": HexColor("#2F6FA8"),
    "blue_dark": HexColor("#1F4E79"),
    "gray": HexColor("#9E9E9E"),
    "gray_light": HexColor("#E3E3E3"),
    "gray_box": HexColor("#BFBFBF"),
    "ink": HexColor("#1A1A1A"),
    "white": white,
}


def money(v, decimals=2):
    try:
        v = float(v)
    except (TypeError, ValueError):
        v = 0.0
    sign = "-" if v < 0 else ""
    v = abs(v)
    fmt = f"{{:,.{decimals}f}}"
    return f"{sign}${fmt.format(v)}"


def _text(c, x, y, s, font="Helvetica", size=10, color=C["ink"], align="center"):
    c.setFont(font, size)
    c.setFillColor(color)
    if align == "center":
        c.drawCentredString(x, y, s)
    elif align == "left":
        c.drawString(x, y, s)
    else:
        c.drawRightString(x, y, s)


def _wrapped_lines(c, text, font, size, max_width):
    c.setFont(font, size)
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if c.stringWidth(trial, font, size) <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _circle(c, cx, cy, r, fill, stroke=C["ink"], lw=1.5):
    c.setFillColor(fill)
    c.setStrokeColor(stroke)
    c.setLineWidth(lw)
    c.circle(cx, cy, r, fill=1, stroke=1)


def _oval(c, cx, cy, rx, ry, fill, stroke=C["ink"], lw=1.5):
    c.setFillColor(fill)
    c.setStrokeColor(stroke)
    c.setLineWidth(lw)
    c.ellipse(cx - rx, cy - ry, cx + rx, cy + ry, fill=1, stroke=1)


def _arrow(c, x1, y1, x2, y2, color, lw=3, head=8):
    import math
    c.setStrokeColor(color)
    c.setFillColor(color)
    c.setLineWidth(lw)
    c.line(x1, y1, x2, y2)
    ang = math.atan2(y2 - y1, x2 - x1)
    hx, hy = x2, y2
    a1 = ang + math.radians(150)
    a2 = ang - math.radians(150)
    p1 = (hx + head * math.cos(a1), hy + head * math.sin(a1))
    p2 = (hx + head * math.cos(a2), hy + head * math.sin(a2))
    p = c.beginPath()
    p.moveTo(hx, hy)
    p.lineTo(*p1)
    p.lineTo(*p2)
    p.close()
    c.drawPath(p, fill=1, stroke=0)


def _gray_box(c, cx, cy, w, h, lines, title_size=8, value_size=11):
    c.setFillColor(C["gray_box"])
    c.setStrokeColor(C["ink"])
    c.setLineWidth(1)
    c.rect(cx - w / 2, cy - h / 2, w, h, fill=1, stroke=1)
    n = len(lines)
    line_h = h / (n + 0.6)
    top = cy + h / 2 - line_h * 0.7
    for i, (txt, size, bold) in enumerate(lines):
        font = "Helvetica-Bold" if bold else "Helvetica"
        _text(c, cx, top - i * line_h, txt, font=font, size=size, color=C["ink"])


def _header(c, client_label, report_date, title, subtitle=None):
    _text(c, PAGE_W / 2, PAGE_H - 36, title, font="Helvetica-Bold", size=17, color=C["blue_dark"])
    if subtitle:
        _text(c, PAGE_W / 2, PAGE_H - 54, subtitle, font="Helvetica", size=11, color=C["gray"])
    _text(c, 40, PAGE_H - 30, f"NAME: {client_label}", font="Helvetica-Bold", size=10, align="left")
    _text(c, 40, PAGE_H - 44, f"DATE: {report_date}", font="Helvetica-Bold", size=10, align="left")


# ---------------------------------------------------------------------------
# SACS
# ---------------------------------------------------------------------------

def generate_sacs_pdf(client, computed):
    """client: sqlite3.Row, computed: dict from calculations.calculate_report"""
    buf = io.BytesIO()
    c = pdfcanvas.Canvas(buf, pagesize=landscape(letter))
    schwab_account = computed.get("schwab_account")

    client_label = client["client1_name"]
    if client["client2_name"]:
        client_label += f" & {client['client2_name']}"
    report_date = date.today().strftime("%m/%d/%Y")

    # ---- PAGE 1: cashflow diagram --------------------------------------
    _header(c, client_label, report_date, "Simple Automated Cashflow System (SACS)",
            "Monthly Cashflow Overview")

    # salary labels, top-left (green), per reference image
    sy = PAGE_H - 80
    _text(c, 60, sy, f"${client['monthly_salary']:,.0f} - {client['client1_name']}",
          font="Helvetica-Bold", size=9, color=C["green_dark"], align="left")
    if client["client2_name"]:
        _text(c, 60, sy - 13, f"${client['monthly_salary']:,.0f} - {client['client2_name']}",
              font="Helvetica-Bold", size=9, color=C["green_dark"], align="left")

    cy_mid = PAGE_H / 2 + 40
    r = 78
    inflow_x = PAGE_W * 0.27
    outflow_x = PAGE_W * 0.62
    reserve_x = (inflow_x + outflow_x) / 2 + 20
    vertical_gap = 55  # clear space between bottom of Inflow and top of Private Reserve
    reserve_y = cy_mid - 2 * r - vertical_gap

    # green entry arrow into inflow
    _arrow(c, inflow_x - r - 50, cy_mid + 60, inflow_x - r - 5, cy_mid + 15, C["green"], lw=10, head=12)

    # INFLOW circle
    _circle(c, inflow_x, cy_mid, r, C["green"])
    _text(c, inflow_x, cy_mid + 30, "INFLOW", font="Helvetica-Bold", size=14, color=C["white"])
    c.setFillColor(C["white"])
    c.setStrokeColor(C["ink"])
    c.rect(inflow_x - 48, cy_mid - 10, 96, 22, fill=1, stroke=1)
    _text(c, inflow_x, cy_mid - 2, money(computed["inflow"], 0), font="Helvetica-Bold", size=13)
    _text(c, inflow_x, cy_mid - r + 8, "$1,000 Floor", font="Helvetica", size=8, color=C["white"])

    # OUTFLOW circle
    _circle(c, outflow_x, cy_mid, r, C["red"])
    _text(c, outflow_x, cy_mid + 30, "OUTFLOW", font="Helvetica-Bold", size=14, color=C["white"])
    c.setFillColor(C["white"])
    c.setStrokeColor(C["ink"])
    c.rect(outflow_x - 48, cy_mid - 10, 96, 22, fill=1, stroke=1)
    _text(c, outflow_x, cy_mid - 2, money(computed["outflow"], 0), font="Helvetica-Bold", size=13)
    _text(c, outflow_x, cy_mid - r + 8, "$1,000 Floor", font="Helvetica", size=8, color=C["white"])

    # red arrow inflow -> outflow, with X label
    _arrow(c, inflow_x + r + 4, cy_mid, outflow_x - r - 4, cy_mid, C["red"], lw=5, head=10)
    _text(c, (inflow_x + outflow_x) / 2, cy_mid + 16,
          f"X = {money(computed['outflow'], 0)}/month*", font="Helvetica-Bold", size=9, color=C["red_dark"])
    _text(c, (inflow_x + outflow_x) / 2, cy_mid - 16,
          "Automated transfer on the 28th", font="Helvetica-Oblique", size=8, color=C["gray"])

    # legend note upper-right of outflow
    _text(c, outflow_x + r - 10, cy_mid + r + 26, "* X = Monthly Expenses",
          font="Helvetica", size=8, color=C["gray"], align="left")
    c.setStrokeColor(C["gray"])
    c.setLineWidth(0.75)
    c.line(outflow_x + r - 14, cy_mid + r + 22, outflow_x + 15, cy_mid + r - 6)

    # blue arrow inflow -> private reserve (routed as two segments, well clear
    # of both circles, to avoid the overlap a tight single diagonal line caused)
    drop_x = inflow_x - r * 0.55
    drop_y_top = cy_mid - r - 8
    drop_y_bot = reserve_y + r + 8
    c.setStrokeColor(C["blue"])
    c.setLineWidth(4)
    c.line(drop_x, drop_y_top, drop_x, drop_y_bot)
    _arrow(c, drop_x, drop_y_bot, reserve_x - r * 0.6, reserve_y + r * 0.55, C["blue"], lw=4, head=9)
    _text(c, drop_x - 34, (drop_y_top + drop_y_bot) / 2, f"{money(computed['excess'], 0)}/mo*",
          font="Helvetica-Bold", size=9, color=C["blue_dark"])

    # PRIVATE RESERVE circle
    _circle(c, reserve_x, reserve_y, r, C["blue"])
    _text(c, reserve_x, reserve_y + 18, "PRIVATE", font="Helvetica-Bold", size=13, color=C["white"])
    _text(c, reserve_x, reserve_y + 2, "RESERVE", font="Helvetica-Bold", size=13, color=C["white"])
    _text(c, reserve_x, reserve_y - 22, "(balance on pg. 2)", font="Helvetica-Oblique", size=7.5, color=C["white"])

    _text(c, reserve_x, reserve_y - r - 18, "MONTHLY CASHFLOW", font="Helvetica-Bold", size=10, color=C["gray"])
    c.setStrokeColor(C["gray"])
    c.setDash(2, 2)
    c.line(reserve_x, reserve_y - r - 8, reserve_x, reserve_y - r + 4)
    c.setDash()

    _text(c, PAGE_W / 2, 22, "* Excess = Inflow \u2212 Outflow, transferred automatically into Private Reserve.",
          font="Helvetica-Oblique", size=7.5, color=C["gray"])

    c.showPage()

    # ---- PAGE 2: Private Reserve balance, target, investment account ---
    _header(c, client_label, report_date, "Simple Automated Cashflow System (SACS)",
            "Private Reserve & Investment Balances")

    pr_x = PAGE_W * 0.30
    pr_y = PAGE_H / 2
    pr_r = 95
    pr_balance = computed.get("private_reserve_balance", 0)
    _circle(c, pr_x, pr_y, pr_r, C["blue"])
    _text(c, pr_x, pr_y + 50, "PRIVATE RESERVE", font="Helvetica-Bold", size=13, color=C["white"])
    c.setFillColor(C["white"])
    c.setStrokeColor(C["ink"])
    c.rect(pr_x - 60, pr_y - 5, 120, 26, fill=1, stroke=1)
    _text(c, pr_x, pr_y + 5, money(pr_balance), font="Helvetica-Bold", size=14)
    _text(c, pr_x, pr_y - 35, "Current Balance", font="Helvetica", size=9, color=C["white"])

    _text(c, pr_x, pr_y - pr_r - 22, "Target (black, per Rebecca's convention):",
          font="Helvetica", size=8.5, color=C["gray"])
    _text(c, pr_x, pr_y - pr_r - 38, money(computed["private_reserve_target"]),
          font="Helvetica-Bold", size=13, color=C["ink"])
    _text(c, pr_x, pr_y - pr_r - 52, "= 6 \u00d7 monthly expenses + insurance deductibles",
          font="Helvetica-Oblique", size=7.5, color=C["gray"])

    # Investment account (Schwab)
    inv_x = PAGE_W * 0.70
    inv_y = PAGE_H / 2
    inv_w, inv_h = 230, 130
    c.setFillColor(C["gray_light"])
    c.setStrokeColor(C["ink"])
    c.roundRect(inv_x - inv_w / 2, inv_y - inv_h / 2, inv_w, inv_h, 10, fill=1, stroke=1)
    _text(c, inv_x, inv_y + 38, "INVESTMENT ACCOUNT", font="Helvetica-Bold", size=12, color=C["blue_dark"])
    if schwab_account:
        acc_label = schwab_account["account"]["account_type"]
        bal = schwab_account["balance"]
        last4 = schwab_account["account"]["account_number_last4"] or "----"
        _text(c, inv_x, inv_y + 16, f"{acc_label} (...{last4})", font="Helvetica", size=10)
        _text(c, inv_x, inv_y - 12, money(bal), font="Helvetica-Bold", size=18, color=C["ink"])
        if schwab_account.get("is_stale"):
            _text(c, inv_x, inv_y - 38, "* not up to date", font="Helvetica-Oblique", size=8, color=C["red_dark"])
    else:
        _text(c, inv_x, inv_y - 5, "No Schwab/investment account", font="Helvetica-Oblique", size=9, color=C["gray"])
        _text(c, inv_x, inv_y - 20, "flagged for this client.", font="Helvetica-Oblique", size=9, color=C["gray"])

    _text(c, PAGE_W / 2, 24,
          "Note: layout for page 2 is a best-effort reconstruction from the call walkthrough \u2014 "
          "no reference screenshot of this page was provided.",
          font="Helvetica-Oblique", size=7, color=C["gray"])

    c.showPage()
    c.save()
    buf.seek(0)
    return buf


# ---------------------------------------------------------------------------
# TCC (Total Client Chart / circle chart)
# ---------------------------------------------------------------------------

def _bubble_grid(c, accounts_with_balances, start_x, start_y, col_w, row_h, cols, bubble_r, align="left"):
    """Lays out N account bubbles in a grid, returns the bottom-most y used."""
    n = len(accounts_with_balances)
    rows = max(1, -(-n // cols)) if n else 1
    for i, item in enumerate(accounts_with_balances):
        row, col = divmod(i, cols)
        cx = start_x + col * col_w
        cy = start_y - row * row_h
        acc = item["account"]
        bal = item["balance"]
        last4 = acc["account_number_last4"] or ""
        label = acc["account_type"] + (f" #{last4}" if last4 else "")
        stale_mark = "*" if item.get("is_stale") else ""
        _oval(c, cx, cy, bubble_r, bubble_r * 0.72, C["white"], stroke=C["ink"], lw=1.3)
        lines = _wrapped_lines(c, label, "Helvetica", 7, bubble_r * 1.75)
        ly = cy + bubble_r * 0.30 + (len(lines) - 1) * 4.5
        for ln in lines:
            _text(c, cx, ly, ln, font="Helvetica", size=7)
            ly -= 9
        _text(c, cx, cy - bubble_r * 0.30, f"{money(bal)}{stale_mark}", font="Helvetica-Bold", size=9)
        if acc["has_cash_balance"] and item.get("cash_balance") is not None:
            sub_cx, sub_cy = cx, cy - bubble_r * 0.95
            _oval(c, sub_cx, sub_cy, bubble_r * 0.42, bubble_r * 0.30, C["white"], stroke=C["gray"], lw=1)
            _text(c, sub_cx, sub_cy - 2, money(item["cash_balance"], 0), font="Helvetica", size=6.5)
            _text(c, sub_cx, sub_cy + 6, "Cash", font="Helvetica", size=5.5, color=C["gray"])
    bottom = start_y - (rows - 1) * row_h - bubble_r * 1.3
    return bottom


def generate_tcc_pdf(client, computed):
    buf = io.BytesIO()
    c = pdfcanvas.Canvas(buf, pagesize=landscape(letter))
    report_date = date.today().strftime("%m/%d/%Y")

    accounts = computed["accounts"]
    c1_ret = [a for a in accounts if a["account"]["category"] == "retirement" and a["account"]["owner"] == "client1"]
    c2_ret = [a for a in accounts if a["account"]["category"] == "retirement" and a["account"]["owner"] == "client2"]
    all_plain_non_ret = [a for a in accounts if a["account"]["category"] == "non_retirement" and a["account"]["role"] is None]
    pinnacle = [a for a in accounts if a["account"]["role"] is not None]
    # Matches the reference layout: plain bank/brokerage accounts on the left,
    # the three Pinnacle flow accounts on the right. Only spill plain accounts
    # onto the right if the left column would otherwise get too tall relative
    # to Pinnacle's fixed 3 accounts (keeps both columns roughly balanced).
    if len(all_plain_non_ret) > len(pinnacle) + 2:
        overflow = len(all_plain_non_ret) - (len(pinnacle) + 1)
        non_ret_left = all_plain_non_ret[:-overflow]
        non_ret_right_extra = all_plain_non_ret[-overflow:]
    else:
        non_ret_left = all_plain_non_ret
        non_ret_right_extra = []
    liabilities = [a for a in accounts if a["account"]["category"] == "liability"]
    trust = [a for a in accounts if a["account"]["category"] == "trust"]

    client_label = client["client1_name"]
    if client["client2_name"]:
        client_label += f" & {client['client2_name']}"

    _text(c, 40, PAGE_H - 24, f"NAME: {client_label}", font="Helvetica-Bold", size=10, align="left")
    _text(c, 40, PAGE_H - 38, f"DATE: {report_date}", font="Helvetica-Bold", size=10, align="left")
    _text(c, PAGE_W / 2, PAGE_H - 24, "Total Client Chart (TCC)", font="Helvetica-Bold", size=15, color=C["blue_dark"])
    _text(c, PAGE_W / 2, PAGE_H - 40, "Net Worth Overview", font="Helvetica", size=9.5, color=C["gray"])

    top_y = PAGE_H - 90

    # gray total boxes: C1 retirement | grand total / liabilities | C2 retirement
    _gray_box(c, 110, top_y, 150, 46, [
        ("Client 1 Retirement Only", 7, False),
        (money(computed["client1_retirement_total"]), 12, True),
    ])
    _gray_box(c, PAGE_W - 110, top_y, 150, 46, [
        ("Client 2 Retirement Only", 7, False),
        (money(computed["client2_retirement_total"]), 12, True),
    ])
    _gray_box(c, PAGE_W / 2, top_y, 190, 52, [
        ("GRAND TOTAL", 8, False),
        (money(computed["grand_total"]), 15, True),
        (f"Liabilities: {money(computed['liabilities_total'])} a/o {report_date}", 6.5, False),
    ])

    # green client ovals
    oval_y = top_y
    _oval(c, 280, oval_y, 58, 30, C["green"])
    c1_first = client["client1_name"]
    _text(c, 280, oval_y + 9, c1_first, font="Helvetica-Bold", size=9, color=C["white"])
    _text(c, 280, oval_y - 3, f"Age/DOB: {client['client1_dob'] or '—'}", font="Helvetica", size=6.5, color=C["white"])
    _text(c, 280, oval_y - 13, f"SSN: ...{client['client1_ssn4'] or '----'}", font="Helvetica", size=6.5, color=C["white"])

    if client["client2_name"]:
        _oval(c, PAGE_W - 280, oval_y, 58, 30, C["green"])
        _text(c, PAGE_W - 280, oval_y + 9, client["client2_name"], font="Helvetica-Bold", size=9, color=C["white"])
        _text(c, PAGE_W - 280, oval_y - 3, f"Age/DOB: {client['client2_dob'] or '—'}", font="Helvetica", size=6.5, color=C["white"])
        _text(c, PAGE_W - 280, oval_y - 13, f"SSN: ...{client['client2_ssn4'] or '----'}", font="Helvetica", size=6.5, color=C["white"])

    divider_y = top_y - 75
    c.setStrokeColor(C["green_dark"])
    c.setLineWidth(1.2)
    c.line(40, divider_y, PAGE_W - 40, divider_y)
    c.setStrokeColor(C["gray"])
    c.setLineWidth(0.6)
    c.line(PAGE_W / 2, divider_y + 5, PAGE_W / 2, 60)
    _text(c, 60, divider_y + 6, "RETIREMENT", font="Helvetica-Bold", size=8, color=C["green_dark"], align="left")
    _text(c, PAGE_W - 60, divider_y + 6, "RETIREMENT", font="Helvetica-Bold", size=8, color=C["green_dark"], align="right")

    bubble_r = 40
    bottom1 = _bubble_grid(c, c1_ret, 130, divider_y - 52, 108, 88, 2, bubble_r) if c1_ret else divider_y - 52
    bottom2 = _bubble_grid(c, c2_ret, PAGE_W - 130, divider_y - 52, -108, 88, 2, bubble_r) if c2_ret else divider_y - 52

    nr_top = min(bottom1, bottom2) - 16
    c.setStrokeColor(C["gray"])
    c.setLineWidth(0.6)
    c.line(40, nr_top, PAGE_W - 40, nr_top)
    _text(c, 60, nr_top - 12, "NON RETIREMENT", font="Helvetica-Bold", size=8, color=C["blue_dark"], align="left")
    _text(c, PAGE_W - 60, nr_top - 12, "NON RETIREMENT", font="Helvetica-Bold", size=8, color=C["blue_dark"], align="right")

    nr_y = nr_top - 48
    bubble_r2 = 34
    row_h2 = 76
    nr_bottom_left = _bubble_grid(c, non_ret_left, 110, nr_y, 102, row_h2, 2, bubble_r2) if non_ret_left else nr_y
    right_non_ret = pinnacle + non_ret_right_extra
    nr_bottom_right = _bubble_grid(c, right_non_ret, PAGE_W - 110, nr_y, -102, row_h2, 2, bubble_r2) if right_non_ret else nr_y

    # Trust sits in the center column at the same height as the first bubble
    # row (matches the reference layout); its own bottom edge factors into
    # how far down the liabilities box / bottom total can safely start.
    trust_ry = 48
    trust_bottom = nr_y - trust_ry
    if trust:
        t = trust[0]
        _oval(c, PAGE_W / 2, nr_y, 72, trust_ry, C["white"])
        _text(c, PAGE_W / 2, nr_y + 17, "FAMILY TRUST", font="Helvetica-Bold", size=8.5)
        addr = client["trust_property_address"] or ""
        for i, ln in enumerate(_wrapped_lines(c, addr, "Helvetica", 6.5, 128)[:2]):
            _text(c, PAGE_W / 2, nr_y + 4 - i * 8, ln, font="Helvetica", size=6.5, color=C["gray"])
        _text(c, PAGE_W / 2, nr_y - 18, money(t["balance"]), font="Helvetica-Bold", size=11)
    else:
        _text(c, PAGE_W / 2, nr_y, "No trust on file", font="Helvetica-Oblique", size=8, color=C["gray"])

    # Everything below this line is positioned bottom-up from whichever
    # section extends furthest down (left/right bubble grids or the trust
    # oval), instead of fixed offsets — this is what keeps the liabilities
    # box and the closing total box from colliding when a client has more
    # accounts than the sample (the PRD's stated range is 1-6 per side).
    content_bottom = min(nr_bottom_left, nr_bottom_right, trust_bottom)
    PAGE_FLOOR = 16  # hard minimum margin from the bottom edge of the page
    liab_y = content_bottom - 45

    if liabilities:
        rows = [(f"{a['account']['account_type']}", a['account']['interest_rate'], a['balance']) for a in liabilities]
        row_size = 11 if len(rows) <= 5 else 9
        box_h = 18 + row_size * len(rows)
        if liab_y - box_h / 2 < PAGE_FLOOR + 40:
            liab_y = PAGE_FLOOR + 40 + box_h / 2  # known limitation: with an unusually
            # high account count, accounts may render closer together than ideal
            # rather than running off the page — flagged for a design pass with
            # the team rather than silently clipping content.
        c.setFillColor(C["gray_box"])
        c.setStrokeColor(C["ink"])
        c.rect(PAGE_W / 2 - 100, liab_y - box_h / 2, 200, box_h, fill=1, stroke=1)
        _text(c, PAGE_W / 2, liab_y + box_h / 2 - 12, "LIABILITIES", font="Helvetica-Bold", size=8)
        yy = liab_y + box_h / 2 - 24
        font_sz = 7 if len(rows) <= 5 else 6
        for label, rate, bal in rows:
            rate_s = f"{rate:.2f}%" if rate else "—"
            _text(c, PAGE_W / 2 - 90, yy, label, font="Helvetica", size=font_sz, align="left")
            _text(c, PAGE_W / 2, yy, rate_s, font="Helvetica", size=font_sz)
            _text(c, PAGE_W / 2 + 90, yy, money(bal), font="Helvetica-Bold", size=font_sz, align="right")
            yy -= row_size
        liab_box_bottom = liab_y - box_h / 2
    else:
        liab_box_bottom = liab_y + 20

    # bottom total — anchored just under whatever sits lowest above it
    total_box_y = max(liab_box_bottom - 26, PAGE_FLOOR + 16)
    _gray_box(c, PAGE_W / 2, total_box_y, 230, 32, [
        ("NON RETIREMENT TOTAL", 8, False),
        (money(computed["non_retirement_total"]), 13, True),
    ])

    has_stale = any(a.get("is_stale") for a in accounts)
    if has_stale:
        _text(c, PAGE_W - 130, max(total_box_y - 30, 6), "* Indicates we do not have up-to-date information",
              font="Helvetica-Oblique", size=6.5, color=C["red_dark"])

    c.showPage()
    c.save()
    buf.seek(0)
    return buf
