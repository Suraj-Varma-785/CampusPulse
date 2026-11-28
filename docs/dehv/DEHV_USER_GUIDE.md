# DEHV User Guide

## 1. Introduction
The **DEHV (Dependency-Aware Neuro-Symbolic Verification)** system is integrated seamlessly into CampusPulse. This guide provides role-specific instructions for **Event Coordinators**, **Heads of Department (HODs)**, and **Administrators**.

---

## 2. Event Coordinator Workflow

### 2.1 Submitting an Event Proposal
1. Log in as an Event Coordinator.
2. Navigate to `/coordinator/create-proposal/` and enter the event details:
   - Title, Department, Event Type, Dates, Venue, Expected Attendees, and Budget.
3. Submit the proposal. The proposal is saved in `DRAFT` or `SUBMITTED` status.

### 2.2 Attaching Supporting Evidence
Certain institutional policies (such as Fire Safety, Speaker Clearances, or Sponsorship Letters) require external proof:
1. On the proposal detail page (`/coordinator/proposals/<id>/`), locate the **Supporting Evidence** card.
2. Click **"Manage Evidence"** (or go to `/dehv/proposals/<id>/evidence/`).
3. Fill in:
   - **Applicable Policy**: Select the relevant policy (e.g., `R08 - External Speaker Vetting`).
   - **Evidence Type**: Select `Document`, `Certificate`, `Numerical Record`, etc.
   - **Evidence Source**: Select `Coordinator Input`, `Third Party`, or `Faculty Vetting`.
   - **Description**: Detailed description of the evidence (e.g., "Dean of Science approved speaker keynote on 2026-11-20").
   - **Affirmative Assertion**: Check `Yes` if asserting compliance; leave unchecked if reporting non-compliance/deficiency.
   - **Confidence**: Enter confidence level between `0.0` and `1.0`.
4. Click **"Attach Evidence"**.

### 2.3 Running DEHV Verification
1. On the proposal detail page, click the **"Run DEHV Verification"** button.
2. The verification engine processes the proposal in milliseconds across all active policies.
3. Review the **5-State Verification Summary**:
   - 🟢 **Compliant**: Rules fully satisfied.
   - 🔴 **Non-Compliant**: Violations detected.
   - 🟡 **Unknown**: Missing mandatory evidence.
   - 🟣 **Conflicting**: Inconsistent evidence asserted by multiple sources.
   - ⚪ **Not Applicable**: Rules not applicable to this event type.
4. Review **Actionable Corrective Suggestions**: Follow the precise remediation instructions to resolve discrepancies before submitting for final HOD review.

---

## 3. Head of Department (HOD) Review Workflow

### 3.1 Navigating to HOD Review
1. Log in as HOD (`hod_cs` or assigned department HOD).
2. On your HOD Dashboard (`/hod/dashboard/`), select a submitted proposal and click **"Review Proposal"**.

### 3.2 Interpreting the DEHV Verification Panel
The review page displays a dedicated **DEHV Verification Advisory Section**:
- **Status Banner**: Displays overall compliance health and timestamp.
- **Priority Findings Table**:
  Policies are automatically sorted in priority order of urgency:
  1. 🟣 **Conflicting Findings** (Highest urgency: requires reconciliation)
  2. 🔴 **Non-Compliant Findings** (Requires justification or correction)
  3. 🟡 **Unknown Findings** (Missing documentation)
  4. 🟢 **Compliant Findings** (Satisfied)
  5. ⚪ **Not Applicable Findings**

### 3.3 Inspecting Evidence Trails & Dependencies
- Click **"View Full DEHV Report"** to inspect:
  - Provenance of all submitted evidence (author, timestamp, confidence).
  - Interval calculations (e.g. feasible net budget ranges).
  - DAG dependency status (e.g., whether parent prerequisites passed).

### 3.4 One-Click "Copy Findings to Revision Notes"
If the proposal requires updates:
1. In the DEHV Advisory panel, click **"Copy Findings to Revision Notes"**.
2. All non-compliant, conflicting, and unknown findings are formatted as bullet points and copied directly into the HOD revision comments text box.
3. Adjust or supplement the text as needed.
4. Click **"Request Revision"**.

### 3.5 Advisory Autonomy
> [!IMPORTANT]
> DEHV findings are strictly **advisory**. The HOD retains 100% decision authority. Even if non-blocking warnings exist, the HOD can approve the event if institutional exceptions apply.

---

## 4. Administrator Workflow

### 4.1 Department & HOD Management
1. Navigate to `/admin-portal/departments/`.
2. View existing departments, student counts, and assigned HODs.
3. To assign or change an HOD:
   - Click **"Assign HOD"** or **"Change HOD"**.
   - Select an eligible faculty member.
   - Confirm replacement if replacing an existing HOD.
   - The system updates roles atomically and logs the transaction.

### 4.2 Policy Management
1. Navigate to `/dehv/policies/`.
2. Toggle active/inactive states for institutional policies.
3. Edit parameter thresholds (e.g., maximum budget ceiling, required lead time days).

### 4.3 Verification Analytics Dashboard
1. Navigate to `/dehv/dashboard/`.
2. View aggregate compliance statistics across all department proposals:
   - Total verification runs.
   - Most frequently violated policies.
   - High-risk / conflicting proposal alerts.
