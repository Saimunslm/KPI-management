"""Notification routes and API."""

from flask import Blueprint, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
from app.reminders import (
    get_user_notifications, get_unread_count,
    mark_notification_read, mark_all_read
)

bp = Blueprint("notifications", __name__)


@bp.route("/api/notifications")
@login_required
def api_notifications():
    """API to get user notifications."""
    notifications = get_user_notifications(current_user.id)
    return jsonify([
        {
            "id": n.id,
            "message": n.message,
            "type": n.notification_type,
            "is_read": n.is_read,
            "link": n.link,
            "created_at": n.created_at.isoformat(),
        }
        for n in notifications
    ])


@bp.route("/api/notifications/unread-count")
@login_required
def api_unread_count():
    """API to get unread notification count."""
    count = get_unread_count(current_user.id)
    return jsonify({"count": count})


@bp.route("/api/notifications/<int:notification_id>/read", methods=["POST"])
@login_required
def api_mark_read(notification_id):
    """API to mark a notification as read."""
    success = mark_notification_read(notification_id, current_user.id)
    return jsonify({"success": success})


@bp.route("/api/notifications/read-all", methods=["POST"])
@login_required
def api_mark_all_read():
    """API to mark all notifications as read."""
    mark_all_read(current_user.id)
    return jsonify({"success": True})


@bp.route("/notifications")
@login_required
def view_notifications():
    """View all notifications."""
    notifications = get_user_notifications(current_user.id)
    return redirect(url_for("auth.dashboard"))
