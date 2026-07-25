# PROJECT_CONTEXT.md — KPI Management System

## Quick Summary

Sales & Collection KPI Management System for **Pheromone Industries Limited (PIL)** — called **AgroERP24**. Flask-based web app with role-based KPI scoring.

**Stack:** Flask 3.1.1 + SQLAlchemy (SQLite) + Alpine.js (CDN) + Tailwind CSS (CDN)

---

## Hierarchy (Fixed 5-Level)

```
Admin → RSM → ASM → MO → SO/SPO (TSO)
```

Each role has geographic requirements:
- **RSM:** Region
- **ASM:** Region + Area
- **MO:** Region + Area + Sub-Area
- **SO/SPO:** Region + Area + Sub-Area + Territory

---

## 3 KPI Assignment Methods

| Method | Description | Who enters achievement |
|--------|-------------|----------------------|
| **Cascade** | Sales & Collection targets flow down from Admin → RSM → ASM → MO → SO | SO enters, managers get auto-calculated rolled-up values |
| **Admin Direct** | Activity KPIs (visits, meetings etc.) set by Admin per user | Each user enters their own |
| **Boss Mark** | Discipline & Reporting — entered by direct boss | Boss enters marks for subordinate |

---

## 100-Point Scorecard

Each role has KPI components with weights summing to exactly 100. Score = sum of (achievement/target × weight) for each KPI, capped at weight.

---

## File Structure

```
KPI/
├── run.py                          # Entry point — creates app, runs Flask
├── config.py                       # Config class — roles, hierarchy, geo requirements
├── seed.py                         # Seeds admin, geo data, KPI components, test users
├── requirements.txt                # Dependencies
├── KPI_System_PRD.md               # Product Requirements Document
├── user_credentials.txt            # Test login credentials
├── instance/
│   └── kpi.db                      # SQLite database (auto-created)
└── app/
    ├── __init__.py                 # App factory, blueprint registration, before_request hook
    ├── models.py                   # All SQLAlchemy models
    ├── auth/
    │   ├── __init__.py
    │   └── routes.py               # Login/logout, role_required() decorator
    ├── admin/
    │   ├── __init__.py
    │   ├── routes.py               # User CRUD, geographic CRUD, API endpoints
    │   └── templates/admin/
    │       ├── dashboard.html       # User management table
    │       ├── create_user.html     # Create user form
    │       ├── edit_user.html       # Edit user form
    │       └── geographic.html      # Geographic hierarchy management (tabbed)
    ├── targets/
    │   ├── __init__.py
    │   ├── routes.py               # Target assignment, cascade distribution
    │   └── templates/targets/
    │       ├── my_targets.html      # My targets view
    │       ├── cascade_distribute.html  # Distribute to subordinates
    │       ├── admin_cascade.html   # Admin sets RSM cascade targets
    │       └── admin_direct.html    # Admin bulk-set activity targets
    ├── achievements/
    │   ├── __init__.py
    │   ├── routes.py               # Achievement entry, boss marks, corrections
    │   └── templates/achievements/
    │       ├── my_achievements.html     # All KPIs with status
    │       ├── enter_achievement.html   # Achievement entry form
    │       ├── boss_mark.html           # Boss mark entry
    │       ├── view_subordinate.html    # View subordinate achievements
    │       ├── correction_request.html  # Submit correction
    │       └── pending_corrections.html # Approve/reject corrections
    ├── kpi_config/
    │   ├── __init__.py
    │   ├── routes.py               # KPI component CRUD
    │   └── templates/kpi_config/
    │       ├── dashboard.html       # KPI config overview
    │       ├── components.html      # Components by role
    │       ├── create_component.html
    │       └── edit_component.html
    ├── dashboard/
    │   ├── __init__.py
    │   ├── routes.py               # Dashboard views, Excel/PDF export
    │   ├── score_calc.py           # Core scoring engine
    │   └── templates/dashboard/
    │       ├── my_dashboard.html    # Personal dashboard
    │       ├── team_dashboard.html  # Team rankings
    │       ├── drill_down.html      # Subordinate detail
    │       └── admin_overview.html  # Org-wide stats
    ├── reminders/
    │   ├── __init__.py             # Cycle automation, pacing checks, notifications
    │   └── routes.py               # Notification API endpoints
    └── templates/
        ├── base.html               # Base template (nav, notification bell, flash)
        └── auth/
            └── login.html          # Login page
```

