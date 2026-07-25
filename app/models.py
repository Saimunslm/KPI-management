from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db, login_manager
import json


class Region(db.Model):
    __tablename__ = "regions"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    areas = db.relationship("Area", backref="region", lazy="dynamic")

    def __repr__(self):
        return f"<Region {self.name}>"


class Area(db.Model):
    __tablename__ = "areas"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    region_id = db.Column(db.Integer, db.ForeignKey("regions.id"), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    sub_areas = db.relationship("SubArea", backref="area", lazy="dynamic")

    def __repr__(self):
        return f"<Area {self.name}>"


class SubArea(db.Model):
    __tablename__ = "sub_areas"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    area_id = db.Column(db.Integer, db.ForeignKey("areas.id"), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    territories = db.relationship("Territory", backref="sub_area", lazy="dynamic")

    def __repr__(self):
        return f"<SubArea {self.name}>"


class Territory(db.Model):
    __tablename__ = "territories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    sub_area_id = db.Column(db.Integer, db.ForeignKey("sub_areas.id"), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    def __repr__(self):
        return f"<Territory {self.name}>"


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # admin, rsm, asm, mo, so_spo
    parent_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    region_id = db.Column(db.Integer, db.ForeignKey("regions.id"), nullable=True)
    area_id = db.Column(db.Integer, db.ForeignKey("areas.id"), nullable=True)
    sub_area_id = db.Column(db.Integer, db.ForeignKey("sub_areas.id"), nullable=True)
    territory_id = db.Column(db.Integer, db.ForeignKey("territories.id"), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    parent = db.relationship("User", remote_side=[id], backref="subordinates")
    region = db.relationship("Region", backref="users")
    area = db.relationship("Area", backref="users")
    sub_area = db.relationship("SubArea", backref="users")
    territory = db.relationship("Territory", backref="users")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def display_role(self):
        from config import Config
        return Config.ROLE_DISPLAY.get(self.role, self.role)

    @property
    def geographic_path(self):
        """Returns the full geographic path for the user."""
        parts = []
        if self.region:
            parts.append(self.region.name)
        if self.area:
            parts.append(self.area.name)
        if self.sub_area:
            parts.append(self.sub_area.name)
        if self.territory:
            parts.append(self.territory.name)
        return " > ".join(parts) if parts else "—"

    @property
    def is_rsm(self):
        return self.role == "rsm"

    @property
    def is_asm(self):
        return self.role == "asm"

    @property
    def is_mo(self):
        return self.role == "mo"

    @property
    def is_so_spo(self):
        return self.role == "so_spo"

    @property
    def is_admin(self):
        return self.role == "admin"

    def __repr__(self):
        return f"<User {self.username} ({self.role})>"


class TargetCycle(db.Model):
    __tablename__ = "target_cycles"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(60), nullable=False)  # e.g., "July 2026"
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    is_locked = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    targets = db.relationship("Target", backref="cycle", lazy="dynamic")
    achievements = db.relationship("Achievement", backref="cycle", lazy="dynamic")

    def __repr__(self):
        return f"<TargetCycle {self.name}>"

    @staticmethod
    def get_or_create_current():
        """Get the current active cycle or create one if it doesn't exist."""
        from calendar import monthrange
        from datetime import date

        today = date.today()
        current_name = today.strftime("%B %Y")

        cycle = TargetCycle.query.filter_by(name=current_name).first()
        if cycle:
            return cycle

        # Create new cycle for current month
        last_day = monthrange(today.year, today.month)[1]
        cycle = TargetCycle(
            name=current_name,
            start_date=date(today.year, today.month, 1),
            end_date=date(today.year, today.month, last_day),
            is_active=True,
            is_locked=False,
        )
        db.session.add(cycle)

        # Lock previous cycle(s)
        previous_cycles = TargetCycle.query.filter(
            TargetCycle.is_locked == False,
            TargetCycle.end_date < date(today.year, today.month, 1)
        ).all()
        for prev in previous_cycles:
            prev.is_locked = True

        db.session.commit()
        return cycle


class KPIComponent(db.Model):
    __tablename__ = "kpi_components"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # rsm, asm, mo, so_spo
    weight = db.Column(db.Integer, nullable=False)  # out of 100
    assignment_method = db.Column(db.String(20), nullable=False)  # cascade, admin_direct, boss_mark
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    targets = db.relationship("Target", backref="kpi_component", lazy="dynamic")
    achievements = db.relationship("Achievement", backref="kpi_component", lazy="dynamic")

    def __repr__(self):
        return f"<KPIComponent {self.name} ({self.role})>"


class Target(db.Model):
    __tablename__ = "targets"

    id = db.Column(db.Integer, primary_key=True)
    cycle_id = db.Column(db.Integer, db.ForeignKey("target_cycles.id"), nullable=False)
    kpi_component_id = db.Column(db.Integer, db.ForeignKey("kpi_components.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    assigned_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    parent_target_id = db.Column(db.Integer, db.ForeignKey("targets.id"), nullable=True)
    target_value = db.Column(db.Float, nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    assigner = db.relationship("User", foreign_keys=[assigned_by])
    parent_target = db.relationship("Target", remote_side=[id], backref="child_targets")
    user = db.relationship("User", foreign_keys=[user_id])

    def __repr__(self):
        return f"<Target {self.kpi_component.name}: {self.target_value}>"


class Achievement(db.Model):
    __tablename__ = "achievements"

    id = db.Column(db.Integer, primary_key=True)
    target_id = db.Column(db.Integer, db.ForeignKey("targets.id"), nullable=True)  # null for boss_mark
    cycle_id = db.Column(db.Integer, db.ForeignKey("target_cycles.id"), nullable=False)
    kpi_component_id = db.Column(db.Integer, db.ForeignKey("kpi_components.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    achieved_value = db.Column(db.Float, nullable=False)
    entered_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    target = db.relationship("Target", backref="achievements")
    entered_by_user = db.relationship("User", foreign_keys=[entered_by])
    user = db.relationship("User", foreign_keys=[user_id])

    @property
    def can_self_edit(self):
        """Check if the achievement is within the self-edit window."""
        from datetime import datetime, timezone, timedelta
        from config import Config
        window_hours = Config.SELF_EDIT_WINDOW_HOURS
        now = datetime.now(timezone.utc)
        created = self.created_at.replace(tzinfo=timezone.utc) if self.created_at.tzinfo is None else self.created_at
        return (now - created) < timedelta(hours=window_hours)

    def __repr__(self):
        return f"<Achievement {self.kpi_component.name}: {self.achieved_value}>"


class AchievementAuditLog(db.Model):
    __tablename__ = "achievement_audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    achievement_id = db.Column(db.Integer, db.ForeignKey("achievements.id"), nullable=False)
    old_value = db.Column(db.Float, nullable=False)
    new_value = db.Column(db.Float, nullable=False)
    changed_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    reason = db.Column(db.String(500), nullable=True)
    change_type = db.Column(db.String(20), nullable=False)  # self_edit, boss_approved, admin_override
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    achievement = db.relationship("Achievement", backref="audit_logs")
    changed_by_user = db.relationship("User", foreign_keys=[changed_by])

    def __repr__(self):
        return f"<AuditLog {self.old_value} -> {self.new_value}>"


class CorrectionRequest(db.Model):
    __tablename__ = "correction_requests"

    id = db.Column(db.Integer, primary_key=True)
    achievement_id = db.Column(db.Integer, db.ForeignKey("achievements.id"), nullable=False)
    requested_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    old_value = db.Column(db.Float, nullable=False)
    new_value = db.Column(db.Float, nullable=False)
    reason = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")  # pending, approved, rejected
    reviewed_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    achievement = db.relationship("Achievement", backref="correction_requests")
    requested_by_user = db.relationship("User", foreign_keys=[requested_by])
    reviewed_by_user = db.relationship("User", foreign_keys=[reviewed_by])

    def __repr__(self):
        return f"<CorrectionRequest {self.status}: {self.old_value} -> {self.new_value}>"


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    message = db.Column(db.String(500), nullable=False)
    notification_type = db.Column(db.String(30), nullable=False)  # pacing_behind, pending_target, correction_approved, correction_rejected
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    link = db.Column(db.String(200), nullable=True)  # optional link to relevant page
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    user = db.relationship("User", backref="notifications")

    def __repr__(self):
        return f"<Notification {self.notification_type}: {self.message[:30]}>"

    @property
    def icon(self):
        icons = {
            "pacing_behind": "clock",
            "pending_target": "alert",
            "correction_approved": "check",
            "correction_rejected": "x",
        }
        return icons.get(self.notification_type, "bell")


# ==================== ADDRESS GEO (Physical Address Hierarchy) ====================


class Division(db.Model):
    __tablename__ = "divisions"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    districts = db.relationship("District", backref="division", lazy="dynamic")

    def __repr__(self):
        return f"<Division {self.name}>"


class District(db.Model):
    __tablename__ = "districts"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    division_id = db.Column(db.Integer, db.ForeignKey("divisions.id"), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    upazilas = db.relationship("Upazila", backref="district", lazy="dynamic")

    def __repr__(self):
        return f"<District {self.name}>"


class Upazila(db.Model):
    __tablename__ = "upazilas"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    district_id = db.Column(db.Integer, db.ForeignKey("districts.id"), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    unions = db.relationship("Union", backref="upazila", lazy="dynamic")

    def __repr__(self):
        return f"<Upazila {self.name}>"


class Union(db.Model):
    __tablename__ = "unions"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    upazila_id = db.Column(db.Integer, db.ForeignKey("upazilas.id"), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    villages = db.relationship("Village", backref="union", lazy="dynamic")

    def __repr__(self):
        return f"<Union {self.name}>"


class Village(db.Model):
    __tablename__ = "villages"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    union_id = db.Column(db.Integer, db.ForeignKey("unions.id"), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    def __repr__(self):
        return f"<Village {self.name}>"


# ==================== CONTACT & VISIT LOG ====================


class Contact(db.Model):
    __tablename__ = "contacts"

    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(20), nullable=False)  # farmer, retailer, agri_officer
    name = db.Column(db.String(200), nullable=False)
    mobile = db.Column(db.String(20), nullable=False, index=True)
    designation = db.Column(db.String(120), nullable=True)  # for agri_officer
    division_id = db.Column(db.Integer, db.ForeignKey("divisions.id"), nullable=True)
    district_id = db.Column(db.Integer, db.ForeignKey("districts.id"), nullable=True)
    upazila_id = db.Column(db.Integer, db.ForeignKey("upazilas.id"), nullable=True)
    union_name = db.Column(db.String(120), nullable=True)  # free text
    village = db.Column(db.String(120), nullable=True)  # free text
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    visits = db.relationship("VisitLog", backref="contact", lazy="dynamic")
    creator = db.relationship("User", foreign_keys=[created_by])
    division = db.relationship("Division", backref="contacts")
    district = db.relationship("District", backref="contacts")
    upazila = db.relationship("Upazila", backref="contacts")

    __table_args__ = (
        db.UniqueConstraint("type", "mobile", name="uq_contact_type_mobile"),
    )

    def __repr__(self):
        return f"<Contact {self.type}: {self.name} ({self.mobile})>"

    @property
    def address_path(self):
        parts = []
        if self.division:
            parts.append(self.division.name)
        if self.district:
            parts.append(self.district.name)
        if self.upazila:
            parts.append(self.upazila.name)
        if self.union_name:
            parts.append(self.union_name)
        if self.village:
            parts.append(self.village)
        return " > ".join(parts) if parts else "—"


class VisitLog(db.Model):
    __tablename__ = "visit_logs"

    id = db.Column(db.Integer, primary_key=True)
    contact_id = db.Column(db.Integer, db.ForeignKey("contacts.id"), nullable=True)
    kpi_component_id = db.Column(db.Integer, db.ForeignKey("kpi_components.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    cycle_id = db.Column(db.Integer, db.ForeignKey("target_cycles.id"), nullable=False)
    visit_type = db.Column(db.String(10), nullable=False)  # new, revisit
    visit_date = db.Column(db.Date, nullable=False)
    extra_data = db.Column(db.Text, nullable=True)  # JSON for form-specific fields
    photo_path = db.Column(db.String(500), nullable=True)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    kpi_component = db.relationship("KPIComponent", backref="visit_logs")
    user = db.relationship("User", foreign_keys=[user_id], backref="visit_logs")
    cycle = db.relationship("TargetCycle", backref="visit_logs")

    __table_args__ = (
        db.UniqueConstraint("contact_id", "visit_date", name="uq_visit_contact_date"),
    )

    def __repr__(self):
        return f"<VisitLog {self.visit_type}: {self.kpi_component.name} on {self.visit_date}>"

    @property
    def extra(self):
        """Parse extra_data JSON."""
        if self.extra_data:
            try:
                return json.loads(self.extra_data)
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}

    @extra.setter
    def extra(self, value):
        """Set extra_data as JSON."""
        self.extra_data = json.dumps(value) if value else None


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))
