import os

basedir = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "kpi-dev-secret-key-change-in-production")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///" + os.path.join(basedir, "instance", "kpi.db")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Self-edit window for achievements (in hours)
    SELF_EDIT_WINDOW_HOURS = int(os.environ.get("SELF_EDIT_WINDOW_HOURS", "24"))

    # Cycle lock: lock previous cycle N days into new month
    CYCLE_LOCK_DELAY_DAYS = int(os.environ.get("CYCLE_LOCK_DELAY_DAYS", "1"))

    # Role hierarchy: role -> expected parent role
    ROLE_HIERARCHY = {
        "rsm": None,
        "asm": "rsm",
        "mo": "asm",
        "so_spo": "mo",
    }

    ROLE_DISPLAY = {
        "admin": "Admin",
        "rsm": "Regional Sales Manager",
        "asm": "Area Sales Manager",
        "mo": "Marketing Officer",
        "so_spo": "Sales Officer / TSO",
    }

    ROLES = ["admin", "rsm", "asm", "mo", "so_spo"]

    # Geographic hierarchy requirements per role
    # RSM = Region, ASM = Region + Area, MO = Region + Area + SubArea, SO/SPO = Region + Area + SubArea + Territory
    GEOGRAPHIC_REQUIREMENTS = {
        "rsm": ["region"],
        "asm": ["region", "area"],
        "mo": ["region", "area", "sub_area"],
        "so_spo": ["region", "area", "sub_area", "territory"],
    }

    @classmethod
    def validate_geographic_assignment(cls, role, region_id, area_id, sub_area_id, territory_id):
        """Validate geographic assignment based on role. Returns list of error messages."""
        errors = []
        required = cls.GEOGRAPHIC_REQUIREMENTS.get(role, [])

        if "region" in required and not region_id:
            errors.append(f"{cls.ROLE_DISPLAY.get(role, role)} must be assigned to a Region.")
        if "area" in required and not area_id:
            errors.append(f"{cls.ROLE_DISPLAY.get(role, role)} must be assigned to an Area.")
        if "sub_area" in required and not sub_area_id:
            errors.append(f"{cls.ROLE_DISPLAY.get(role, role)} must be assigned to a Sub-Area.")
        if "territory" in required and not territory_id:
            errors.append(f"{cls.ROLE_DISPLAY.get(role, role)} must be assigned to a Territory.")

        # Validate hierarchy consistency (child must be within parent)
        if area_id and not region_id:
            errors.append("Area selected without Region. Please select a Region first.")
        if sub_area_id and not area_id:
            errors.append("Sub-Area selected without Area. Please select an Area first.")
        if territory_id and not sub_area_id:
            errors.append("Territory selected without Sub-Area. Please select a Sub-Area first.")

        return errors
