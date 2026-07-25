import json
from datetime import datetime, date, timezone
from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.visits import bp
from app.models import (
    Contact, VisitLog, KPIComponent, Achievement, TargetCycle,
    Division, District, Upazila, Union, Village
)
from app.auth.routes import role_required


# ==================== VISIT ENTRY PAGES ====================


@bp.route("/")
@login_required
@role_required("so_spo", "mo", "asm", "rsm")
def index():
    """Visit entry home — shows KPI forms available for the user's role."""
    cycle = TargetCycle.get_or_create_current()
    role = current_user.role

    # Get KPI components with admin_direct assignment method for this role
    # (visit-based KPIs are admin_direct type)
    kpi_components = KPIComponent.query.filter_by(
        role=role, assignment_method="admin_direct"
    ).all()

    # Get address geo data for dropdowns
    divisions = Division.query.filter_by(is_active=True).order_by(Division.name).all()

    return render_template(
        "visits/index.html",
        cycle=cycle,
        kpi_components=kpi_components,
        divisions=divisions,
    )


@bp.route("/form/<int:kpi_id>")
@login_required
@role_required("so_spo", "mo", "asm", "rsm")
def visit_form(kpi_id):
    """Show the visit entry form for a specific KPI."""
    kpi = db.session.get(KPIComponent, kpi_id)
    if not kpi or kpi.role != current_user.role:
        flash("Invalid KPI component.", "danger")
        return redirect(url_for("visits.index"))

    cycle = TargetCycle.get_or_create_current()
    divisions = Division.query.filter_by(is_active=True).order_by(Division.name).all()

    return render_template(
        "visits/visit_form.html",
        kpi=kpi,
        cycle=cycle,
        divisions=divisions,
    )


# ==================== API ENDPOINTS ====================


@bp.route("/api/contact-lookup")
@login_required
def contact_lookup():
    """Look up a contact by mobile number for revisit (searches across all types)."""
    mobile = request.args.get("mobile", "").strip()

    if not mobile:
        return jsonify({"found": False, "message": "Mobile number required."})

    contact = Contact.query.filter_by(mobile=mobile).first()
    if contact:
        # Check if already visited today
        today = date.today()
        today_visit = VisitLog.query.filter_by(
            contact_id=contact.id, visit_date=today
        ).first()

        return jsonify({
            "found": True,
            "contact": {
                "id": contact.id,
                "name": contact.name,
                "mobile": contact.mobile,
                "designation": contact.designation,
                "address": contact.address_path,
                "division_id": contact.division_id,
                "district_id": contact.district_id,
                "upazila_id": contact.upazila_id,
                "union_name": contact.union_name,
                "village": contact.village,
            },
            "already_visited_today": today_visit is not None,
            "today_visit_count": VisitLog.query.filter_by(
                contact_id=contact.id, visit_date=today
            ).count(),
        })

    return jsonify({"found": False})


@bp.route("/api/contact", methods=["POST"])
@login_required
def create_contact():
    """Create a new contact."""
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "No data provided."})

    contact_type = data.get("type", "").strip()
    name = data.get("name", "").strip()
    mobile = data.get("mobile", "").strip()

    if not contact_type or not name or not mobile:
        return jsonify({"success": False, "message": "Type, name, and mobile are required."})

    # Check if contact already exists
    existing = Contact.query.filter_by(type=contact_type, mobile=mobile).first()
    if existing:
        return jsonify({
            "success": False,
            "message": "This contact already exists — please use Revisit instead."
        })

    contact = Contact(
        type=contact_type,
        name=name,
        mobile=mobile,
        designation=data.get("designation"),
        division_id=data.get("division_id"),
        district_id=data.get("district_id"),
        upazila_id=data.get("upazila_id"),
        union_name=data.get("union_name"),
        village=data.get("village"),
        created_by=current_user.id,
    )
    db.session.add(contact)
    db.session.flush()

    return jsonify({
        "success": True,
        "contact": {
            "id": contact.id,
            "name": contact.name,
            "mobile": contact.mobile,
        }
    })


