from datetime import datetime, timezone, timedelta
from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.achievements import bp
from app.models import (
    Achievement, AchievementAuditLog, CorrectionRequest,
    Target, TargetCycle, KPIComponent, User
)
from app.auth.routes import role_required
from app.dashboard.score_calc import get_rolled_up_achievement
from config import Config


def get_user_achievements(user_id, cycle_id):
    """Get all achievements for a user in a cycle."""
    return Achievement.query.filter_by(user_id=user_id, cycle_id=cycle_id).all()


def get_pending_corrections(user_id):
    """Get pending correction requests for a user's subordinates."""
    subordinates = User.query.filter_by(parent_id=user_id, is_active=True).all()
    sub_ids = [s.id for s in subordinates]
    return (
        CorrectionRequest.query
        .filter(
            CorrectionRequest.requested_by.in_(sub_ids),
            CorrectionRequest.status == "pending"
        )
        .all()
    )


# Enter achievement for cascade/admin_direct KPIs
@bp.route("/enter/<int:kpi_component_id>", methods=["GET", "POST"])
@login_required
def enter_achievement(kpi_component_id):
    """Enter achievement for a KPI component.
    
    Cascade KPIs: only SPOs can enter sales directly.
    MO/ASM/RSM sales are auto-calculated from subordinates.
    """
    kpi = db.session.get(KPIComponent, kpi_component_id)
    if not kpi:
        flash("KPI component not found.", "danger")
        return redirect(url_for("auth.dashboard"))

    # Validate KPI role matches user role
    if kpi.role != current_user.role and not current_user.is_admin:
        flash("This KPI is not applicable to your role.", "danger")
        return redirect(url_for("auth.dashboard"))

    cycle = TargetCycle.get_or_create_current()
    if cycle.is_locked and not current_user.is_admin:
        flash("This cycle is locked. Only admin can make changes.", "warning")
        return redirect(url_for("auth.dashboard"))

    # Block non-SPO users from entering cascade KPI achievements manually
    if kpi.assignment_method == "cascade" and not current_user.is_so_spo and not current_user.is_admin:
        flash(
            f"\"{kpi.name}\" is auto-calculated from your team's sales. "
            "Only SPOs can enter sales directly.",
            "warning"
        )
        return redirect(url_for("achievements.my_achievements"))

    # Block admin_direct KPIs from manual entry — use Visit Entry instead
    if kpi.assignment_method == "admin_direct" and not current_user.is_admin:
        flash(
            f"\"{kpi.name}\" is logged through Visit Entry. "
            "Please use the Visit Entry page instead.",
            "warning"
        )
        return redirect(url_for("achievements.my_achievements"))

    # Get the target for this KPI
    target = Target.query.filter_by(
        cycle_id=cycle.id, kpi_component_id=kpi.id, user_id=current_user.id
    ).first()

    if not target and kpi.assignment_method != "boss_mark":
        flash("No target assigned for this KPI.", "warning")
        return redirect(url_for("targets.my_targets"))

    # Check existing achievement
    existing = Achievement.query.filter_by(
        cycle_id=cycle.id, kpi_component_id=kpi.id, user_id=current_user.id
    ).first()

    # For cascade KPIs, show the rolled-up value if user is not SPO
    rolled_up_value = None
    if kpi.assignment_method == "cascade" and not current_user.is_so_spo:
        rolled_up_value = get_rolled_up_achievement(current_user.id, kpi.id, cycle.id)

    if request.method == "POST":
        achieved_value_str = request.form.get("achieved_value", "").strip()
        if not achieved_value_str:
            flash("Achievement value is required.", "danger")
            return redirect(url_for("achievements.enter_achievement", kpi_component_id=kpi.id))

        try:
            achieved_value = float(achieved_value_str)
            if achieved_value < 0:
                raise ValueError
        except ValueError:
            flash("Achievement value must be a positive number.", "danger")
            return redirect(url_for("achievements.enter_achievement", kpi_component_id=kpi.id))

        if existing:
            # Check if within self-edit window
            if existing.can_self_edit or current_user.is_admin:
                old_value = existing.achieved_value
                existing.achieved_value = achieved_value
                existing.entered_by = current_user.id

                # Log the change
                audit_log = AchievementAuditLog(
                    achievement_id=existing.id,
                    old_value=old_value,
                    new_value=achieved_value,
                    changed_by=current_user.id,
                    change_type="self_edit" if existing.can_self_edit else "admin_override",
                )
                db.session.add(audit_log)
                db.session.commit()
                flash("Achievement updated.", "success")
            else:
                flash("Self-edit window has expired. Please submit a correction request.", "warning")
                return redirect(url_for("achievements.my_achievements"))
        else:
            achievement = Achievement(
                cycle_id=cycle.id,
                kpi_component_id=kpi.id,
                user_id=current_user.id,
                target_id=target.id if target else None,
                achieved_value=achieved_value,
                entered_by=current_user.id,
            )
            db.session.add(achievement)
            db.session.commit()
            flash("Achievement submitted.", "success")

        return redirect(url_for("achievements.my_achievements"))

    return render_template(
        "achievements/enter_achievement.html",
        kpi=kpi,
        target=target,
        existing=existing,
        cycle=cycle,
        rolled_up_value=rolled_up_value,
    )


