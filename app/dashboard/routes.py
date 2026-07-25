"""Dashboard routes with role-based visibility."""

from flask import render_template, redirect, url_for, flash, request, send_file
from flask_login import login_required, current_user
from app import db
from app.dashboard import bp
from app.dashboard.score_calc import (
    calculate_user_score, calculate_team_scores,
    get_score_color, get_score_rating, get_historical_scores
)
from app.models import User, TargetCycle, KPIComponent
from app.auth.routes import role_required
from io import BytesIO
from datetime import datetime


@bp.route("/")
@login_required
@role_required("rsm", "asm", "mo", "so_spo")
def my_dashboard():
    """Personal dashboard with score breakdown."""
    cycle = TargetCycle.get_or_create_current()
    score_data = calculate_user_score(current_user.id, cycle.id)
    historical = get_historical_scores(current_user.id)

    return render_template(
        "dashboard/my_dashboard.html",
        cycle=cycle,
        score=score_data,
        historical=historical,
        score_color=get_score_color(score_data["final_score"]),
        score_rating=get_score_rating(score_data["final_score"]),
    )


@bp.route("/team")
@login_required
@role_required("rsm", "asm", "mo")
def team_dashboard():
    """Team dashboard showing subordinates' scores."""
    cycle = TargetCycle.get_or_create_current()
    team_scores = calculate_team_scores(current_user.id, cycle.id)

    # Also get my own score
    my_score = calculate_user_score(current_user.id, cycle.id)

    return render_template(
        "dashboard/team_dashboard.html",
        cycle=cycle,
        team_scores=team_scores,
        my_score=my_score,
        get_score_color=get_score_color,
    )


@bp.route("/drill-down/<int:user_id>")
@login_required
@role_required("rsm", "asm", "mo")
def drill_down(user_id):
    """Drill-down view of a subordinate's score."""
    user = db.session.get(User, user_id)
    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("dashboard.team_dashboard"))

    # Verify this user is a subordinate
    if user.parent_id != current_user.id and not current_user.is_admin:
        flash("You can only view subordinates' details.", "danger")
        return redirect(url_for("dashboard.team_dashboard"))

    cycle = TargetCycle.get_or_create_current()
    score_data = calculate_user_score(user_id, cycle.id)
    historical = get_historical_scores(user_id)

    return render_template(
        "dashboard/drill_down.html",
        target_user=user,
        cycle=cycle,
        score=score_data,
        historical=historical,
        score_color=get_score_color(score_data["final_score"]),
        score_rating=get_score_rating(score_data["final_score"]),
    )


@bp.route("/admin/overview")
@login_required
@role_required("admin")
def admin_overview():
    """Admin org-wide overview."""
    cycle = TargetCycle.get_or_create_current()

    # Get all non-admin users with scores
    users = User.query.filter(User.role != "admin", User.is_active == True).all()

    user_scores = []
    for user in users:
        score_data = calculate_user_score(user.id, cycle.id)
        user_scores.append({
            "user_id": user.id,
            "user_name": user.name,
            "username": user.username,
            "role": user.role,
            "display_role": user.display_role,
            "geographic_path": user.geographic_path,
            "final_score": score_data["final_score"],
        })

    # Sort by role hierarchy then score
    role_order = {"rsm": 0, "asm": 1, "mo": 2, "so_spo": 3}
    user_scores.sort(key=lambda x: (role_order.get(x["role"], 99), -x["final_score"]))

    # Calculate summary stats
    if user_scores:
        avg_score = sum(u["final_score"] for u in user_scores) / len(user_scores)
        max_score = max(u["final_score"] for u in user_scores)
        min_score = min(u["final_score"] for u in user_scores)
    else:
        avg_score = max_score = min_score = 0

    return render_template(
        "dashboard/admin_overview.html",
        cycle=cycle,
        user_scores=user_scores,
        avg_score=round(avg_score, 2),
        max_score=round(max_score, 2),
        min_score=round(min_score, 2),
        get_score_color=get_score_color,
    )


