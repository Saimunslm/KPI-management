# Visit & Achievement Entry System — PRD
### AgroERP24 — Addendum to KPI_System_PRD.md
**Prepared for:** PlayOn 24 (Development Team)
**Prepared by:** Pheromone Industries Limited (PIL) — IT
**Date:** July 2026

---

## 1. Purpose

This document specifies the **Visit & Achievement Entry** module for AgroERP24. This module lets field users (SO/SPO, MO/TMO, ASM, RSM) log their daily field activities — visits, meetings, sample distribution, demonstrations, audits — through role-specific forms. Each submitted entry automatically counts toward the corresponding KPI component's achievement for the active cycle.

The module also introduces a **Contact + Revisit** system: instead of re-typing a dealer/farmer/officer's details every time, the user enters a mobile number, the system looks up the person if they've been visited before, and shows their existing info so the user only has to add the new visit's details.

---

## 2. Two Separate Geo-Structures

AgroERP24 already has a business-territory hierarchy used for user assignment and KPI cascading. This module needs a **second, independent geo-structure** for physical addresses. These must NOT be merged.

| Structure | Purpose | Levels |
|---|---|---|
| **BusinessGeo** (existing) | User assignment, KPI/target cascade | Region → Area → Sub-Area → Territory |
| **AddressGeo** (new) | Physical address of a Contact (dealer/farmer/officer) | Division → District → Upazila → Union → Village |

### New Models

```
Division      — id, name
District      — id, name, division_id (FK)
Upazila       — id, name, district_id (FK)
Union         — id, name, upazila_id (FK)
Village       — id, name, union_id (FK)   [free text is also acceptable if a full master list is impractical]
```

Cascading dropdowns follow the same pattern as the existing Region/Area/Sub-Area/Territory APIs (`/admin/api/areas/<region_id>` etc.) — mirror this pattern for the new AddressGeo APIs.

---

## 3. Contact & Revisit System

### 3.1 Concept

Every form that involves a specific person (farmer, dealer/retailer, agriculture officer) is backed by a shared `Contact` record. The first time a user visits someone, a new Contact is created. On every future visit, the user chooses **Revisit**, enters the person's mobile number, and the system pulls up the existing Contact instead of asking for their details again.

### 3.2 Model

```
Contact
- id
- type            (enum: farmer, retailer, agri_officer)
- name
- mobile          (indexed; unique per type)
- designation      (nullable — used for agri_officer)
- division_id, district_id, upazila_id, union_id, village
- created_by       (user_id)
- created_at

VisitLog
- id
- contact_id       (FK → Contact, nullable — meetings/audits without a single contact may not need this)
- kpi_component_id (FK — which KPI this entry counts toward)
- user_id          (who logged it)
- cycle_id         (active target cycle)
- visit_type       (enum: new, revisit)
- visit_date
- extra_data       (JSON — holds the form-specific fields listed in Section 5, since fields differ per KPI/role)
- photo_path
- created_at

UNIQUE CONSTRAINT: (contact_id, visit_date) — a contact cannot receive two visit entries on the same calendar day.
```

> **Why `extra_data` as JSON:** Each KPI form (Farmer Visit, Meeting, Free Sample, Product Demo, etc.) has a different field set. Rather than create a separate table per form, store the common fields (contact, KPI, user, cycle, date, photo) in `VisitLog` directly and the form-specific fields (crop name, problem, solution, topic, attendee count, cost amount, demo area, doses, gift, comment, etc.) in a JSON column. This keeps the schema flexible if new KPI forms are added later without a migration.

### 3.3 Flow — New Visit

1. User selects a KPI form (e.g., "Farmer Visit") and taps **New**.
2. Enters mobile number.
3. System checks: does a Contact of this `type` + `mobile` already exist?
   - **Yes** → block with message: *"This contact already exists — please use Revisit instead."*
   - **No** → show the full form (name, address dropdowns, + form-specific fields, photo).
4. On submit: create `Contact` + `VisitLog` (visit_type = new) → increment achievement count for that KPI/cycle.

### 3.4 Flow — Revisit

1. User selects the same KPI form and taps **Revisit**.
2. Enters mobile number.
3. System searches `Contact` by `type` + `mobile`:
   - **Found** → show a read-only info card (name, address, last visit date) + only the form-specific fields (no re-entry of name/address) + photo.
   - **Not found** → fall back automatically to the **New Visit** flow (Section 3.3).
4. Before submit, system checks the `(contact_id, visit_date)` uniqueness constraint:
   - **Already visited today** → block submit: *"This contact has already been visited today."*
   - **Not yet visited today** → create `VisitLog` (visit_type = revisit) → increment achievement count.

