# DEHV Policy Configuration Guide

## 1. Overview
The CampusPulse DEHV engine includes a policy management system accessible to administrators via the Admin Portal at `/dehv/policies/`.

Institutional policies define the academic, safety, logistical, financial, and regulatory constraints governing campus events. Policies can be dynamically enabled, disabled, reconfigured, or extended with custom parameters and DAG dependencies without requiring application code changes.

---

## 2. Policy Categories & Severities

### Categories
- **SAFETY**: Venue fire capacity, crowd control, emergency medical response, security clearances.
- **BUDGET**: Total budget limits, itemization ratios, external sponsorship verification, travel costs.
- **VENUE**: Room availability, facility suitability, noise ordinances, equipment permissions.
- **TIMING**: Advance notice lead time, examination quiet periods, working hour limits.
- **SPEAKER**: Background vetting, external dignitary security clearances, honorarium limits.
- **APPROVAL**: Inter-departmental clearances, dean approvals, student affairs permits.
- **ACADEMIC**: Alignment with department curriculum, non-interference with lecture schedules.

### Severities
- **BLOCKING**: Non-compliance or unresolved conflicts strongly advise HOD against approval until rectified.
- **WARNING**: Potential issue or minor discrepancy requiring HOD attention.
- **INFORMATIONAL**: Advisory observations or best practices.

---

## 3. Demonstration Policies (R01–R15)
The system includes 15 synthetic demonstration policies representing the experimental research testbed. These serve as a comprehensive template:

| Policy Code | Category | Title | Default Parameters | Severity |
|---|---|---|---|---|
| **R01** | SAFETY | Venue Capacity & Fire Safety | `{"max_capacity_ratio": 1.0, "standing_room_buffer": 0.1}` | BLOCKING |
| **R02** | TIMING | Advance Notice Lead Time | `{"min_notice_days": 14, "urgent_lead_days": 7}` | WARNING |
| **R03** | BUDGET | Department Budget Ceiling | `{"max_budget": 100000.0, "require_breakdown": true}` | BLOCKING |
| **R04** | VENUE | Facilities & Equipment Suitability | `{"requires_facilities_approval": true}` | WARNING |
| **R05** | APPROVAL | Inter-Departmental Clearance | `{"cross_dept_allowed": true}` | WARNING |
| **R06** | VENUE | AV & Technical Support Permit | `{"av_staff_required": true}` | INFORMATIONAL |
| **R07** | SAFETY | Emergency Medical Preparedness | `{"first_aid_threshold_attendees": 150}` | BLOCKING |
| **R08** | SPEAKER | External Speaker Vetting | `{"external_speaker_check": true}` | BLOCKING |
| **R09** | TIMING | Academic Calendar Conflict | `{"prohibit_exam_periods": true}` | BLOCKING |
| **R10** | BUDGET | External Sponsorship Validation | `{"min_sponsorship_threshold": 20000.0}` | WARNING |
| **R11** | BUDGET | Net Budget Threshold Resolution | `{"net_budget_ceiling": 50000.0}` | BLOCKING |
| **R12** | SAFETY | Security Detail Requirement | `{"attendees_per_guard": 100}` | BLOCKING |
| **R13** | APPROVAL | Student Affairs Code of Conduct | `{"code_of_conduct_signoff": true}` | WARNING |
| **R14** | VENUE | Post-Event Sanitation & Cleanup | `{"sanitation_deposit_required": false}` | INFORMATIONAL |
| **R15** | SPEAKER | Speaker Travel & Accommodation Clearance | `{"travel_clearance_required": true}` | WARNING |

> [!NOTE]
> Policies R01–R15 are labeled as an **explicit demonstration set**. Institutions can reconfigure or add custom policies tailored to specific university bylaws.

---

## 4. Policy Dependencies (DAG Configuration)
Policies support Directed Acyclic Graph dependencies:
- **Parent Policy**: The prerequisite requirement.
- **Child Policy**: The dependent requirement.
- **Strictness**:
  - `HARD_BLOCK`: If the parent policy is `NON_COMPLIANT` or `CONFLICTING`, the child policy cannot be verified and is marked `BLOCKED`.
  - `SOFT_WARNING`: The child policy is evaluated, but inherits an uncertainty flag if the parent has issues.

### Built-in Dependency Examples:
- `R01` (Venue Safety) $\to$ `R04` (Facilities & Equipment)
- `R01` (Venue Safety) $\to$ `R12` (Security Detail)
- `R08` (Speaker Vetting) $\to$ `R15` (Speaker Travel Clearance)
- `R03` (Budget Ceiling) $\to$ `R11` (Net Budget Threshold)

Cycle prevention is automatically enforced using Depth-First Search 3-color cycle detection.

---

## 5. Managing Policies via Admin Portal

### Viewing Policies
Navigate to `http://127.0.0.1:8000/dehv/policies/` to view:
- All active and inactive policies categorized by domain.
- Configured parameters and dependency counts.
- Real-time status toggles.

### Creating / Editing a Policy
1. Navigate to `/dehv/policies/create/` or click "Edit" on an existing policy.
2. Fill in:
   - **Policy Code**: Unique alphanumeric code (e.g. `R16`).
   - **Title & Description**: Clear statement of the institutional rule.
   - **Category**: Select domain from dropdown.
   - **Severity**: Select `BLOCKING`, `WARNING`, or `INFORMATIONAL`.
   - **Parameters (JSON)**: Input valid JSON schema (e.g. `{"threshold": 500}`).
   - **Active Status**: Check box to activate.
3. Click "Save Policy".