# Export routes
@bp.route("/export/<int:user_id>/<int:cycle_id>/excel")
@login_required
def export_user_excel(user_id, cycle_id):
    """Export individual user report as Excel."""
    user = db.session.get(User, user_id)
    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("dashboard.my_dashboard"))

    # Check permissions
    if user_id != current_user.id and user.parent_id != current_user.id and not current_user.is_admin:
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard.my_dashboard"))

    cycle = db.session.get(TargetCycle, cycle_id)
    score_data = calculate_user_score(user_id, cycle_id)

    try:
        import openpyxl
        from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    except ImportError:
        flash("Excel export requires openpyxl. Install with: pip install openpyxl", "danger")
        return redirect(url_for("dashboard.my_dashboard"))

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "KPI Report"

    # Header styling
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="2563EB", end_color="2563EB", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )

    # Title
    ws.merge_cells("A1:F1")
    ws["A1"] = f"KPI Report - {user.name}"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"Cycle: {cycle.name}"
    ws["A3"] = f"Role: {user.display_role}"
    ws["A4"] = f"Location: {user.geographic_path}"
    ws["A5"] = f"Final Score: {score_data['final_score']}"
    ws["A5"].font = Font(bold=True, size=12)

    # Headers
    headers = ["KPI", "Weight", "Target", "Achieved", "Achievement %", "Points"]
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=7, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.border = thin_border
        cell.alignment = Alignment(horizontal="center")

    # Data rows
    for row, comp in enumerate(score_data["components"], 8):
        ws.cell(row=row, column=1, value=comp["kpi_name"]).border = thin_border
        ws.cell(row=row, column=2, value=comp["weight"]).border = thin_border
        ws.cell(row=row, column=3, value=comp["target_value"] or "N/A").border = thin_border
        ws.cell(row=row, column=4, value=comp["achieved_value"] or "N/A").border = thin_border
        ws.cell(row=row, column=5, value=f"{comp['achievement_pct']}%").border = thin_border
        ws.cell(row=row, column=6, value=comp["points"]).border = thin_border

    # Total row
    total_row = 8 + len(score_data["components"])
    ws.cell(row=total_row, column=1, value="TOTAL").font = Font(bold=True)
    ws.cell(row=total_row, column=6, value=score_data["final_score"]).font = Font(bold=True)

    # Auto-width
    for col in ws.columns:
        max_length = 0
        for cell in col:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        ws.column_dimensions[col[0].column_letter].width = max_length + 2

    # Save to buffer
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    filename = f"kpi_report_{user.username}_{cycle.name.replace(' ', '_')}.xlsx"
    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@bp.route("/export/<int:user_id>/<int:cycle_id>/pdf")
@login_required
def export_user_pdf(user_id, cycle_id):
    """Export individual user report as PDF."""
    user = db.session.get(User, user_id)
    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("dashboard.my_dashboard"))

    # Check permissions
    if user_id != current_user.id and user.parent_id != current_user.id and not current_user.is_admin:
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard.my_dashboard"))

    cycle = db.session.get(TargetCycle, cycle_id)
    score_data = calculate_user_score(user_id, cycle_id)

    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    except ImportError:
        flash("PDF export requires reportlab. Install with: pip install reportlab", "danger")
        return redirect(url_for("dashboard.my_dashboard"))

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = []

    # Title
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=16,
        spaceAfter=12,
    )
    elements.append(Paragraph(f"KPI Report - {user.name}", title_style))
    elements.append(Paragraph(f"Cycle: {cycle.name}", styles["Normal"]))
    elements.append(Paragraph(f"Role: {user.display_role}", styles["Normal"]))
    elements.append(Paragraph(f"Location: {user.geographic_path}", styles["Normal"]))
    elements.append(Spacer(1, 12))

    # Score summary
    score_style = ParagraphStyle(
        "Score",
        parent=styles["Heading2"],
        fontSize=20,
        textColor=colors.green if score_data["final_score"] >= 80 else
                   colors.orange if score_data["final_score"] >= 50 else colors.red,
    )
    elements.append(Paragraph(f"Final Score: {score_data['final_score']}/100", score_style))
    elements.append(Spacer(1, 12))

    # Table data
    data = [["KPI", "Weight", "Target", "Achieved", "Points"]]
    for comp in score_data["components"]:
        data.append([
            comp["kpi_name"],
            str(comp["weight"]),
            str(comp["target_value"] or "N/A"),
            str(comp["achieved_value"] or "N/A"),
            str(comp["points"]),
        ])
    data.append(["TOTAL", "", "", "", str(score_data["final_score"])])

    # Create table
    table = Table(data)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 10),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 10),
        ("BACKGROUND", (0, 1), (-1, -2), colors.white),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#F3F4F6")),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
    ]))
    elements.append(table)

    doc.build(elements)
    buffer.seek(0)

    filename = f"kpi_report_{user.username}_{cycle.name.replace(' ', '_')}.pdf"
    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype="application/pdf",
    )
