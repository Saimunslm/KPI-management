# Sales & Collection KPI Management System — PRD (AI Build Version)

**Prepared for:** Pheromone Industries Limited (PIL) — related to AgroERP24
**Stack:** Flask (Python) + Alpine.js + Tailwind CSS + SQLAlchemy (SQLite/PostgreSQL)
**How to use this document:** This PRD is split into build phases. Feed one phase at a time to your AI coding tool (e.g. Claude Code) — each phase is self-contained with its own data model, business rules, and acceptance criteria, and builds on the phases before it. Don't skip ahead; each phase assumes the previous ones are done.

---

## 0. System Overview (read this first, every phase)

A role-based, cascading KPI system with a fixed 5-level hierarchy:

```
Admin → RSM → ASM → MO → SO / SPO (TSO)
```

- Each MO/SO/SPO reports to exactly **one boss at a time** (no dual reporting).
- Every designation is scored monthly on a **100-point KPI scorecard**, made up of individual KPI components, each with a weight and one of three assignment methods:
  - **Cascade** — Sales & Collection targets only; set at the top, distributed down the chain.
  - **Admin Direct** — all other activity KPIs (visits, meetings, audits, etc.); Admin sets each officer's target directly, no cascade.
  - **Boss-Entered Mark** — Discipline & Reporting only; no target, the officer's direct boss enters a numeric mark out of the KPI's weight at month end.
- All KPI values are numeric (no separate qualitative rating scale).
- Target/achievement entries go **live immediately** — no approval needed to submit. Corrections follow a time-boxed self-edit → boss-approval → Admin-override chain (Phase 4).
- Monthly cycles open automatically; once locked, data is frozen except for Admin overrides.
- Reminders are in-system only, based on cumulative pacing (Phase 5).

---

## Phase 1 — Data Model, Users, Roles & Auth

**Goal:** Get the foundational schema and login working. Nothing else depends on business logic yet — just structure.

### 1.1 Models

```
User
- id, name, username, password_hash
- role: enum [admin, rsm, asm, mo, so_spo]
- parent_id: FK to User (nullable for admin/rsm)
- region: string
- is_active: boolean
- created_at

RoleHierarchy (can be a constant/config, not necessarily a table)
- rsm      -> parent role: none (reports to Admin conceptually)
- asm      -> parent role: rsm
- mo       -> parent role: asm
- so_spo   -> parent role: mo
```

### 1.2 Business rules for this phase

