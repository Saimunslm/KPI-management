"""Seed the database with initial admin user, sample geographic data, and KPI components."""

from app import create_app, db
from app.models import User, Region, Area, SubArea, Territory, KPIComponent


def seed_admin():
    app = create_app()
    with app.app_context():
        if User.query.filter_by(username="admin").first():
            print("Admin user already exists. Skipping.")
            return

        admin = User(
            name="Administrator",
            username="admin",
            role="admin",
            is_active=True,
        )
        admin.set_password("admin123")
        db.session.add(admin)
        db.session.commit()
        print("Admin user created successfully.")
        print("  Username: admin")
        print("  Password: admin123")


def seed_geographic():
    app = create_app()
    with app.app_context():
        if Region.query.first():
            print("Geographic data already exists. Skipping.")
            return

        # Create Regions
        regions_data = ["Dhaka Division", "Chittagong Division", "Rajshahi Division", "Khulna Division"]
        regions = {}
        for name in regions_data:
            region = Region(name=name)
            db.session.add(region)
            regions[name] = region
        db.session.flush()

        # Create Areas
        areas_data = {
            "Dhaka Division": ["Dhaka North", "Dhaka South", "Gazipur", "Narayanganj"],
            "Chittagong Division": ["Chittagong City", "Cox's Bazar", "Comilla"],
            "Rajshahi Division": ["Rajshahi City", "Bogura", "Pabna"],
            "Khulna Division": ["Khulna City", "Jessore", "Satkhira"],
        }
        areas = {}
        for region_name, area_names in areas_data.items():
            for area_name in area_names:
                area = Area(name=area_name, region_id=regions[region_name].id)
                db.session.add(area)
                areas[f"{region_name}>{area_name}"] = area
                areas[area_name] = area  # Also store by name for lookup
        db.session.flush()

        # Create Sub-Areas
        sub_areas_data = {
            "Dhaka North": ["Uttara", "Mirpur", "Gulshan"],
            "Dhaka South": ["Motijheel", "Dhanmondi", "Wari"],
            "Gazipur": ["Tongi", "Joydebpur"],
            "Narayanganj": ["Fatulla", "Sonargaon"],
            "Chittagong City": ["Agrabad", "Nasirabad"],
            "Cox's Bazar": ["Cox's Bazar Sadar", "Teknaf"],
            "Comilla": ["Comilla Sadar", "Chandina"],
            "Rajshahi City": ["Rajpara", "Boalia"],
            "Bogura": ["Bogura Sadar"],
            "Pabna": ["Pabna Sadar"],
            "Khulna City": ["Khulna Sadar"],
            "Jessore": ["Jessore Sadar"],
            "Satkhira": ["Satkhira Sadar"],
        }
        sub_areas = {}
        for area_name, sa_names in sub_areas_data.items():
            area = areas.get(area_name)
            if area:
                for sa_name in sa_names:
                    sa = SubArea(name=sa_name, area_id=area.id)
                    db.session.add(sa)
                    sub_areas[f"{area_name}>{sa_name}"] = sa
                    sub_areas[sa_name] = sa  # Also store by name for lookup
        db.session.flush()

        # Create Territories
        territories_data = {
            "Uttara": ["Sector 3-5", "Sector 10-12", "Sector 14-16"],
            "Mirpur": ["Mirpur 1", "Mirpur 10", "Mirpur 14"],
            "Gulshan": ["Gulshan 1", "Gulshan 2"],
            "Motijheel": ["Motijheel C/A", "Armanitola"],
            "Dhanmondi": ["Dhanmondi 27", "Shankar"],
            "Wari": ["Wari", "Kakrail"],
            "Tongi": ["Tongi Bazar", "Gazipur Chowrasta"],
            "Joydebpur": ["Joydebpur", "Chandra"],
            "Fatulla": ["Fatulla Bazar"],
            "Sonargaon": ["Sonargaon Bazar"],
            "Agrabad": ["Agrabad C/A", "Double Mooring"],
            "Nasirabad": ["Nasirabad H/E", "Chawk Bazar"],
            "Cox's Bazar Sadar": ["Cox's Bazar Bazar", "Inani"],
            "Teknaf": ["Teknaf Bazar", "Ukhiya"],
            "Comilla Sadar": ["Comilla Bazar", "Kandirpur"],
            "Chandina": ["Chandina Bazar"],
            "Rajpara": ["Rajpara Bazar"],
            "Boalia": ["Boalia Bazar"],
            "Bogura Sadar": ["Bogura Bazar"],
            "Pabna Sadar": ["Pabna Bazar"],
            "Khulna Sadar": ["Khulna Bazar"],
            "Jessore Sadar": ["Jessore Bazar"],
            "Satkhira Sadar": ["Satkhira Bazar"],
        }
        for sa_path, t_names in territories_data.items():
            sa = sub_areas.get(sa_path)
            if sa:
                for t_name in t_names:
                    territory = Territory(name=t_name, sub_area_id=sa.id)
                    db.session.add(territory)

        db.session.commit()
        print("Geographic data seeded successfully.")
        print("  Regions: 4")
        print("  Areas: 13")
        print("  Sub-Areas: ~20")
        print("  Territories: ~30")


