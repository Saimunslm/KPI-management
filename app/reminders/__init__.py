"""Reminder and cycle automation logic."""

from datetime import datetime, timezone, date, timedelta
from calendar import monthrange
from app import db
from app.models import (
    TargetCycle, Target, Achievement, Notification, User, KPIComponent
)
from config import Config


def check_and_create_cycle():
    """Check if current month cycle exists, create if not. Lock previous cycle."""
    today = date.today()
    current_name = today.strftime("%B %Y")

    # Check if current cycle exists
    current_cycle = TargetCycle.query.filter_by(name=current_name).first()

    if not current_cycle:
        # Create new cycle
        last_day = monthrange(today.year, today.month)[1]
        current_cycle = TargetCycle(
            name=current_name,
            start_date=date(today.year, today.month, 1),
            end_date=date(today.year, today.month, last_day),
            is_active=True,
            is_locked=False,
        )
        db.session.add(current_cycle)

        # Lock previous cycle(s)
        previous_cycles = TargetCycle.query.filter(
            TargetCycle.is_locked == False,
            TargetCycle.end_date < date(today.year, today.month, 1)
        ).all()

        for cycle in previous_cycles:
            cycle.is_locked = True

        db.session.commit()

    return current_cycle


def get_working_days_elapsed(cycle_start):
    """Count working days (Mon-Sat) from cycle start to today."""
    today = date.today()
    if today < cycle_start:
        return 0

    days = 0
    current = cycle_start
    while current <= today:
        if current.weekday() < 6:  # Monday=0 to Saturday=5
            days += 1
        current += timedelta(days=1)

    return days


def calculate_expected_cumulative(target_value, cycle_start):
    """Calculate expected cumulative achievement based on pacing."""
    daily_expected = target_value / 26  # 26 working days per month
    days_elapsed = get_working_days_elapsed(cycle_start)
    return daily_expected * days_elapsed


def check_pacing_for_user(user, cycle):
    """Check if a user is behind on pacing for cascade/admin_direct KPIs."""
    from flask import url_for

    # Get all cascade and admin_direct KPIs for this user's role
    kpis = KPIComponent.query.filter(
        KPIComponent.role == user.role,
        KPIComponent.assignment_method.in_(["cascade", "admin_direct"])
    ).all()

    notifications_created = 0

    for kpi in kpis:
        # Get target
        target = Target.query.filter_by(
            cycle_id=cycle.id,
            kpi_component_id=kpi.id,
            user_id=user.id
        ).first()

        if not target:
            continue

        # Get achievement
        achievement = Achievement.query.filter_by(
            cycle_id=cycle.id,
            kpi_component_id=kpi.id,
            user_id=user.id
        ).first()

        # Check 1: No achievement at all (pending target reminder)
        if not achievement:
            # Check if we already sent this notification today
            existing = Notification.query.filter(
                Notification.user_id == user.id,
                Notification.notification_type == "pending_target",
                Notification.message.contains(kpi.name),
                Notification.created_at >= datetime.now(timezone.utc) - timedelta(days=1)
            ).first()

            if not existing:
                notification = Notification(
                    user_id=user.id,
                    message=f"You have a target for '{kpi.name}' but haven't entered any achievement yet.",
                    notification_type="pending_target",
                    link=url_for("achievements.enter_achievement", kpi_component_id=kpi.id),
                )
                db.session.add(notification)
                notifications_created += 1
            continue

        # Check 2: Behind on cumulative pacing
        expected = calculate_expected_cumulative(target.target_value, cycle.start_date)
        actual = achievement.achieved_value

        if actual < expected:
            # Check if we already sent this notification today
            existing = Notification.query.filter(
                Notification.user_id == user.id,
                Notification.notification_type == "pacing_behind",
                Notification.message.contains(kpi.name),
                Notification.created_at >= datetime.now(timezone.utc) - timedelta(days=1)
            ).first()

            if not existing:
                shortfall = expected - actual
                notification = Notification(
                    user_id=user.id,
                    message=(
                        f"You're behind on '{kpi.name}'. "
                        f"Expected: {expected:.1f}, Actual: {actual:.1f} "
                        f"(shortfall: {shortfall:.1f})"
                    ),
                    notification_type="pacing_behind",
                    link=url_for("achievements.enter_achievement", kpi_component_id=kpi.id),
                )
                db.session.add(notification)
                notifications_created += 1

    return notifications_created


def run_daily_checks():
    """Run all daily checks - call this on each request or via scheduler."""
    from flask import current_app

    # Check and create cycle
    cycle = check_and_create_cycle()

    # Only run pacing checks if cycle is active and not locked
    if not cycle.is_active or cycle.is_locked:
        return

    # Get all active non-admin users
    users = User.query.filter(
        User.role.in_(["rsm", "asm", "mo", "so_spo"]),
        User.is_active == True
    ).all()

    total_notifications = 0
    for user in users:
        total_notifications += check_pacing_for_user(user, cycle)

    if total_notifications > 0:
        db.session.commit()


def get_user_notifications(user_id, unread_only=False):
    """Get notifications for a user."""
    query = Notification.query.filter_by(user_id=user_id)
    if unread_only:
        query = query.filter_by(is_read=False)
    return query.order_by(Notification.created_at.desc()).limit(20).all()


def get_unread_count(user_id):
    """Get count of unread notifications for a user."""
    return Notification.query.filter_by(user_id=user_id, is_read=False).count()


def mark_notification_read(notification_id, user_id):
    """Mark a notification as read."""
    notification = db.session.get(Notification, notification_id)
    if notification and notification.user_id == user_id:
        notification.is_read = True
        db.session.commit()
        return True
    return False


def mark_all_read(user_id):
    """Mark all notifications for a user as read."""
    Notification.query.filter_by(user_id=user_id, is_read=False).update({"is_read": True})
    db.session.commit()
