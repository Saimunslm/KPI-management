from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.targets import bp
from app.models import Target, TargetCycle, KPIComponent, User
from app.dashboard.score_calc import get_rolled_up_achievement
from app.auth.routes import role_required
from config import Config


def get_subordinates(user):
    """Get direct subordinates of a user."""
    return User.query.filter_by(parent_id=user.id, is_active=True).all()


def get_cascade_targets(user, cycle_id):
    """Get cascade targets (sales & collection) for a user in a cycle."""
    return (
        Target.query.filter_by(user_id=user.id, cycle_id=cycle_id)
        .join(KPIComponent)
        .filter(KPIComponent.assignment_method == "cascade")
        .all()
    )


def get_subordinate_targets(target_id, cycle_id):
    """Get targets distributed to subordinates from a parent target."""
    return Target.query.filter_by(parent_target_id=target_id, cycle_id=cycle_id).all()


# Admin: Set top-level targets for RSMs
@bp.route("/admin/cascade", methods=["GET", "POST"])
@login_required
@role_required("admin")
def admin_cascade():
    """Admin sets cascade targets for RSMs."""
    cycle = TargetCycle.get_or_create_current()

    if cycle.is_locked:
        flash("This cycle is locked. No changes allowed.", "warning")
        return redirect(url_for("targets.admin_cascade"))

    # Get cascade KPI components (sales & collection)
    cascade_kpis = KPIComponent.query.filter_by(assignment_method="cascade").all()
    # Group by role
    kpis_by_role = {}
    for kpi in cascade_kpis:
        if kpi.role not in kpis_by_role:
            kpis_by_role[kpi.role] = []
        kpis_by_role[kpi.role].append(kpi)

    # Get all RSMs
    rsms = User.query.filter_by(role="rsm", is_active=True).all()

    if request.method == "POST":
        action = request.form.get("action", "")

        if action == "set_rsm_target":
            rsm_id = request.form.get("rsm_id")
            kpi_id = request.form.get("kpi_id")
            target_value = request.form.get("target_value")

            if not rsm_id or not kpi_id or not target_value:
                flash("All fields are required.", "danger")
                return redirect(url_for("targets.admin_cascade"))

            try:
                target_value = float(target_value)
                if target_value <= 0:
                    raise ValueError
            except ValueError:
                flash("Target value must be a positive number.", "danger")
                return redirect(url_for("targets.admin_cascade"))

            # Check if target already exists
            existing = Target.query.filter_by(
                cycle_id=cycle.id, kpi_component_id=kpi_id, user_id=rsm_id
            ).first()

            if existing:
                existing.target_value = target_value
                existing.assigned_by = current_user.id
                flash("Target updated.", "success")
            else:
                target = Target(
                    cycle_id=cycle.id,
                    kpi_component_id=kpi_id,
                    user_id=rsm_id,
                    assigned_by=current_user.id,
                    target_value=target_value,
                )
                db.session.add(target)
                flash("Target created.", "success")

            db.session.commit()
            return redirect(url_for("targets.admin_cascade"))

    return render_template(
        "targets/admin_cascade.html",
        cycle=cycle,
        rsms=rsms,
        kpis_by_role=kpis_by_role,
        get_cascade_targets=get_cascade_targets,
    )