# Boss mark entry for Discipline/Reporting
@bp.route("/boss-mark/<int:user_id>", methods=["GET", "POST"])
@login_required
def boss_mark(user_id):
    """Boss enters mark for Discipline/Reporting KPIs."""
    subordinate = db.session.get(User, user_id)
    if not subordinate:
        flash("User not found.", "danger")
        return redirect(url_for("auth.dashboard"))

    # Verify current user is the boss
    if subordinate.parent_id != current_user.id and not current_user.is_admin:
        flash("You can only enter marks for your direct subordinates.", "danger")
        return redirect(url_for("auth.dashboard"))

    cycle = TargetCycle.get_or_create_current()
    if cycle.is_locked and not current_user.is_admin:
        flash("This cycle is locked.", "warning")
        return redirect(url_for("auth.dashboard"))

    # Get boss_mark KPIs for this user's role
    boss_mark_kpis = KPIComponent.query.filter_by(
        role=subordinate.role, assignment_method="boss_mark"
    ).all()

    if request.method == "POST":
        saved_count = 0
        for kpi in boss_mark_kpis:
            value_str = request.form.get(f"mark_{kpi.id}", "").strip()
            if value_str:
                try:
                    value = float(value_str)
                    if value < 0 or value > kpi.weight:
                        flash(f"Mark for {kpi.name} must be between 0 and {kpi.weight}.", "danger")
                        return redirect(url_for("achievements.boss_mark", user_id=user_id))
                except ValueError:
                    flash(f"Invalid mark for {kpi.name}.", "danger")
                    return redirect(url_for("achievements.boss_mark", user_id=user_id))

                existing = Achievement.query.filter_by(
                    cycle_id=cycle.id, kpi_component_id=kpi.id, user_id=user_id
                ).first()

                if existing:
                    old_value = existing.achieved_value
                    existing.achieved_value = value
                    existing.entered_by = current_user.id

                    audit_log = AchievementAuditLog(
                        achievement_id=existing.id,
                        old_value=old_value,
                        new_value=value,
                        changed_by=current_user.id,
                        change_type="boss_approved" if existing.can_self_edit else "admin_override",
                    )
                    db.session.add(audit_log)
                else:
                    achievement = Achievement(
                        cycle_id=cycle.id,
                        kpi_component_id=kpi.id,
                        user_id=user_id,
                        achieved_value=value,
                        entered_by=current_user.id,
                    )
                    db.session.add(achievement)
                saved_count += 1

        db.session.commit()
        flash(f"Marks saved for {saved_count} KPI(s).", "success")
        return redirect(url_for("achievements.view_subordinate", user_id=user_id))

    # Get existing marks
    existing_marks = {}
    for kpi in boss_mark_kpis:
        existing = Achievement.query.filter_by(
            cycle_id=cycle.id, kpi_component_id=kpi.id, user_id=user_id
        ).first()
        if existing:
            existing_marks[kpi.id] = existing

    return render_template(
        "achievements/boss_mark.html",
        subordinate=subordinate,
        boss_mark_kpis=boss_mark_kpis,
        existing_marks=existing_marks,
        cycle=cycle,
    )


# View subordinate achievements
@bp.route("/subordinate/<int:user_id>")
@login_required
def view_subordinate(user_id):
    """View achievements for a subordinate."""
    subordinate = db.session.get(User, user_id)
    if not subordinate:
        flash("User not found.", "danger")
        return redirect(url_for("auth.dashboard"))

    # Verify current user is the boss or admin
    if subordinate.parent_id != current_user.id and not current_user.is_admin:
        flash("You can only view achievements for your direct subordinates.", "danger")
        return redirect(url_for("auth.dashboard"))

    cycle = TargetCycle.get_or_create_current()
    achievements = get_user_achievements(user_id, cycle.id)

    return render_template(
        "achievements/view_subordinate.html",
        subordinate=subordinate,
        achievements=achievements,
        cycle=cycle,
    )