- When creating a user of a given role, the "select parent/boss" list must be filtered to only users whose role matches the expected parent role (e.g. creating an `mo` only shows `asm` users as parent options).
- `rsm` users have no `parent_id` (or it points to a conceptual Admin — your choice, but don't let it point to another rsm/asm/mo).
- Only `Admin` can create/edit/deactivate users.

### 1.3 Auth

- Simple username + password login (hashed passwords, e.g. Werkzeug `generate_password_hash`).
- Session-based auth is sufficient (Flask session + `login_required` decorator pattern).
- Role-based route protection: a `role_required(*roles)` decorator that checks `current_user.role`.

### 1.4 Acceptance criteria

- [ ] Admin can log in.
- [ ] Admin can create a user of each role, with correct parent-role filtering enforced server-side (not just in the UI).
- [ ] A non-admin cannot access `/admin/*` routes.
- [ ] Each user, once logged in, is redirected to a role-specific dashboard route (even if it's a placeholder page for now).

---

## Phase 2 — Monthly Cycle & KPI Component Configuration

**Goal:** Before any target can be set, the system needs to know "which month" and "which KPIs exist for which role."

### 2.1 Models

```
TargetCycle
- id, name (e.g. "July 2026"), start_date, end_date
- is_active: boolean
- is_locked: boolean

KPIComponent
- id, name (e.g. "Sales Target Achievement", "Discipline")
- role: enum [rsm, asm, mo, so_spo]   -- KPI sets differ per role
- weight: integer
- assignment_method: enum [cascade, admin_direct, boss_mark]
```

### 2.2 Business rules

- A new `TargetCycle` is created **automatically** at the start of each calendar month (e.g. a scheduled job / cron, or a check-on-first-request-of-the-month pattern).
- For each role, the sum of that role's `KPIComponent.weight` values must equal 100. Validate this in the Admin panel when components are edited (warn if it doesn't sum to 100, don't silently allow save if it breaks the total — or at minimum flag it clearly).
- Admin can add/edit/remove `KPIComponent` rows freely — this is config, not code.
- Seed data for initial launch (use these to seed the KPIComponent table):

**TSO/SO (so_spo) — total 100**
| KPI | Weight | Method |
|---|---|---|
| Sales Target Achievement | 25 | cascade |
| Collection Target Achievement | 25 | cascade |
| Dealer Visits (Compliance) | 10 | admin_direct |
| Farmer Visits (Direct Engagement) | 10 | admin_direct |
| Farmer Meetings (Group Activation) | 10 | admin_direct |
| Discipline | 10 | boss_mark |
| Merchandising Execution | 10 | admin_direct |

**MO — total 100**
| KPI | Weight | Method |
|---|---|---|
| Sales Target Achievement | 15 | cascade |
| Collection Target Achievement | 15 | cascade |
| Dealer (Supervisory) | 10 | admin_direct |
| Potential Farmer Visits | 10 | admin_direct |
| Potential Farmer Meeting | 10 | admin_direct |
| Agriculture Office Visit | 10 | admin_direct |
| Free Sample Distribution | 5 | admin_direct |
| Product Demonstrations | 5 | admin_direct |
| General Farmer Visit | 5 | admin_direct |
| General Farmer Meeting | 5 | admin_direct |
| Discipline | 5 | boss_mark |
| Reporting | 5 | boss_mark |

**RSM — total 100** (ASM uses the identical set — same table, role = `asm`)
| KPI | Weight | Method |
|---|---|---|
| Sales Target Achievement | 15 | cascade |
| Collection Target Achievement | 15 | cascade |
| Surprise Field Audits | 10 | admin_direct |
| Dealer ST | 10 | admin_direct |
| Potential Farmer Visits | 10 | admin_direct |
| Potential Farmer Meeting | 10 | admin_direct |
| Agriculture Office Engagement | 10 | admin_direct |
| Discipline | 10 | boss_mark |
| Reporting | 10 | boss_mark |

### 2.3 Acceptance criteria

- [ ] Seed script/migration populates `KPIComponent` for all 4 roles per the tables above.
- [ ] Admin panel lists KPI components grouped by role, with running weight total shown (and flagged if ≠ 100).
- [ ] A cycle for the current month exists automatically when the app is used (no manual "start month" button anywhere).

---

## Phase 3 — Target Assignment (Cascade + Admin Direct)

**Goal:** Get sales/collection cascading down the hierarchy, and Admin-direct targets for activity KPIs.

### 3.1 Models

```
Target
- id, cycle_id (FK TargetCycle), kpi_component_id (FK KPIComponent)
- user_id (FK User — who this target belongs to)
- assigned_by (FK User)
- parent_target_id (FK Target, nullable — set when this target came from a cascade split)
- target_value: float
- created_at, updated_at
```

### 3.2 Cascade logic (Sales & Collection only)

- Admin sets the top-level Sales & Collection target for each RSM.
- RSM distributes their target among their ASMs. ASM distributes among their MOs. MO distributes among their SO/SPOs.
- **Validation:** when a user distributes a target, the sum of the amounts given to subordinates must not exceed their own `target_value` for that KPI component and cycle. Reject the save (with a clear error) if it would.
- Each subordinate's new `Target` row gets `parent_target_id` set to the distributing manager's own `Target` row — this preserves the cascade chain for reporting/audit.
- A user can only distribute to users where `subordinate.parent_id == current_user.id` (enforce server-side).

### 3.3 Admin Direct logic (all other KPIs, e.g. visits, meetings, audits)

- No cascade. Admin sets `target_value` directly for each individual user, for each `admin_direct` KPI component, per cycle.
- Build a simple bulk-entry screen: pick cycle → pick KPI component → table of all users in that KPI's role with an editable target field each.

### 3.4 Boss-Entered Mark KPIs (Discipline, Reporting) — note for this phase

- These do **not** get a `Target` row with a numeric target at all in the traditional sense — instead of "target vs achievement," the boss enters a mark directly. You can model this by skipping Target/Achievement for these two components and building the entry directly in Phase 4/6 as a single "mark" value bounded by the KPI's weight (e.g. 0–10 if weight is 10). Don't build a target-setting screen for these two KPIs in this phase.

### 3.5 Acceptance criteria

- [ ] Admin can set an RSM's Sales & Collection target for the active cycle.
- [ ] RSM can distribute that target among their ASMs; over-allocation is blocked with a clear message.
- [ ] The same distribute flow works ASM→MO and MO→SO/SPO.
- [ ] Admin can bulk-set targets for any `admin_direct` KPI component across all relevant users for the active cycle.
- [ ] Every `Target` row correctly stores `assigned_by` and (where applicable) `parent_target_id`.

---

## Phase 4 — Achievement Entry & Corrections

**Goal:** Let officers report actuals, and handle the edit/correction workflow.

### 4.1 Models

```
Achievement
- id, target_id (FK Target, nullable — null for boss_mark KPIs, see below)
- cycle_id, kpi_component_id, user_id
- achieved_value: float
- entered_by: FK User
- created_at, updated_at

AchievementAuditLog
- id, achievement_id (FK Achievement)
- old_value, new_value
- changed_by: FK User
- reason: string (required for boss-approved/admin-override edits; optional for self-edits within window)
- changed_at
```

### 4.2 Entry rules

- Achievement entries go **live immediately** on submission — no approval gate to post the first time.
- For `boss_mark` KPIs (Discipline, Reporting): the entry is made by the officer's direct boss, not the officer, and the `achieved_value` is capped at the KPI's weight (e.g. can't enter 12 if weight is 10).
- For `cascade` and `admin_direct` KPIs: the officer (or the relevant role) enters their own achievement value.

### 4.3 Correction workflow

1. **Self-edit window:** the original entry's owner can freely edit the value within a short, configurable window after submission (e.g. same day, or 24–48 hours — make this a config value, not hardcoded). Every such edit still writes an `AchievementAuditLog` row.
2. **After the window:** the owner can no longer edit directly. Instead, they submit a "correction request" (new value + reason) to their boss. The boss must approve before the `Achievement.achieved_value` updates. Model this as a simple `CorrectionRequest` table with a status field (`pending`, `approved`, `rejected`) if you want a clean audit trail — or fold it into `AchievementAuditLog` with a `status` field. Either is fine; pick one and be consistent.
3. **After cycle lock:** only Admin can override a value, and it's logged the same way.

### 4.4 Acceptance criteria

- [ ] An SO/SPO can submit their achievement for a cascade/admin_direct KPI, and it reflects immediately in their score.
- [ ] A boss can enter Discipline/Reporting marks for their direct subordinates, capped at the KPI weight.
- [ ] Editing within the self-edit window works and logs the change.
- [ ] Editing after the window creates a pending correction request instead of updating directly.
- [ ] Once `TargetCycle.is_locked = true`, non-admin edit attempts are blocked; Admin edits still work and are logged.

---

## Phase 5 — Monthly Cycle Automation & Reminders

**Goal:** Automate cycle rollover and build the in-system reminder logic.

### 5.1 Cycle automation

- On the first access of a new calendar month (or via a scheduled job if you have a task runner), auto-create the new `TargetCycle` and mark the previous one for locking per your own locking policy (e.g. lock N days into the new month, or lock immediately — pick one and document it in your own build notes).

### 5.2 Reminder logic

- Applies to `cascade` and `admin_direct` KPIs where achievement is entered over the course of the month (not a one-time entry).
- **Daily benchmark:** `daily_expected = monthly_target / 26`.
- **Cumulative check:** on each day *d* of the cycle (counting working days elapsed), compute `expected_cumulative = daily_expected * d` and compare against the user's actual cumulative `achieved_value` so far. If actual < expected_cumulative, trigger a reminder.
- Also trigger a reminder if a user has a `Target` row for the active cycle but no corresponding `Achievement` entry at all yet (pending-target reminder).
- Reminders are **in-system notifications only** — build a simple `Notification` model (`user_id`, `message`, `is_read`, `created_at`) and a bell/badge in the UI. No SMS/email integration.

### 5.3 Acceptance criteria

- [ ] New cycles are created without any manual Admin action.
- [ ] A user who is behind on cumulative pace sees an in-app notification.
- [ ] A user with zero achievement entries yet also gets a "pending" style reminder.
- [ ] Catching up (posting more than the daily benchmark on a later day) clears the cumulative shortfall correctly — don't keep flagging someone who has since caught up.

---

## Phase 6 — Dashboards & Reporting

**Goal:** The layered, role-based views tying everything together, plus export.

### 6.1 Score calculation

For a given user + cycle:
- For each `cascade`/`admin_direct` KPI: `points = (achieved_value / target_value) * weight`, capped at `weight` (don't let over-achievement push the KPI's own points past its max, unless you want to explicitly allow bonus scoring — default to capping).
- For `boss_mark` KPIs: `points = achieved_value` (already bounded by weight at entry time).
- `final_score = sum of all component points` (should max out at 100 if every component maxes out).

### 6.2 Dashboard layout (all roles)

- **Top:** final score prominently (progress ring/bar).
- **Middle:** KPI-by-KPI breakdown table — name, weight, achieved %, points — color-coded (green ≥80%, yellow 50–80%, red <50%).
- **Bottom:** trend line of final score across past cycles.

### 6.3 Role-based visibility

| Role | Sees |
|---|---|
| SO/SPO | Own breakdown only |
| MO | Own breakdown + summary list of their SO/SPOs (sortable by score) |
| RSM/ASM | Own breakdown + summary of their MOs, drill-down into any MO's SO/SPO team |
| Admin | Org-wide overview (by region, by designation) + drill-down into anyone |

### 6.4 Reporting/export

- Individual report (one user, one cycle) and consolidated/bulk report (e.g. an RSM exporting all their MOs at once) are both needed.
- Excel and PDF export formats are required; exact column layout/design is **not yet finalized** — build the export function so the column set can be adjusted later without restructuring the underlying score calculation (i.e., keep score calculation and export/formatting as separate concerns).

### 6.5 Acceptance criteria

- [ ] Every role sees a dashboard matching the visibility table above, with correct drill-down permissions enforced server-side (not just hidden in the UI).
- [ ] Final score matches manual calculation for a test user with known target/achievement values across all their KPIs.
- [ ] Individual and consolidated exports both produce a downloadable file (Excel and/or PDF) with correct data for the selected user(s)/cycle.

---

## Build Order Summary

1. Users, roles, hierarchy, auth
2. Cycles + KPI component config (seeded per the tables above)
3. Target assignment (cascade + admin direct)
4. Achievement entry + correction workflow
5. Cycle automation + reminders
6. Dashboards + reporting/export

Each phase should be fully working and testable before starting the next — don't build the dashboard (Phase 6) on top of a target system (Phase 3) that hasn't been validated yet.