# RSM/ASM/MO: Distribute targets to subordinates
@bp.route("/cascade/distribute/<int:target_id>", methods=["GET", "POST"])
@login_required
def cascade_distribute(target_id):
    """Distribute a target to subordinates."""
    target = db.session.get(Target, target_id)
    if not target:
        flash("Target not found.", "danger")
        return redirect(url_for("auth.dashboard"))

    # Only the target owner can distribute
    if target.user_id != current_user.id and not current_user.is_admin:
        flash("You can only distribute your own targets.", "danger")
        return redirect(url_for("auth.dashboard"))

    cycle = db.session.get(TargetCycle, target.cycle_id)
    if cycle.is_locked:
        flash("This cycle is locked.", "warning")
        return redirect(url_for("auth.dashboard"))

    # Get subordinates
    user = db.session.get(User, target.user_id)
    subordinates = get_subordinates(user)

    if not subordinates:
        flash("No subordinates found to distribute to.", "warning")
        return redirect(url_for("targets.my_targets"))

    # Get existing distributed targets
    distributed = get_subordinate_targets(target.id, cycle.id)
    distributed_map = {d.user_id: d for d in distributed}

    if request.method == "POST":
        total_distributed = 0
        new_distributions = []

        for sub in subordinates:
            value_str = request.form.get(f"target_{sub.id}", "").strip()
            if value_str:
                try:
                    value = float(value_str)
                    if value < 0:
                        raise ValueError
                except ValueError:
                    flash(f"Invalid value for {sub.name}.", "danger")
                    return redirect(url_for("targets.cascade_distribute", target_id=target_id))
                total_distributed += value
            else:
                value = 0

            new_distributions.append((sub, value))

        # Validate: sum of subordinate targets must not exceed own target
        if total_distributed > target.target_value:
            flash(
                f"Total distributed ({total_distributed}) exceeds your target ({target.target_value}). "
                f"Over-allocation by {total_distributed - target.target_value}.",
                "danger",
            )
            return redirect(url_for("targets.cascade_distribute", target_id=target_id))

        # Save distributions
        for sub, value in new_distributions:
            existing = distributed_map.get(sub.id)
            if value > 0:
                if existing:
                    existing.target_value = value
                    existing.assigned_by = current_user.id
                else:
                    new_target = Target(
                        cycle_id=cycle.id,
                        kpi_component_id=target.kpi_component_id,
                        user_id=sub.id,
                        assigned_by=current_user.id,
                        parent_target_id=target.id,
                        target_value=value,
                    )
                    db.session.add(new_target)
            elif existing:
                db.session.delete(existing)

        db.session.commit()
        flash("Targets distributed successfully.", "success")
        return redirect(url_for("targets.my_targets"))

    return render_template(
        "targets/cascade_distribute.html",
        target=target,
        subordinates=subordinates,
        distributed_map=distributed_map,
        total_distributed=sum(d.target_value for d in distributed),
    )


# Admin Direct: Bulk-set targets for activity KPIs
@bp.route("/admin/direct", methods=["GET", "POST"])
@login_required
@role_required("admin")
def admin_direct():
    """Admin sets admin_direct KPI targets for all users of a role."""
    cycle = TargetCycle.get_or_create_current()

    if cycle.is_locked:
        flash("This cycle is locked. No changes allowed.", "warning")
        return redirect(url_for("targets.admin_direct"))

    # Get admin_direct KPI components
    direct_kpis = KPIComponent.query.filter_by(assignment_method="admin_direct").all()
    kpis_by_role = {}
    for kpi in direct_kpis:
        if kpi.role not in kpis_by_role:
            kpis_by_role[kpi.role] = []
        kpis_by_role[kpi.role].append(kpi)

    selected_role = request.args.get("role", "so_spo")
    selected_kpi_id = request.args.get("kpi_id", "")

    users = []
    selected_kpi = None
    existing_targets = {}

    if selected_kpi_id:
        selected_kpi = db.session.get(KPIComponent, int(selected_kpi_id))
        if selected_kpi:
            users = User.query.filter_by(role=selected_kpi.role, is_active=True).all()
            # Get existing targets
            targets = Target.query.filter_by(
                cycle_id=cycle.id, kpi_component_id=selected_kpi.id
            ).all()
            existing_targets = {t.user_id: t for t in targets}

    if request.method == "POST":
        kpi_id = request.form.get("kpi_id")
        if not kpi_id:
            flash("Please select a KPI component.", "danger")
            return redirect(url_for("targets.admin_direct"))

        kpi = db.session.get(KPIComponent, int(kpi_id))
        if not kpi:
            flash("Invalid KPI component.", "danger")
            return redirect(url_for("targets.admin_direct"))

        users = User.query.filter_by(role=kpi.role, is_active=True).all()
        saved_count = 0

        for user in users:
            value_str = request.form.get(f"target_{user.id}", "").strip()
            if value_str:
                try:
                    value = float(value_str)
                    if value < 0:
                        raise ValueError
                except ValueError:
                    flash(f"Invalid value for {user.name}.", "danger")
                    return redirect(url_for("targets.admin_direct", role=kpi.role, kpi_id=kpi.id))

                existing = Target.query.filter_by(
                    cycle_id=cycle.id, kpi_component_id=kpi.id, user_id=user.id
                ).first()

                if existing:
                    existing.target_value = value
                    existing.assigned_by = current_user.id
                else:
                    target = Target(
                        cycle_id=cycle.id,
                        kpi_component_id=kpi.id,
                        user_id=user.id,
                        assigned_by=current_user.id,
                        target_value=value,
                    )
                    db.session.add(target)
                saved_count += 1

        db.session.commit()
        flash(f"Targets saved for {saved_count} users.", "success")
        return redirect(url_for("targets.admin_direct", role=kpi.role, kpi_id=kpi.id))

    return render_template(
        "targets/admin_direct.html",
        cycle=cycle,
        kpis_by_role=kpis_by_role,
        selected_role=selected_role,
        selected_kpi=selected_kpi,
        users=users,
        existing_targets=existing_targets,
    )