# My achievements
@bp.route("/my-achievements")
@login_required
def my_achievements():
    """View my achievements for the current cycle."""
    cycle = TargetCycle.get_or_create_current()
    achievements = get_user_achievements(current_user.id, cycle.id)

    # Get all KPIs for my role
    all_kpis = KPIComponent.query.filter_by(role=current_user.role).all()

    # Map achievements by KPI
    achievement_map = {a.kpi_component_id: a for a in achievements}

    # For cascade KPIs, compute rolled-up achievement for managers
    rolled_up_map = {}
    for kpi in all_kpis:
        if kpi.assignment_method == "cascade" and not current_user.is_so_spo:
            rolled_up_map[kpi.id] = get_rolled_up_achievement(
                current_user.id, kpi.id, cycle.id
            )

    return render_template(
        "achievements/my_achievements.html",
        all_kpis=all_kpis,
        achievement_map=achievement_map,
        rolled_up_map=rolled_up_map,
        cycle=cycle,
    )


# Submit correction request
@bp.route("/correction-request/<int:achievement_id>", methods=["GET", "POST"])
@login_required
def correction_request(achievement_id):
    """Submit a correction request for an achievement."""
    achievement = db.session.get(Achievement, achievement_id)
    if not achievement:
        flash("Achievement not found.", "danger")
        return redirect(url_for("auth.dashboard"))

    if achievement.user_id != current_user.id:
        flash("You can only request corrections for your own achievements.", "danger")
        return redirect(url_for("auth.dashboard"))

    cycle = db.session.get(TargetCycle, achievement.cycle_id)
    if cycle.is_locked and not current_user.is_admin:
        flash("This cycle is locked.", "warning")
        return redirect(url_for("auth.dashboard"))

    if request.method == "POST":
        new_value_str = request.form.get("new_value", "").strip()
        reason = request.form.get("reason", "").strip()

        if not new_value_str or not reason:
            flash("New value and reason are required.", "danger")
            return redirect(url_for("achievements.correction_request", achievement_id=achievement_id))

        try:
            new_value = float(new_value_str)
            if new_value < 0:
                raise ValueError
        except ValueError:
            flash("New value must be a positive number.", "danger")
            return redirect(url_for("achievements.correction_request", achievement_id=achievement_id))

        correction = CorrectionRequest(
            achievement_id=achievement.id,
            requested_by=current_user.id,
            old_value=achievement.achieved_value,
            new_value=new_value,
            reason=reason,
            status="pending",
        )
        db.session.add(correction)
        db.session.commit()

        flash("Correction request submitted.", "success")
        return redirect(url_for("achievements.my_achievements"))

    return render_template(
        "achievements/correction_request.html",
        achievement=achievement,
        cycle=cycle,
    )


# Review correction request
@bp.route("/correction/<int:correction_id>/<action>", methods=["POST"])
@login_required
def review_correction(correction_id, action):
    """Approve or reject a correction request."""
    correction = db.session.get(CorrectionRequest, correction_id)
    if not correction:
        flash("Correction request not found.", "danger")
        return redirect(url_for("auth.dashboard"))

    # Verify current user is the boss of the requester
    requester = db.session.get(User, correction.requested_by)
    if not requester or (requester.parent_id != current_user.id and not current_user.is_admin):
        flash("You can only review correction requests from your direct subordinates.", "danger")
        return redirect(url_for("auth.dashboard"))

    if action not in ["approved", "rejected"]:
        flash("Invalid action.", "danger")
        return redirect(url_for("auth.dashboard"))

    correction.status = action
    correction.reviewed_by = current_user.id
    correction.reviewed_at = datetime.now(timezone.utc)

    if action == "approved":
        achievement = db.session.get(Achievement, correction.achievement_id)
        if achievement:
            old_value = achievement.achieved_value
            achievement.achieved_value = correction.new_value
            achievement.entered_by = current_user.id

            audit_log = AchievementAuditLog(
                achievement_id=achievement.id,
                old_value=old_value,
                new_value=correction.new_value,
                changed_by=current_user.id,
                reason=correction.reason,
                change_type="boss_approved",
            )
            db.session.add(audit_log)

    db.session.commit()
    flash(f"Correction request {action}.", "success")
    return redirect(url_for("achievements.pending_corrections"))


# Pending corrections
@bp.route("/pending-corrections")
@login_required
def pending_corrections():
    """View pending correction requests from subordinates."""
    corrections = get_pending_corrections(current_user.id)
    return render_template(
        "achievements/pending_corrections.html",
        corrections=corrections,
    )


# API: Get achievement status
@bp.route("/api/achievement-status/<int:kpi_component_id>")
@login_required
def achievement_status(kpi_component_id):
    """API to get achievement status for a KPI."""
    cycle = TargetCycle.get_or_create_current()
    achievement = Achievement.query.filter_by(
        cycle_id=cycle.id, kpi_component_id=kpi_component_id, user_id=current_user.id
    ).first()

    if not achievement:
        return jsonify({"status": "not_entered"})

    return jsonify({
        "status": "entered",
        "value": achievement.achieved_value,
        "can_edit": achievement.can_self_edit or current_user.is_admin,
        "created_at": achievement.created_at.isoformat(),
    })