---

## Key Files Detail

### `config.py`
- `ROLE_HIERARCHY = {"rsm": None, "asm": "rsm", "mo": "asm", "so_spo": "mo"}`
- `ROLES = ["admin", "rsm", "asm", "mo", "so_spo"]`
- `ROLE_DISPLAY = {"rsm": "Regional Sales Manager", "asm": "Area Sales Manager", "mo": "Marketing Officer", "so_spo": "Sales Officer"}`
- `GEOGRAPHIC_REQUIREMENTS` — dict mapping role → required geo levels
- `SELF_EDIT_WINDOW_HOURS = 24` — how long after entry a user can self-edit
- `CYCLE_LOCK_DELAY_DAYS = 1` — days into new month before locking previous cycle
- `validate_geographic_assignment()` — server-side geo validation

### `app/models.py` — All Models

| Model | Purpose | Key Fields |
|-------|---------|------------|
| `Region` | Geographic level 1 | id, name, is_active |
| `Area` | Geographic level 2 | id, name, region_id (FK) |
| `SubArea` | Geographic level 3 | id, name, area_id (FK) |
| `Territory` | Geographic level 4 | id, name, sub_area_id (FK) |
| `User` | All users | id, name, username, password_hash, role, parent_id (self FK), region_id, area_id, sub_area_id, territory_id, is_active |
| `TargetCycle` | Monthly cycle | id, name, start_date, end_date, is_active, is_locked |
| `KPIComponent` | KPI definition | id, name, role, weight, assignment_method (cascade/admin_direct/boss_mark) |
| `Target` | Assigned target | id, cycle_id, kpi_component_id, user_id, assigned_by, parent_target_id, target_value |
| `Achievement` | Entered value | id, target_id (nullable), cycle_id, kpi_component_id, user_id, achieved_value, entered_by |
| `AchievementAuditLog` | Edit history | id, achievement_id, old_value, new_value, changed_by, reason, change_type |
| `CorrectionRequest` | Correction workflow | id, achievement_id, requested_by, old_value, new_value, reason, status (pending/approved/rejected) |
| `Notification` | Reminders | id, user_id, message, notification_type, is_read, link |

### `app/dashboard/score_calc.py` — Scoring Engine

Key functions:
- `get_leaf_cascade_kpi(kpi_id)` — maps cascade KPI to SO/SPO equivalent
- `get_rolled_up_achievement(user_id, kpi_id, cycle_id)` — recursively sums SPO achievements up hierarchy
- `calculate_user_score(user_id, cycle_id)` — returns `{final_score, components: [...], total_weight}`
- `calculate_team_scores(manager_id, cycle_id)` — scores all subordinates
- `get_score_color(score)` — green/yellow/red
- `get_score_rating(score)` — Excellent/Good/Satisfactory/Needs Improvement/Poor
- `get_historical_scores(user_id, num_cycles=6)` — trend data

### `app/reminders/__init__.py` — Automation

- `check_and_create_cycle()` — auto-creates current month cycle, locks previous
- `calculate_expected_cumulative(target, start)` — `(target / 26) * days_elapsed`
- `check_pacing_for_user(user, cycle)` — creates pacing notifications
- `run_daily_checks()` — called via `@app.before_request`, runs cycle + pacing checks

### `app/auth/routes.py` — Auth & Role Decorator

- `role_required(*roles)` — decorator protecting routes by role. Used by ALL blueprints.
- `GET/POST /login`, `GET /logout`, `GET /` (root redirect)

---

## Blueprints & URL Prefixes