# My Targets view (for all non-admin roles)
@bp.route("/my-targets")
@login_required
@role_required("rsm", "asm", "mo", "so_spo")
def my_targets():
    """View my targets and distribute to subordinates if applicable."""
    cycle = TargetCycle.get_or_create_current()

    # Get my targets
    my_targets = (
        Target.query.filter_by(user_id=current_user.id, cycle_id=cycle.id)
        .all()
    )

    # Separate cascade and admin_direct
    cascade_targets = []
    direct_targets = []
    for t in my_targets:
        if t.kpi_component.assignment_method == "cascade":
            cascade_targets.append(t)
        elif t.kpi_component.assignment_method == "admin_direct":
            direct_targets.append(t)

    # Compute rolled-up achievement for cascade KPIs (for non-SPO users)
    rolled_up_map = {}
    for t in cascade_targets:
        if not current_user.is_so_spo:
            rolled_up_map[t.kpi_component_id] = get_rolled_up_achievement(
                current_user.id, t.kpi_component_id, cycle.id
            )

    # Get subordinates for cascade distribution
    subordinates = get_subordinates(current_user) if current_user.role != "so_spo" else []

    return render_template(
        "targets/my_targets.html",
        cycle=cycle,
        cascade_targets=cascade_targets,
        direct_targets=direct_targets,
        subordinates=subordinates,
        rolled_up_map=rolled_up_map,
        is_spo=current_user.is_so_spo,
    )


# API: Get subordinate targets
@bp.route("/api/subordinate-targets/<int:target_id>")
@login_required
def api_subordinate_targets(target_id):
    """API to get targets distributed to subordinates."""
    target = db.session.get(Target, target_id)
    if not target:
        return jsonify([])

    distributed = get_subordinate_targets(target.id, target.cycle_id)
    return jsonify([
        {
            "user_id": d.user_id,
            "user_name": d.user.name,
            "target_value": d.target_value,
        }
        for d in distributed
    ])


# API: Get user's targets for a cycle
@bp.route("/api/user-targets/<int:user_id>")
@login_required
def api_user_targets(user_id):
    """API to get all targets for a user in a cycle."""
    cycle = TargetCycle.get_or_create_current()
    targets = Target.query.filter_by(user_id=user_id, cycle_id=cycle.id).all()
    return jsonify([
        {
            "id": t.id,
            "kpi_name": t.kpi_component.name,
            "target_value": t.target_value,
            "assignment_method": t.kpi_component.assignment_method,
        }
        for t in targets
    ])