def seed_kpi_components():
    app = create_app()
    with app.app_context():
        if KPIComponent.query.first():
            print("KPI components already exist. Skipping.")
            return

        components = [
            # SO/SPO (so_spo) — total 100
            KPIComponent(name="Sales Target Achievement", role="so_spo", weight=25, assignment_method="cascade"),
            KPIComponent(name="Collection Target Achievement", role="so_spo", weight=25, assignment_method="cascade"),
            KPIComponent(name="Dealer Visits (Compliance)", role="so_spo", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Farmer Visits (Direct Engagement)", role="so_spo", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Farmer Meetings (Group Activation)", role="so_spo", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Discipline", role="so_spo", weight=10, assignment_method="boss_mark"),
            KPIComponent(name="Merchandising Execution", role="so_spo", weight=10, assignment_method="admin_direct"),

            # MO — total 100
            KPIComponent(name="Sales Target Achievement", role="mo", weight=15, assignment_method="cascade"),
            KPIComponent(name="Collection Target Achievement", role="mo", weight=15, assignment_method="cascade"),
            KPIComponent(name="Dealer (Supervisory)", role="mo", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Potential Farmer Visits", role="mo", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Potential Farmer Meeting", role="mo", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Agriculture Office Visit", role="mo", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Free Sample Distribution", role="mo", weight=5, assignment_method="admin_direct"),
            KPIComponent(name="Product Demonstrations", role="mo", weight=5, assignment_method="admin_direct"),
            KPIComponent(name="General Farmer Visit", role="mo", weight=5, assignment_method="admin_direct"),
            KPIComponent(name="General Farmer Meeting", role="mo", weight=5, assignment_method="admin_direct"),
            KPIComponent(name="Discipline", role="mo", weight=5, assignment_method="boss_mark"),
            KPIComponent(name="Reporting", role="mo", weight=5, assignment_method="boss_mark"),

            # ASM — total 100
            KPIComponent(name="Sales Target Achievement", role="asm", weight=15, assignment_method="cascade"),
            KPIComponent(name="Collection Target Achievement", role="asm", weight=15, assignment_method="cascade"),
            KPIComponent(name="Surprise Field Audits", role="asm", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Dealer ST", role="asm", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Potential Farmer Visits", role="asm", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Potential Farmer Meeting", role="asm", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Agriculture Office Engagement", role="asm", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Discipline", role="asm", weight=10, assignment_method="boss_mark"),
            KPIComponent(name="Reporting", role="asm", weight=10, assignment_method="boss_mark"),

            # RSM — total 100 (identical to ASM)
            KPIComponent(name="Sales Target Achievement", role="rsm", weight=15, assignment_method="cascade"),
            KPIComponent(name="Collection Target Achievement", role="rsm", weight=15, assignment_method="cascade"),
            KPIComponent(name="Surprise Field Audits", role="rsm", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Dealer ST", role="rsm", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Potential Farmer Visits", role="rsm", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Potential Farmer Meeting", role="rsm", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Agriculture Office Engagement", role="rsm", weight=10, assignment_method="admin_direct"),
            KPIComponent(name="Discipline", role="rsm", weight=10, assignment_method="boss_mark"),
            KPIComponent(name="Reporting", role="rsm", weight=10, assignment_method="boss_mark"),
        ]

        db.session.add_all(components)
        db.session.commit()
        print("KPI components seeded successfully.")
        print("  SO/SPO: 7 components (100 pts)")
        print("  MO: 12 components (100 pts)")
        print("  ASM: 9 components (100 pts)")
        print("  RSM: 9 components (100 pts)")


def seed_test_users():
    """Seed test users for cascade hierarchy testing."""
    app = create_app()
    with app.app_context():
        if User.query.filter_by(username="rsm1").first():
            print("Test users already exist. Skipping.")
            return

        from app.models import Region, Area, SubArea, Territory

        # Get geographic data
        dhaka = Region.query.filter_by(name="Dhaka Division").first()
        dhaka_north = Area.query.filter_by(name="Dhaka North").first()
        uttara = SubArea.query.filter_by(name="Uttara").first()
        sector = Territory.query.filter_by(name="Sector 3-5").first()

        # Create RSM
        rsm1 = User(
            name="RSM Test User",
            username="rsm1",
            role="rsm",
            region_id=dhaka.id if dhaka else None,
            is_active=True,
        )
        rsm1.set_password("pass123")
        db.session.add(rsm1)
        db.session.flush()

        # Create ASM (reports to RSM)
        asm1 = User(
            name="ASM Test User",
            username="asm1",
            role="asm",
            parent_id=rsm1.id,
            region_id=dhaka.id if dhaka else None,
            area_id=dhaka_north.id if dhaka_north else None,
            is_active=True,
        )
        asm1.set_password("pass123")
        db.session.add(asm1)
        db.session.flush()

        # Create MO (reports to ASM)
        mo1 = User(
            name="MO Test User",
            username="mo1",
            role="mo",
            parent_id=asm1.id,
            region_id=dhaka.id if dhaka else None,
            area_id=dhaka_north.id if dhaka_north else None,
            sub_area_id=uttara.id if uttara else None,
            is_active=True,
        )
        mo1.set_password("pass123")
        db.session.add(mo1)
        db.session.flush()

        # Create SO/SPO (reports to MO)
        so1 = User(
            name="SO Test User",
            username="so1",
            role="so_spo",
            parent_id=mo1.id,
            region_id=dhaka.id if dhaka else None,
            area_id=dhaka_north.id if dhaka_north else None,
            sub_area_id=uttara.id if uttara else None,
            territory_id=sector.id if sector else None,
            is_active=True,
        )
        so1.set_password("pass123")
        db.session.add(so1)
        db.session.commit()

        print("Test users created successfully.")
        print("  rsm1 / pass123 (RSM)")
        print("  asm1 / pass123 (ASM -> rsm1)")
        print("  mo1 / pass123 (MO -> asm1)")
        print("  so1 / pass123 (SO/SPO -> mo1)")


if __name__ == "__main__":
    seed_admin()
    seed_geographic()
    seed_kpi_components()
    seed_test_users()
