from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.admin import bp
from app.models import User, Region, Area, SubArea, Territory
from app.auth.routes import role_required
from config import Config


@bp.route("/")
@login_required
@role_required("admin")
def dashboard():
    users = User.query.filter(User.role != "admin").order_by(User.role, User.name).all()
    return render_template("admin/dashboard.html", users=users)


@bp.route("/users/create", methods=["GET", "POST"])
@login_required
@role_required("admin")
def create_user():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        name = request.form.get("name", "").strip()
        role = request.form.get("role", "")
        parent_id = request.form.get("parent_id", "")
        region_id = request.form.get("region_id", "")
        area_id = request.form.get("area_id", "")
        sub_area_id = request.form.get("sub_area_id", "")
        territory_id = request.form.get("territory_id", "")
        password = request.form.get("password", "")

        # Validation
        if not username or not name or not role or not password:
            flash("All fields are required.", "danger")
            return redirect(url_for("admin.create_user"))

        if role not in Config.ROLES or role == "admin":
            flash("Invalid role.", "danger")
            return redirect(url_for("admin.create_user"))

        if User.query.filter_by(username=username).first():
            flash("Username already exists.", "danger")
            return redirect(url_for("admin.create_user"))

        # Validate parent role
        expected_parent_role = Config.ROLE_HIERARCHY.get(role)
        if expected_parent_role is not None:
            if not parent_id:
                flash(f"A {Config.ROLE_DISPLAY.get(role, role)} must have a parent.", "danger")
                return redirect(url_for("admin.create_user"))
            parent = db.session.get(User, int(parent_id))
            if not parent or parent.role != expected_parent_role:
                flash(
                    f"Parent must be a {Config.ROLE_DISPLAY.get(expected_parent_role, expected_parent_role)}.",
                    "danger",
                )
                return redirect(url_for("admin.create_user"))
        else:
            parent_id = None

        # Validate geographic assignment based on role
        geo_errors = Config.validate_geographic_assignment(role, region_id, area_id, sub_area_id, territory_id)
        if geo_errors:
            for err in geo_errors:
                flash(err, "danger")
            return redirect(url_for("admin.create_user"))

        user = User(
            name=name,
            username=username,
            role=role,
            parent_id=int(parent_id) if parent_id else None,
            region_id=int(region_id) if region_id else None,
            area_id=int(area_id) if area_id else None,
            sub_area_id=int(sub_area_id) if sub_area_id else None,
            territory_id=int(territory_id) if territory_id else None,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        flash(f"User '{user.username}' created successfully.", "success")
        return redirect(url_for("admin.dashboard"))

    # GET: fetch potential parents and geographic data
    role = request.args.get("role", "")
    parents_list = []
    if role in Config.ROLE_HIERARCHY:
        expected_parent = Config.ROLE_HIERARCHY[role]
        if expected_parent:
            parents_list = User.query.filter_by(role=expected_parent, is_active=True).all()

    # Convert to JSON-serializable lists
    parents = [{"id": p.id, "name": p.name} for p in parents_list]

    regions_list = Region.query.filter_by(is_active=True).order_by(Region.name).all()
    regions = [{"id": r.id, "name": r.name} for r in regions_list]

    return render_template(
        "admin/create_user.html",
        parents=parents,
        selected_role=role,
        regions=regions,
    )


@bp.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("admin")
def edit_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("admin.dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        role = request.form.get("role", "")
        parent_id = request.form.get("parent_id", "")
        region_id = request.form.get("region_id", "")
        area_id = request.form.get("area_id", "")
        sub_area_id = request.form.get("sub_area_id", "")
        territory_id = request.form.get("territory_id", "")
        is_active = request.form.get("is_active") == "on"
        password = request.form.get("password", "").strip()

        if not name or not role:
            flash("Name and role are required.", "danger")
            return redirect(url_for("admin.edit_user", user_id=user_id))

        if role not in Config.ROLES or role == "admin":
            flash("Invalid role.", "danger")
            return redirect(url_for("admin.edit_user", user_id=user_id))

        # Validate parent role
        expected_parent_role = Config.ROLE_HIERARCHY.get(role)
        if expected_parent_role is not None:
            if not parent_id:
                flash(f"A {Config.ROLE_DISPLAY.get(role, role)} must have a parent.", "danger")
                return redirect(url_for("admin.edit_user", user_id=user_id))
            parent = db.session.get(User, int(parent_id))
            if not parent or parent.role != expected_parent_role:
                flash(
                    f"Parent must be a {Config.ROLE_DISPLAY.get(expected_parent_role, expected_parent_role)}.",
                    "danger",
                )
                return redirect(url_for("admin.edit_user", user_id=user_id))
            user.parent_id = int(parent_id)
        else:
            user.parent_id = None

        # Validate geographic assignment based on role
        geo_errors = Config.validate_geographic_assignment(role, region_id, area_id, sub_area_id, territory_id)
        if geo_errors:
            for err in geo_errors:
                flash(err, "danger")
            return redirect(url_for("admin.edit_user", user_id=user_id))

        user.name = name
        user.role = role
        user.region_id = int(region_id) if region_id else None
        user.area_id = int(area_id) if area_id else None
        user.sub_area_id = int(sub_area_id) if sub_area_id else None
        user.territory_id = int(territory_id) if territory_id else None
        user.is_active = is_active

        if password:
            user.set_password(password)

        db.session.commit()
        flash(f"User '{user.username}' updated successfully.", "success")
        return redirect(url_for("admin.dashboard"))

    # GET: fetch potential parents by role (exclude self)
    role = user.role
    parents_list = []
    if role in Config.ROLE_HIERARCHY:
        expected_parent = Config.ROLE_HIERARCHY[role]
        if expected_parent:
            parents_list = (
                User.query.filter_by(role=expected_parent, is_active=True)
                .filter(User.id != user_id)
                .all()
            )

    # Convert to JSON-serializable lists
    parents = [{"id": p.id, "name": p.name} for p in parents_list]

    regions_list = Region.query.filter_by(is_active=True).order_by(Region.name).all()
    areas_list = Area.query.filter_by(is_active=True).order_by(Area.name).all()
    sub_areas_list = SubArea.query.filter_by(is_active=True).order_by(SubArea.name).all()
    territories_list = Territory.query.filter_by(is_active=True).order_by(Territory.name).all()

    regions = [{"id": r.id, "name": r.name} for r in regions_list]
    areas = [{"id": a.id, "name": a.name, "region_id": a.region_id} for a in areas_list]
    sub_areas = [{"id": s.id, "name": s.name, "area_id": s.area_id} for s in sub_areas_list]
    territories = [{"id": t.id, "name": t.name, "sub_area_id": t.sub_area_id} for t in territories_list]

    return render_template(
        "admin/edit_user.html",
        user=user,
        parents=parents,
        regions=regions,
        areas=areas,
        sub_areas=sub_areas,
        territories=territories,
    )


@bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@login_required
@role_required("admin")
def toggle_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("admin.dashboard"))

    user.is_active = not user.is_active
    db.session.commit()

    status = "activated" if user.is_active else "deactivated"
    flash(f"User '{user.username}' {status}.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.route("/api/parents/<role>")
@login_required
@role_required("admin")
def get_parents(role):
    """API endpoint to fetch potential parents for a given role."""
    expected_parent = Config.ROLE_HIERARCHY.get(role)
    if not expected_parent:
        return jsonify([])
    parents = User.query.filter_by(role=expected_parent, is_active=True).all()
    return jsonify([{"id": p.id, "name": p.name} for p in parents])


@bp.route("/api/areas/<int:region_id>")
@login_required
@role_required("admin")
def get_areas(region_id):
    """API endpoint to fetch areas for a given region."""
    areas = Area.query.filter_by(region_id=region_id, is_active=True).all()
    return jsonify([{"id": a.id, "name": a.name} for a in areas])


@bp.route("/api/sub-areas/<int:area_id>")
@login_required
@role_required("admin")
def get_sub_areas(area_id):
    """API endpoint to fetch sub-areas for a given area."""
    sub_areas = SubArea.query.filter_by(area_id=area_id, is_active=True).all()
    return jsonify([{"id": s.id, "name": s.name} for s in sub_areas])


@bp.route("/api/territories/<int:sub_area_id>")
@login_required
@role_required("admin")
def get_territories(sub_area_id):
    """API endpoint to fetch territories for a given sub-area."""
    territories = Territory.query.filter_by(sub_area_id=sub_area_id, is_active=True).all()
    return jsonify([{"id": t.id, "name": t.name} for t in territories])


# Geographic Hierarchy Management Routes
@bp.route("/geographic")
@login_required
@role_required("admin")
def geographic_management():
    regions = Region.query.order_by(Region.name).all()
    areas = Area.query.order_by(Area.name).all()
    sub_areas = SubArea.query.order_by(SubArea.name).all()
    territories = Territory.query.order_by(Territory.name).all()
    return render_template(
        "admin/geographic.html",
        regions=regions,
        areas=areas,
        sub_areas=sub_areas,
        territories=territories,
    )


@bp.route("/geographic/region/create", methods=["POST"])
@login_required
@role_required("admin")
def create_region():
    name = request.form.get("name", "").strip()
    if not name:
        flash("Region name is required.", "danger")
        return redirect(url_for("admin.geographic_management"))

    if Region.query.filter_by(name=name).first():
        flash("Region already exists.", "danger")
        return redirect(url_for("admin.geographic_management"))

    region = Region(name=name)
    db.session.add(region)
    db.session.commit()
    flash(f"Region '{name}' created.", "success")
    return redirect(url_for("admin.geographic_management"))


@bp.route("/geographic/area/create", methods=["POST"])
@login_required
@role_required("admin")
def create_area():
    name = request.form.get("name", "").strip()
    region_id = request.form.get("region_id", "")
    if not name or not region_id:
        flash("Area name and region are required.", "danger")
        return redirect(url_for("admin.geographic_management"))

    area = Area(name=name, region_id=int(region_id))
    db.session.add(area)
    db.session.commit()
    flash(f"Area '{name}' created.", "success")
    return redirect(url_for("admin.geographic_management"))


@bp.route("/geographic/sub-area/create", methods=["POST"])
@login_required
@role_required("admin")
def create_sub_area():
    name = request.form.get("name", "").strip()
    area_id = request.form.get("area_id", "")
    if not name or not area_id:
        flash("Sub-Area name and area are required.", "danger")
        return redirect(url_for("admin.geographic_management"))

    sub_area = SubArea(name=name, area_id=int(area_id))
    db.session.add(sub_area)
    db.session.commit()
    flash(f"Sub-Area '{name}' created.", "success")
    return redirect(url_for("admin.geographic_management"))


@bp.route("/geographic/territory/create", methods=["POST"])
@login_required
@role_required("admin")
def create_territory():
    name = request.form.get("name", "").strip()
    sub_area_id = request.form.get("sub_area_id", "")
    if not name or not sub_area_id:
        flash("Territory name and sub-area are required.", "danger")
        return redirect(url_for("admin.geographic_management"))

    territory = Territory(name=name, sub_area_id=int(sub_area_id))
    db.session.add(territory)
    db.session.commit()
    flash(f"Territory '{name}' created.", "success")
    return redirect(url_for("admin.geographic_management"))


# --- Edit Routes ---

@bp.route("/geographic/region/<int:region_id>/edit", methods=["POST"])
@login_required
@role_required("admin")
def edit_region(region_id):
    region = db.session.get(Region, region_id)
    if not region:
        flash("Region not found.", "danger")
        return redirect(url_for("admin.geographic_management"))

    name = request.form.get("name", "").strip()
    if not name:
        flash("Region name is required.", "danger")
        return redirect(url_for("admin.geographic_management"))

    existing = Region.query.filter(Region.name == name, Region.id != region_id).first()
    if existing:
        flash("Region with this name already exists.", "danger")
        return redirect(url_for("admin.geographic_management"))

    region.name = name
    db.session.commit()
    flash(f"Region updated to '{name}'.", "success")
    return redirect(url_for("admin.geographic_management"))


@bp.route("/geographic/area/<int:area_id>/edit", methods=["POST"])
@login_required
@role_required("admin")
def edit_area(area_id):
    area = db.session.get(Area, area_id)
    if not area:
        flash("Area not found.", "danger")
        return redirect(url_for("admin.geographic_management"))

    name = request.form.get("name", "").strip()
    region_id = request.form.get("region_id", "")
    if not name or not region_id:
        flash("Area name and region are required.", "danger")
        return redirect(url_for("admin.geographic_management"))

    area.name = name
    area.region_id = int(region_id)
    db.session.commit()
    flash(f"Area updated to '{name}'.", "success")
    return redirect(url_for("admin.geographic_management"))


@bp.route("/geographic/sub-area/<int:sub_area_id>/edit", methods=["POST"])
@login_required
@role_required("admin")
def edit_sub_area(sub_area_id):
    sub_area = db.session.get(SubArea, sub_area_id)
    if not sub_area:
        flash("Sub-Area not found.", "danger")
        return redirect(url_for("admin.geographic_management"))

    name = request.form.get("name", "").strip()
    area_id = request.form.get("area_id", "")
    if not name or not area_id:
        flash("Sub-Area name and area are required.", "danger")
        return redirect(url_for("admin.geographic_management"))

    sub_area.name = name
    sub_area.area_id = int(area_id)
    db.session.commit()
    flash(f"Sub-Area updated to '{name}'.", "success")
    return redirect(url_for("admin.geographic_management"))


@bp.route("/geographic/territory/<int:territory_id>/edit", methods=["POST"])
@login_required
@role_required("admin")
def edit_territory(territory_id):
    territory = db.session.get(Territory, territory_id)
    if not territory:
        flash("Territory not found.", "danger")
        return redirect(url_for("admin.geographic_management"))

    name = request.form.get("name", "").strip()
    sub_area_id = request.form.get("sub_area_id", "")
    if not name or not sub_area_id:
        flash("Territory name and sub-area are required.", "danger")
        return redirect(url_for("admin.geographic_management"))

    territory.name = name
    territory.sub_area_id = int(sub_area_id)
    db.session.commit()
    flash(f"Territory updated to '{name}'.", "success")
    return redirect(url_for("admin.geographic_management"))


# --- Delete Routes (with child-check) ---

@bp.route("/geographic/region/<int:region_id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_region(region_id):
    region = db.session.get(Region, region_id)
    if not region:
        flash("Region not found.", "danger")
        return redirect(url_for("admin.geographic_management"))

    if region.areas.count() > 0:
        flash(f"Cannot delete '{region.name}' — it has {region.areas.count()} area(s) linked. Remove them first.", "danger")
        return redirect(url_for("admin.geographic_management"))

    name = region.name
    db.session.delete(region)
    db.session.commit()
    flash(f"Region '{name}' deleted.", "success")
    return redirect(url_for("admin.geographic_management"))


@bp.route("/geographic/area/<int:area_id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_area(area_id):
    area = db.session.get(Area, area_id)
    if not area:
        flash("Area not found.", "danger")
        return redirect(url_for("admin.geographic_management"))

    if area.sub_areas.count() > 0:
        flash(f"Cannot delete '{area.name}' — it has {area.sub_areas.count()} sub-area(s) linked. Remove them first.", "danger")
        return redirect(url_for("admin.geographic_management"))

    name = area.name
    db.session.delete(area)
    db.session.commit()
    flash(f"Area '{name}' deleted.", "success")
    return redirect(url_for("admin.geographic_management"))


@bp.route("/geographic/sub-area/<int:sub_area_id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_sub_area(sub_area_id):
    sub_area = db.session.get(SubArea, sub_area_id)
    if not sub_area:
        flash("Sub-Area not found.", "danger")
        return redirect(url_for("admin.geographic_management"))

    if sub_area.territories.count() > 0:
        flash(f"Cannot delete '{sub_area.name}' — it has {sub_area.territories.count()} territory(ies) linked. Remove them first.", "danger")
        return redirect(url_for("admin.geographic_management"))

    name = sub_area.name
    db.session.delete(sub_area)
    db.session.commit()
    flash(f"Sub-Area '{name}' deleted.", "success")
    return redirect(url_for("admin.geographic_management"))


@bp.route("/geographic/territory/<int:territory_id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_territory(territory_id):
    territory = db.session.get(Territory, territory_id)
    if not territory:
        flash("Territory not found.", "danger")
        return redirect(url_for("admin.geographic_management"))

    name = territory.name
    db.session.delete(territory)
    db.session.commit()
    flash(f"Territory '{name}' deleted.", "success")
    return redirect(url_for("admin.geographic_management"))


# ==================== ADDRESS GEO APIs ====================


@bp.route("/api/districts/<int:division_id>")
@login_required
@role_required("admin")
def get_districts(division_id):
    """API endpoint to fetch districts for a given division."""
    from app.models import District
    districts = District.query.filter_by(division_id=division_id, is_active=True).all()
    return jsonify([{"id": d.id, "name": d.name} for d in districts])


@bp.route("/api/upazilas/<int:district_id>")
@login_required
@role_required("admin")
def get_upazilas(district_id):
    """API endpoint to fetch upazilas for a given district."""
    from app.models import Upazila
    upazilas = Upazila.query.filter_by(district_id=district_id, is_active=True).all()
    return jsonify([{"id": u.id, "name": u.name} for u in upazilas])


@bp.route("/api/unions/<int:upazila_id>")
@login_required
@role_required("admin")
def get_unions(upazila_id):
    """API endpoint to fetch unions for a given upazila."""
    from app.models import Union
    unions = Union.query.filter_by(upazila_id=upazila_id, is_active=True).all()
    return jsonify([{"id": u.id, "name": u.name} for u in unions])


@bp.route("/api/villages/<int:union_id>")
@login_required
@role_required("admin")
def get_villages(union_id):
    """API endpoint to fetch villages for a given union."""
    from app.models import Village
    villages = Village.query.filter_by(union_id=union_id, is_active=True).all()
    return jsonify([{"id": v.id, "name": v.name} for v in villages])