### 3.5 Special Cases

- **Meetings (Potential/General Farmer Meeting):** Also use the Contact + Revisit system (lookup by phone number), even though a meeting has multiple attendees — the phone number identifies the primary contact/organizer for that meeting entry.
- **Surprise Field Audits:** Does NOT use mobile-number lookup. Instead, the "Office" field is a dropdown populated only from the **Agriculture Officers/Offices already assigned to that specific user** (i.e., scoped per user — a user only sees officers under their own assignment, not a global list). This assignment is managed from the Admin panel, the same way territory assignment works today.

---

## 4. Achievement Count Integration

Every successful `VisitLog` submission triggers:

```
achievement = get_or_create(Achievement, user_id, kpi_component_id, cycle_id)
achievement.achieved_value += 1
```

This reuses the existing `Achievement` model and scoring engine (`score_calc.py`) already defined in AgroERP24 — no changes needed to `calculate_user_score()`.

---

## 5. Role-Wise Form Specifications

All address fields below = **Division → District → Upazila → Union → Village** cascading dropdowns (AddressGeo). All forms include **Photo upload**. Contact/revisit lookup applies to every form except Surprise Field Audits.

### 5.1 ASM & RSM

**Potential Farmer Visit**
Farmer name · Phone Number · Address · Total Land Area · Crop name · Problem · Solution

**Potential Farmer Meeting**
Meeting Name · Phone Number · Location name · Address · Topic · Total Attendee · Cost Amount

**Surprise Field Audits**
Office (select — scoped to user's assigned officers) · Address · Comment
*(No contact/revisit lookup — office selection only)*

**Dealer/Retailer Visit**
Retailer name · Phone Number · Address

**Agriculture Officer Engagement**
Full name · Mobile Number · Designation · Address · Topic · Gift

### 5.2 MO/TMO

**Dealer/Retailer Visit** — same fields as ASM/RSM version

**Potential Farmer Visit** — same fields as ASM/RSM version

**Potential Farmer Meeting** — same fields as ASM/RSM version

**Agriculture Officer** — same as Agriculture Officer Engagement (ASM/RSM)

**Free Sample**
Farmer's name · Phone Number · Address · Crop Type · Total Land Area · Problem · Product name

**Product Demonstration**
Farmer's name · Phone Number · Address · Crop Type · Total Land Area · Crop name · Problem · Product name · Comment · Demo area · Doses

**General Farmer Visit** — same fields as Potential Farmer Visit

**General Farmer Meeting** — same fields as Potential Farmer Meeting

### 5.3 SO/SPO

**Dealer/Retailer Visit**
Retailer name · Phone Number · Address

**Farmer Visit**
Farmer name · Phone Number · Address · Total Land Area · Crop name · Problem · Solution

**Farmer Meeting**
Meeting Name · Phone Number · Location name · Address · Topic · Total Attendee · Cost Amount

**Merchandising Execution**
Retailer name · Phone Number · Address

---

## 6. Business Rules Summary

1. One `Contact` record per unique (type, mobile) pair.
2. New Visit blocked if the Contact already exists → user redirected to Revisit.
3. Revisit falls back to New Visit automatically if no Contact is found.
4. A Contact can receive only **one** visit entry per calendar day, across any KPI (enforced via `(contact_id, visit_date)` uniqueness).
5. Every submitted `VisitLog` increments the linked KPI's `Achievement.achieved_value` by 1 for the active cycle.
6. Surprise Field Audits use a per-user-scoped Office dropdown instead of a mobile lookup.
7. Contacts are created by field users themselves (SO/TSO/MO/ASM/RSM) at the point of first visit — not pre-seeded by Admin.

---

## 7. New/Updated API Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /achievements/api/contact-lookup?type=<type>&mobile=<mobile>` | Revisit search |
| `POST /achievements/api/contact` | Create new Contact |
| `POST /achievements/api/visit-log` | Submit a visit entry (validates same-day duplicate, creates VisitLog, increments Achievement) |
| `GET /achievements/api/assigned-offices` | Returns Offices/Officers assigned to the logged-in user (for Surprise Field Audits dropdown) |
| `GET /admin/api/districts/<division_id>` | AddressGeo cascade |
| `GET /admin/api/upazilas/<district_id>` | AddressGeo cascade |
| `GET /admin/api/unions/<upazila_id>` | AddressGeo cascade |

---

## 8. Open Items (to be confirmed separately)

- Full seed list for Division/District/Upazila/Union (standard Bangladesh administrative data) — or should Village remain free-text?
- Whether photo uploads are stored locally or need cloud storage (S3-compatible) given expected volume from daily field entries.
- Exact UI copy/labels for Bengali vs English (current forms mix both).
