# CampusPulse DEHV Implementation Changelog

## 1. Overview
This changelog documents all additions, modifications, and architectural updates made to CampusPulse during the DEHV production integration and Admin HOD assignment bug fix.

---

## 2. Modified Files

### `campuspulse/campuspulse_project/settings.py`
- Added `'dehv'` to `INSTALLED_APPS`.
- Configured DEHV global settings:
  - `DEHV_SEMANTIC_MODE = 'calibrated_lexical'`
  - `DEHV_STRICT_PRECHECKS = True`
  - `DEHV_MAX_DAG_DEPTH = 10`

### `campuspulse/campuspulse_project/urls.py`
- Registered DEHV URL routes: `path('dehv/', include('dehv.urls'))`.

### `campuspulse/campuspulse_app/views.py`
- Updated `admin_departments_view`:
  - Added atomic database transactions (`@transaction.atomic`).
  - Added fallback action detection for missing POST action identifiers.
  - Added previous HOD cleanup and demotion back to `ROLE_COORDINATOR`.
  - Added user eligibility checks (disallowed `STUDENT` accounts).
  - Added audit logging and user flash messages.
- Updated `hod_dashboard_view` and `hod_review_view`:
  - Enforced `@login_required` and role check for `ROLE_HOD` or superuser.
  - Enforced department isolation: HOD can only review proposals within their department.
  - Enforced conflict-of-interest check: HOD cannot review/approve proposals they authored.
- Connected DEHV automated advisory verification trigger on proposal submission.

### `campuspulse/campuspulse_app/management/commands/seed_data.py`
- Extended seed command to automatically seed the 15 synthetic demonstration policies (R01–R15) and DAG dependencies via `SeedDemonstrationPolicies.seed()`.

### `campuspulse/templates/admin/departments.html`
- Added `<input type="hidden" name="action" value="assign_hod">` in `assignHodModal`.
- Added `<input type="hidden" name="action" value="create">` in `addDepartmentModal`.
- Added JavaScript confirmation prompt `confirmHODReplacement()` before replacing an existing HOD.
- Fixed template variable lookup for HOD name to avoid `VariableDoesNotExist` warnings.

### `campuspulse/templates/admin/portal.html`
- Added navigation links to DEHV Policy Management (`/dehv/policies/`) and DEHV Verification Analytics (`/dehv/dashboard/`).

### `campuspulse/templates/coordinator/proposal_detail.html`
- Added DEHV Verification Status Card displaying 5-state summary counts (Compliant, Non-Compliant, Unknown, Conflicting, Not Applicable).
- Added Actionable Corrective Suggestions container.
- Added "Run DEHV Verification" and "Manage Evidence" action buttons.

### `campuspulse/templates/hod/review.html`
- Added dedicated "DEHV — Intelligent Proposal Verification" advisory section.
- Added priority-ordered findings table (Conflicting $\to$ Non-Compliant $\to$ Unknown $\to$ Compliant $\to$ N/A).
- Added Evidence Provenance Inspector modal.
- Added "Copy Findings to Revision Notes" JavaScript helper.

---

## 3. Newly Created Files

### Backend Application: `campuspulse/dehv/`
- `dehv/apps.py`: Application config (`DehvConfig`).
- `dehv/models.py`: ORM models (`InstitutionalPolicy`, `PolicyDependency`, `ProposalEvidence`, `VerificationRun`, `VerificationResult`, `VerificationAuditLog`).
- `dehv/forms.py`: `PolicyConfigForm` and `ProposalEvidenceForm`.
- `dehv/urls.py`: URL endpoints for policies, verification runs, reports, and evidence.
- `dehv/views.py`: Admin, Coordinator, and HOD view controllers.
- `dehv/admin.py`: Django admin site registrations and inlines.
- `dehv/tests.py`: 14 automated unit, logic, interval, DAG, and E2E scenario tests.
- `dehv/services/`:
  - `logic.py`: Belnap-Dunn $\mathcal{B}_4$ paraconsistent logic.
  - `numerical.py`: Moore interval arithmetic & outcome-invariant resolution.
  - `temporal.py`: Chronological lead time & collision verifier.
  - `dependency_graph.py`: Pure-Python DAG manager with DFS cycle detection and Kahn's sort.
  - `applicability.py`: Rule applicability predicates.
  - `propagation.py`: Prerequisite gating & uncertainty propagation.
  - `evidence.py`: Evidence extraction & multi-source aggregator.
  - `semantic.py`: Refined semantic verifier (lexical & NLI).
  - `provenance.py`: Audit trail generator.
  - `reporting.py`: 5-state summaries & corrective suggestion generator.
  - `seed_policies.py`: Demonstration policy seeder (R01–R15).
  - `verifier.py`: Core verification orchestrator.

### Regression Test Suite
- `campuspulse/campuspulse_app/tests_hod_assignment_fix.py`: 7 regression tests verifying HOD assignment bug fix.

### UI Templates: `campuspulse/templates/dehv/`
- `templates/dehv/policy_list.html`: Admin policy list and management view.
- `templates/dehv/policy_form.html`: Policy creation and editing form.
- `templates/dehv/verification_dashboard.html`: Live verification analytics dashboard.
- `templates/dehv/evidence_manage.html`: Coordinator evidence management interface.
- `templates/dehv/report_detail.html`: Full verification report and provenance viewer.

### Documentation Files: `campuspulse/docs/dehv/`
- `docs/dehv/HOD_ASSIGNMENT_BUG_FIX.md`
- `docs/dehv/DEHV_INTEGRATION_ARCHITECTURE.md`
- `docs/dehv/DEHV_POLICY_CONFIGURATION_GUIDE.md`
- `docs/dehv/DEHV_USER_GUIDE.md`
- `docs/dehv/DEHV_TECHNICAL_LIMITATIONS.md`
- `docs/dehv/DEHV_TEST_REPORT.md`
- `docs/dehv/IMPLEMENTATION_CHANGELOG.md`

### Master Handoff Document
- `campuspulse/CAMPUSPULSE_DEHV_INTEGRATION_HANDOFF.md`

---

## 4. Database Migrations
- `campuspulse_app/migrations/0003_alter_notification_notification_type.py`: Added `'VERIFICATION'` to notification choices.
- `dehv/migrations/0001_initial.py`: Created tables for `InstitutionalPolicy`, `PolicyDependency`, `ProposalEvidence`, `VerificationRun`, `VerificationResult`, and `VerificationAuditLog`.
