from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.kpi_config import bp
from app.models import KPIComponent, TargetCycle
from app.auth.routes import role_required
from config import Config


@bp.route("/")
@login_required
@role_required("admin")
def dashboard():
    """KPI Component configuration dashboard."""
    cycles = TargetCycle.query.order_by(TargetCycle.start_date.desc()).all()
    current_cycle = TargetCycle.get_or_create_current()
    return render_template(
        "kpi_config/dashboard.html",
        cycles=cycles,
        current_cycle=current_cycle,
    )


@bp.route("/components")
@login_required
@role_required("admin")
def components():
    """List all KPI components grouped by role."""
    components_by_role = {}
    for role in ["rsm", "asm", "mo", "so_spo"]:
        comps = KPIComponent.query.filter_by(role=role).order_by(KPIComponent.name).all()
        total_weight = sum(c.weight for c in comps)
        components_by_role[role] = {
            "components": comps,
            "total_weight": total_weight,
            "is_valid": total_weight == 100,
        }
    return render_template("kpi_config/components.html", components_by_role=components_by_role)


@bp.route("/components/create", methods=["GET", "POST"])
@login_required
@role_required("admin")
def create_component():
    """Create a new KPI component."""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        role = request.form.get("role", "")
        weight = request.form.get("weight", "")
        assignment_method = request.form.get("assignment_method", "")

        if not name or not role or not weight or not assignment_method:
            flash("All fields are required.", "danger")
            return redirect(url_for("kpi_config.create_component"))

        if role not in ["rsm", "asm", "mo", "so_spo"]:
            flash("Invalid role.", "danger")
            return redirect(url_for("kpi_config.create_component"))

        try:
            weight = int(weight)
            if weight <= 0 or weight > 100:
                raise ValueError
        except ValueError:
            flash("Weight must be between 1 and 100.", "danger")
            return redirect(url_for("kpi_config.create_component"))

        if assignment_method not in ["cascade", "admin_direct", "boss_mark"]:
            flash("Invalid assignment method.", "danger")
            return redirect(url_for("kpi_config.create_component"))

        # Check weight sum
        existing_weight = db.session.query(db.func.sum(KPIComponent.weight)).filter_by(role=role).scalar() or 0
        if existing_weight + weight > 100:
            flash(
                f"Adding this component would make total weight {existing_weight + weight} (max 100). "
                f"Current total: {existing_weight}",
                "danger",
            )
            return redirect(url_for("kpi_config.create_component"))

        component = KPIComponent(
            name=name,
            role=role,
            weight=weight,
            assignment_method=assignment_method,
        )
        db.session.add(component)
        db.session.commit()

        flash(f"KPI component '{name}' created successfully.", "success")
        return redirect(url_for("kpi_config.components"))

    return render_template(
        "kpi_config/create_component.html",
        roles=Config.ROLE_DISPLAY,
        methods={"cascade": "Cascade (Sales & Collection)", "admin_direct": "Admin Direct", "boss_mark": "Boss-Entered Mark"},
    )


@bp.route("/components/<int:component_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("admin")
def edit_component(component_id):
    """Edit a KPI component."""
    component = db.session.get(KPIComponent, component_id)
    if not component:
        flash("Component not found.", "danger")
        return redirect(url_for("kpi_config.components"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        role = request.form.get("role", "")
        weight = request.form.get("weight", "")
        assignment_method = request.form.get("assignment_method", "")

        if not name or not role or not weight or not assignment_method:
            flash("All fields are required.", "danger")
            return redirect(url_for("kpi_config.edit_component", component_id=component_id))

        if role not in ["rsm", "asm", "mo", "so_spo"]:
            flash("Invalid role.", "danger")
            return redirect(url_for("kpi_config.edit_component", component_id=component_id))

        try:
            weight = int(weight)
            if weight <= 0 or weight > 100:
                raise ValueError
        except ValueError:
            flash("Weight must be between 1 and 100.", "danger")
            return redirect(url_for("kpi_config.edit_component", component_id=component_id))

        if assignment_method not in ["cascade", "admin_direct", "boss_mark"]:
            flash("Invalid assignment method.", "danger")
            return redirect(url_for("kpi_config.edit_component", component_id=component_id))

        # Check weight sum (exclude current component)
        existing_weight = db.session.query(db.func.sum(KPIComponent.weight)).filter(
            KPIComponent.role == role, KPIComponent.id != component_id
        ).scalar() or 0
        if existing_weight + weight > 100:
            flash(
                f"Saving this would make total weight {existing_weight + weight} (max 100). "
                f"Current total without this component: {existing_weight}",
                "danger",
            )
            return redirect(url_for("kpi_config.edit_component", component_id=component_id))

        component.name = name
        component.role = role
        component.weight = weight
        component.assignment_method = assignment_method
        db.session.commit()

        flash(f"KPI component '{name}' updated successfully.", "success")
        return redirect(url_for("kpi_config.components"))

    return render_template(
        "kpi_config/edit_component.html",
        component=component,
        roles=Config.ROLE_DISPLAY,
        methods={"cascade": "Cascade (Sales & Collection)", "admin_direct": "Admin Direct", "boss_mark": "Boss-Entered Mark"},
    )


@bp.route("/components/<int:component_id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_component(component_id):
    """Delete a KPI component."""
    component = db.session.get(KPIComponent, component_id)
    if not component:
        flash("Component not found.", "danger")
        return redirect(url_for("kpi_config.components"))

    name = component.name
    db.session.delete(component)
    db.session.commit()

    flash(f"KPI component '{name}' deleted.", "success")
    return redirect(url_for("kpi_config.components"))


@bp.route("/api/weight-check/<role>")
@login_required
@role_required("admin")
def check_weight(role):
    """API endpoint to check current weight total for a role."""
    total = db.session.query(db.func.sum(KPIComponent.weight)).filter_by(role=role).scalar() or 0
    return jsonify({"total": total, "remaining": 100 - total, "is_valid": total == 100})