@bp.route("/api/visit-log", methods=["POST"])
@login_required
@role_required("so_spo", "mo", "asm", "rsm")
def submit_visit_log():
    """Submit a visit log entry. Creates VisitLog and increments Achievement."""
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "No data provided."})

    kpi_component_id = data.get("kpi_component_id")
    contact_id = data.get("contact_id")
    visit_type = data.get("visit_type", "new")
    visit_date_str = data.get("visit_date")
    extra_data = data.get("extra_data", {})

    if not kpi_component_id or not visit_date_str:
        return jsonify({"success": False, "message": "KPI and visit date are required."})

    # Validate KPI belongs to user's role
    kpi = db.session.get(KPIComponent, kpi_component_id)
    if not kpi or kpi.role != current_user.role:
        return jsonify({"success": False, "message": "Invalid KPI component."})

    # Parse visit date
    try:
        visit_date = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"success": False, "message": "Invalid date format."})

    # Check same-day duplicate for contact
    if contact_id:
        existing_visit = VisitLog.query.filter_by(
            contact_id=contact_id, visit_date=visit_date
        ).first()
        if existing_visit:
            return jsonify({
                "success": False,
                "message": "This contact has already been visited today."
            })

    cycle = TargetCycle.get_or_create_current()

    # Create VisitLog
    visit_log = VisitLog(
        contact_id=contact_id,
        kpi_component_id=kpi_component_id,
        user_id=current_user.id,
        cycle_id=cycle.id,
        visit_type=visit_type,
        visit_date=visit_date,
        extra_data=json.dumps(extra_data) if extra_data else None,
        photo_path=data.get("photo_path"),
    )
    db.session.add(visit_log)

    # Increment achievement count
    achievement = Achievement.query.filter_by(
        user_id=current_user.id,
        kpi_component_id=kpi_component_id,
        cycle_id=cycle.id,
    ).first()

    if achievement:
        achievement.achieved_value += 1
        achievement.entered_by = current_user.id
    else:
        achievement = Achievement(
            cycle_id=cycle.id,
            kpi_component_id=kpi_component_id,
            user_id=current_user.id,
            achieved_value=1,
            entered_by=current_user.id,
        )
        db.session.add(achievement)

    db.session.commit()

    return jsonify({
        "success": True,
        "message": f"Visit logged successfully! Achievement count: {int(achievement.achieved_value)}",
        "achievement_count": int(achievement.achieved_value),
    })


@bp.route("/api/visit-logs")
@login_required
@role_required("so_spo", "mo", "asm", "rsm")
def get_visit_logs():
    """Get visit logs for the current user in the active cycle."""
    cycle = TargetCycle.get_or_create_current()
    kpi_id = request.args.get("kpi_id", type=int)

    query = VisitLog.query.filter_by(user_id=current_user.id, cycle_id=cycle.id)
    if kpi_id:
        query = query.filter_by(kpi_component_id=kpi_id)

    logs = query.order_by(VisitLog.visit_date.desc(), VisitLog.created_at.desc()).limit(50).all()

    result = []
    for log in logs:
        result.append({
            "id": log.id,
            "kpi_name": log.kpi_component.name,
            "contact_name": log.contact.name if log.contact else "—",
            "contact_mobile": log.contact.mobile if log.contact else "—",
            "visit_type": log.visit_type,
            "visit_date": log.visit_date.strftime("%Y-%m-%d"),
            "extra_data": log.extra,
            "created_at": log.created_at.strftime("%Y-%m-%d %H:%M"),
        })

    return jsonify(result)


@bp.route("/api/address-districts/<int:division_id>")
@login_required
def address_districts(division_id):
    """API for address geo cascading — districts by division."""
    districts = District.query.filter_by(division_id=division_id, is_active=True).all()
    return jsonify([{"id": d.id, "name": d.name} for d in districts])


@bp.route("/api/address-upazilas/<int:district_id>")
@login_required
def address_upazilas(district_id):
    """API for address geo cascading — upazilas by district."""
    upazilas = Upazila.query.filter_by(district_id=district_id, is_active=True).all()
    return jsonify([{"id": u.id, "name": u.name} for u in upazilas])


@bp.route("/api/address-unions/<int:upazila_id>")
@login_required
def address_unions(upazila_id):
    """API for address geo cascading — unions by upazila."""
    unions = Union.query.filter_by(upazila_id=upazila_id, is_active=True).all()
    return jsonify([{"id": u.id, "name": u.name} for u in unions])


@bp.route("/api/address-villages/<int:union_id>")
@login_required
def address_villages(union_id):
    """API for address geo cascading — villages by union."""
    villages = Village.query.filter_by(union_id=union_id, is_active=True).all()
    return jsonify([{"id": v.id, "name": v.name} for v in villages])