| Blueprint | Prefix | Purpose |
|-----------|--------|---------|
| `auth` | `/` | Login, logout, root redirect |
| `admin` | `/admin` | User CRUD, geographic management |
| `kpi_config` | `/kpi-config` | KPI component management |
| `targets` | `/targets` | Target assignment & distribution |
| `achievements` | `/achievements` | Achievement entry & corrections |
| `dashboard` | `/dashboard` | Dashboards & export |
| `notifications` | `/` (root) | Notification API |

---

## Key Business Rules

1. **Weight validation:** KPI weights per role MUST sum to exactly 100
2. **Self-edit window:** 24 hours from first entry — after that, locked
3. **Cascade auto-calc:** Managers' cascade KPI achievement = sum of all subordinate rolled-up achievements (recursive to SO/SPO level)
4. **Boss mark cap:** Mark cannot exceed KPI weight
5. **Correction workflow:** Self-edit closed → request correction → boss approves/rejects
6. **Cycle auto-lock:** Previous month's cycle auto-locks on the 2nd of new month
7. **Pacing reminders:** If achievement < expected cumulative → notification created (throttled 1/day)
8. **Geographic validation:** Server-side check ensures correct geo assignment per role
9. **Parent role validation:** Server-side check ensures correct parent role hierarchy
10. **26 working days** used for cumulative pacing calculations

---

## API Endpoints

### Admin APIs
- `GET /admin/api/parents/<role>` — parents for a role
- `GET /admin/api/areas/<region_id>` — areas in a region
- `GET /admin/api/sub-areas/<area_id>` — sub-areas in an area
- `GET /admin/api/territories/<sub_area_id>` — territories in a sub-area

### Target APIs
- `GET /targets/api/subordinate-targets/<target_id>` — distributed sub-targets
- `GET /targets/api/user-targets/<user_id>` — user's targets

### Achievement APIs
- `GET /achievements/api/achievement-status/<kpi_component_id>` — achievement status

### KPI Config APIs
- `GET /kpi-config/api/weight-check/<role>` — real-time weight validation

### Notification APIs
- `GET /api/notifications` — user's notifications (JSON)
- `GET /api/notifications/unread-count` — unread count
- `POST /api/notifications/<id>/read` — mark read
- `POST /api/notifications/read-all` — mark all read

---

## Frontend Tech

- **Tailwind CSS** via CDN — all styling
- **Alpine.js** via CDN — all interactivity (dropdowns, modals, tabs, real-time calculations)
- **No custom JS/CSS files** — everything inline in templates
- **Mobile-first** — responsive with mobile card views + desktop table views
- **Notification bell** — Alpine.js component, auto-refreshes every 60 seconds

---

## Database

- **SQLite** at `instance/kpi.db`
- Auto-created via `db.create_all()` on app startup
- Seeded via `python seed.py`

---

## How to Run

```bash
pip install -r requirements.txt
python seed.py        # Seeds admin + geo + KPI components + test users
python run.py         # Starts Flask on http://127.0.0.1:5000
```

**Login:** `admin` / `admin123`

---

## Testing Notes

- Test users were previously seeded (rsm1, asm1, mo1, so1) but have been deleted
- Only admin user exists — users should be created via the admin panel
- Geographic data was previously seeded but has been deleted — should be created via admin panel
- KPI components ARE seeded (4 roles, weights sum to 100 each)
- Cycles auto-create on first access

---

## Patterns to Follow

### Adding a new route:
1. Add route function in the appropriate blueprint's `routes.py`
2. Use `@login_required` and `@role_required("role_name")` decorators
3. Create template in blueprint's `templates/` subdirectory
4. Extend `base.html` via `{% extends "base.html" %}`
5. Use Alpine.js for interactivity, Tailwind for styling

### Adding a new model:
1. Add class in `app/models.py`
2. Import in `app/__init__.py` if needed for `db.create_all()`
3. Tables auto-create on app startup

### Mobile-friendly templates:
- Use `md:hidden` / `hidden md:block` for mobile vs desktop views
- Cards on mobile, tables on desktop
- Touch-friendly targets (min 44px)
- Use Alpine.js `x-data`, `x-show`, `x-cloak` for dynamic UI
