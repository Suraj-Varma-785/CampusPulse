# Head of Department (HOD) Assignment Bug Fix Report

## 1. Problem Description
In the CampusPulse administrator dashboard (`/admin-portal/departments/`), administrators were encountering an issue where attempting to assign an eligible user as the Head of Department (HOD) for an academic department failed to persist. The administrator would select a user from the dropdown, submit the modal form, and be redirected back to the department page without the HOD being assigned. Additionally, existing HODs were not properly demoted or replaced, leading to potential role inconsistencies and permission leakage.

---

## 2. Reproduction and Root Cause Analysis

### Reproduction Steps
1. Log in as an administrator (`admin` / `admin123`).
2. Navigate to `http://127.0.0.1:8000/admin-portal/departments/`.
3. Locate an existing department (e.g., Computer Science and Engineering) that lacks an HOD or has an existing HOD.
4. Click "Assign HOD" or "Change HOD".
5. Select an eligible faculty member (e.g., `hod_cs`) and submit the form.
6. The page reloads, but the department still displays "No HOD Assigned" (or retains the old HOD).

### Root Causes
1. **Missing Action Identifier in HTML Form**:
   In `campuspulse/templates/admin/departments.html`, the assign HOD form modal:
   ```html
   <form method="POST" id="assignHodForm">
       {% csrf_token %}
       <!-- Missing: <input type="hidden" name="action" value="assign_hod"> -->
       ...
   </form>
   ```
   The backend view `admin_departments_view` in `campuspulse_app/views.py` dispatched operations using `action = request.POST.get('action')`. Because the hidden input was absent, `action` evaluated to `None`. The view skipped both `action == 'create'` and `action == 'assign_hod'`, falling through to a plain `redirect('admin_departments')` with no database updates and no error message.

2. **Lack of Database Transactions**:
   Updating department leadership requires multi-table mutations:
   - Setting `department.hod = user`
   - Updating `user.role = User.ROLE_HOD`
   - Updating `user.department = department`
   - Demoting previous HOD `old_hod.role = User.ROLE_COORDINATOR` (if they do not lead any other department)
   Without `transaction.atomic()`, partial updates or exceptions could leave orphaned leadership states.

3. **Incomplete Role Transition Logic**:
   The original view did not handle replacing an existing HOD:
   - The previous HOD retained their HOD role privileges indefinitely across the system.
   - There was no check ensuring that students cannot be assigned as HOD.
   - There was no confirmation prompt in the UI when replacing an existing HOD.

4. **Missing Authorization Guards in Downstream HOD Views**:
   `hod_dashboard_view` and `hod_review_view` previously lacked robust role verification, allowing any authenticated user to potentially hit the endpoint if they knew the URL.

---

## 3. Implemented Fixes

### 3.1 Template Updates (`templates/admin/departments.html`)
- Added explicit hidden inputs:
  - `<input type="hidden" name="action" value="assign_hod">` in `assignHodModal`.
  - `<input type="hidden" name="action" value="create">` in `addDepartmentModal`.
- Implemented client-side replacement confirmation (`confirmHODReplacement()`):
  When a department already has an assigned HOD, the modal displays a clear warning:
  *"This department currently has [Name] as HOD. Assigning a new HOD will update their role to Event Coordinator. Proceed?"*
- Fixed template variable lookups: Changed `d.hod.get_full_name|default:d.hod.username` to `{% if d.hod %}{{ d.hod.full_name|default:d.hod.username }}{% endif %}` to prevent `VariableDoesNotExist` exceptions.

### 3.2 Backend View Updates (`campuspulse_app/views.py`)
- Wrapped all mutation logic in `@transaction.atomic`.
- Added fallback action detection (`if not action and request.POST.get('user_id'): action = 'assign_hod'`).
- Validated entity existence and eligibility:
  - Ensured selected user exists and is not a `STUDENT`.
  - Ensured selected department exists.
- Handled previous HOD demotion:
  ```python
  if department.hod and department.hod != new_hod:
      old_hod = department.hod
      other_depts = Department.objects.filter(hod=old_hod).exclude(id=department.id).exists()
      if not other_depts and old_hod.role == User.ROLE_HOD:
          old_hod.role = User.ROLE_COORDINATOR
          old_hod.save(update_fields=['role'])
  ```
- Assigned new HOD atomically:
  ```python
  department.hod = new_hod
  department.save(update_fields=['hod'])
  new_hod.role = User.ROLE_HOD
  new_hod.department = department
  new_hod.save(update_fields=['role', 'department'])
  ```
- Added comprehensive audit logging and user feedback messages (`messages.success` / `messages.error`).

### 3.3 Access Control & Authorization Hardening
- Secured `hod_dashboard_view` and `hod_review_view` with `@login_required` and explicit role checks:
  ```python
  if request.user.role != User.ROLE_HOD and not request.user.is_superuser:
      messages.error(request, "Access restricted to Head of Department.")
      return redirect('dashboard')
  ```
- Enforced department isolation: HODs can only review proposals submitted by coordinators within their assigned department.
- Prevented coordinators from reviewing their own proposals: If an HOD is also marked as the coordinator for a proposal, approval/rejection is blocked with an explicit conflict-of-interest error message.

---

## 4. Automated Regression Tests

Created dedicated test suite in `campuspulse/campuspulse_app/tests_hod_assignment_fix.py`:

| Test Name | Description | Status |
|---|---|---|
| `test_assign_hod_success` | Verifies successful assignment of an eligible faculty member to a department. Checks persistence in DB. | PASSED |
| `test_replace_existing_hod` | Verifies that assigning a new HOD correctly demotes the previous HOD to `ROLE_COORDINATOR` and updates the department. | PASSED |
| `test_cannot_assign_student_as_hod` | Verifies that student accounts are rejected with an appropriate error message and role is unchanged. | PASSED |
| `test_assign_hod_nonexistent_department` | Verifies that submitting an invalid department ID returns an error and does not mutate user roles. | PASSED |
| `test_hod_dashboard_department_isolation` | Verifies that an HOD cannot view or review proposals from departments other than their own. | PASSED |
| `test_coordinator_cannot_approve_own_proposal` | Verifies that an HOD who is also listed as the coordinator cannot review/approve their own proposal. | PASSED |
| `test_unauthorized_user_cannot_assign_hod` | Verifies that non-admin users (students, coordinators) cannot execute HOD assignments. | PASSED |

**All 7 tests passed successfully in 7.02 seconds.**
