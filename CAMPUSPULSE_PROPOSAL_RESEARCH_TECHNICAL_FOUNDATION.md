# CampusPulse — Evidence-Grounded Event Proposal Pre-Review: Research Technical Foundation

**Document Type:** Research-Specific Repository Extraction & Technical Foundation  
**Target Research Topic:** Evidence-Grounded Institutional Event Proposal Pre-Review via Hybrid Verification  
**Repository Branch Inspected:** `main` (Pinned Commit: `ffd2ded4de6f245038e4081b2e68dfbaf3cd5792`)  
**Auditor / Analyst Role:** Senior Software Engineer, AI Systems Researcher & Repository Analysis Specialist  
**Framework & Persistence:** Django 4.2.16 LTS / Python 3.10+ / SQLite 3 (Optional MySQL 8.x)  
**Primary Source Modules:** `campuspulse_app/models.py`, `campuspulse_app/views.py`, `campuspulse_app/services/docx_proposal.py`, `campuspulse_app/services/gemini.py`, `campuspulse_app/services/similarity.py`  
**Date of Technical Audit:** 24 November 2026

---

## 1. Executive Summary

In higher education institutions, academic and student-led events require formal prior approval by administrative authorities—typically Heads of Department (HODs) or Deaneries. Coordinators draft structured proposals detailing educational objectives, proposed dates, venue allocations, expected turnout, itemized budgets, equipment requirements, and safety protocols. Currently, administrative review is entirely manual, creating severe operational bottlenecks:
1. **Administrative Latency & Review Burden:** HODs must manually cross-reference submitted event documents against departmental policies, venue scheduling conflicts, budget ceilings, and safety mandates.
2. **High Defect Rates in Submissions:** Proposals frequently suffer from internal contradictions (e.g., itemized budget items failing to sum to the requested total), temporal anomalies (end times preceding start times), unrealistic attendee projections, or safety plan omissions for high-risk physical activities.
3. **Absence of Grounded Automated Verification:** Commercial and open-source event systems lack automated, evidence-grounded verification mechanisms capable of auditing unstructured and semi-structured proposal claims against verifiable institutional rules.

### Scope of this Research Foundation Document
This technical foundation extracts and formalizes the **as-implemented** proposal infrastructure of CampusPulse Alpha V3. It establishes the baseline data schemas, state machines, validation rules, AI components, and workflow entry points necessary to design, integrate, and evaluate an automated **Evidence-Grounded Institutional Proposal Pre-Review Verifier**.

### Key Architectural Findings
- **Implemented State Machine:** The proposal lifecycle implements an 8-state model (`DRAFT`, `SUBMITTED`, `UNDER_REVIEW`, `REVISION_REQUESTED`, `RESUBMITTED`, `APPROVED`, `REJECTED`, `CANCELLED`) governed by strict role-based access control (RBAC).
- **Self-Approval Isolation:** The system strictly prohibits coordinators from approving their own event proposals (`views.py:1850–1853`), creating an institutional trust boundary.
- **Validation Gaps in Baseline:** Existing proposal validation is predominantly limited to non-empty string checks and foreign key presence. There are **no automated checks** for temporal consistency (e.g., verifying `end_time > start_time`), budget itemization mathematical consistency, physical venue capacity bounds, or semantic alignment between objectives and category.
- **AI Baseline Status:** Current AI capabilities (`services/gemini.py`) provide generative event drafting and conversational FAQ answering. There is **zero automated proposal verification** implemented in the existing codebase.
- **Verification Integration Point:** The optimal architectural interception point for an automated pre-review verifier is between coordinator proposal submission (`proposal_submit_view`, `views.py:1685`) and HOD review routing, functioning either as a synchronous pre-flight gate or an asynchronous advisory report for the HOD.

---

## 2. Existing Proposal Architecture

The proposal subsystem within CampusPulse operates as a modular component of a monolithic Django 4.2 application. It connects three distinct institutional tiers: **Event Coordinators** (authors), **Heads of Department** (reviewers), and the **CampusPulse Event Registry** (published output).

```mermaid
flowchart TD
    subgraph ClientTier ["Presentation Layer (Django Templates & JS)"]
        UI_Coord_Create["Proposal Create UI (templates/coordinator/proposal_create.html)"]
        UI_Coord_Edit["Proposal Edit UI (templates/coordinator/proposal_edit.html)"]
        UI_Coord_View["Proposal Detail UI (templates/coordinator/proposal_detail.html)"]
        UI_HOD_Dash["HOD Review Dashboard (templates/hod/dashboard.html)"]
        UI_HOD_Review["HOD Decision Portal (templates/hod/review.html)"]
    end

    subgraph ControllerTier ["Routing & View Controller Layer (campuspulse_app/views.py)"]
        V_Create["proposal_create_view (views.py:1424)"]
        V_Detail["proposal_detail_view (views.py:1548)"]
        V_Edit["proposal_edit_view (views.py:1571)"]
        V_Submit["proposal_submit_view (views.py:1685)"]
        V_Comment["proposal_comment_add_view (views.py:1727)"]
        V_Docx["proposal_docx_download_view (views.py:1770)"]
        V_HOD_Dash["hod_dashboard_view (views.py:1794)"]
        V_HOD_Review["hod_review_view (views.py:1838)"]
    end

    subgraph ServiceTier ["Domain & Document Services"]
        SVC_Docx["ProposalDocxGenerator (services/docx_proposal.py)"]
        SVC_Audit["AuditLogger (models.py:365)"]
        SVC_Notif["NotificationDispatcher (models.py:563)"]
    end

    subgraph PersistenceTier ["Relational Persistence Layer (models.py)"]
        M_Prop[("EventProposal (models.py:387)")]
        M_Comm[("ProposalComment (models.py:469)")]
        M_Dept[("Department (models.py:8)")]
        M_User[("User (models.py:22)")]
        M_Cat[("Category (models.py:80)")]
        M_Evt[("Event (models.py:96)")]
        M_Audit[("AuditLog (models.py:365)")]
    end

    %% Wiring
    UI_Coord_Create -->|POST form| V_Create
    UI_Coord_Edit -->|POST form| V_Edit
    UI_Coord_View -->|POST submit / comment| V_Submit
    UI_Coord_View -->|POST comment| V_Comment
    UI_Coord_View -->|GET docx| V_Docx
    UI_HOD_Dash -->|GET dashboard| V_HOD_Dash
    UI_HOD_Review -->|POST decision| V_HOD_Review

    V_Create --> M_Prop
    V_Edit --> M_Prop
    V_Submit --> M_Prop
    V_Comment --> M_Comm
    V_Docx --> SVC_Docx
    SVC_Docx --> M_Prop
    V_HOD_Review --> M_Prop
    V_HOD_Review -->|On Approval| M_Evt
    V_HOD_Review --> SVC_Notif
    V_HOD_Review --> SVC_Audit
```

---

## 3. Proposal Lifecycle & State Machine

The proposal lifecycle is governed by an explicit finite state machine defined via `EventProposal.STATUS_CHOICES` (`models.py:388–397`).

### 3.1 State Machine Specification

| State Identifier | Human-Readable Label | Allowed Actor | Entry Trigger / Action | Exit Transition(s) | Database Mutations |
|---|---|---|---|---|---|
| `DRAFT` | Draft | Event Coordinator | `proposal_create_view` (action='draft') | $\to$ `SUBMITTED`, `CANCELLED` | Instantiates `EventProposal(status='DRAFT')`; no assigned HOD required. |
| `SUBMITTED` | Submitted | Event Coordinator | `proposal_submit_view` or `proposal_create_view` (action='submit') | $\to$ `UNDER_REVIEW`, `APPROVED`, `REVISION_REQUESTED`, `REJECTED` | Sets `status='SUBMITTED'`, `submitted_at=now()`, links `assigned_hod=dept.hod`, dispatches `Notification`. |
| `UNDER_REVIEW` | Under Review | Head of Department | HOD opens proposal review page (`hod_review_view`) | $\to$ `APPROVED`, `REVISION_REQUESTED`, `REJECTED` | Read-only state during evaluation. |
| `REVISION_REQUESTED` | Revision Requested | Head of Department | HOD submits revision form with notes (`hod_review_view`, action='revision') | $\to$ `RESUBMITTED`, `CANCELLED` | Sets `status='REVISION_REQUESTED'`, populates `revision_notes`, `reviewed_at=now()`, notifies coordinator. |
| `RESUBMITTED` | Resubmitted | Event Coordinator | Coordinator edits and resubmits (`proposal_edit_view`, action='resubmit') | $\to$ `UNDER_REVIEW`, `APPROVED`, `REVISION_REQUESTED`, `REJECTED` | Sets `status='SUBMITTED'` or `'RESUBMITTED'`, updates `submitted_at=now()`, alerts HOD. |
| `APPROVED` | Approved | Head of Department / Admin | HOD clicks "Approve Event" (`hod_review_view`, action='approve') | **Terminal State** (leads to `Event: PUBLISHED`) | Sets `status='APPROVED'`, `reviewed_at=now()`. Auto-creates `Event(status='PUBLISHED')`, links `proposal.event`. |
| `REJECTED` | Rejected | Head of Department / Admin | HOD submits rejection form with mandatory reason (`hod_review_view`, action='reject') | **Terminal State** (can be re-edited to draft) | Sets `status='REJECTED'`, populates `rejection_reason`, `reviewed_at=now()`, notifies coordinator. |
| `CANCELLED` | Cancelled | Coordinator / Admin | Explicit administrative withdrawal | **Terminal State** | Sets `status='CANCELLED'`. |

### 3.2 State Transition Diagram

```mermaid
stateDiagram-v2
    [*] --> DRAFT : Coordinator drafts proposal
    DRAFT --> SUBMITTED : Coordinator submits
    DRAFT --> CANCELLED : Coordinator discards
    
    SUBMITTED --> UNDER_REVIEW : HOD views submission
    SUBMITTED --> APPROVED : HOD direct approval
    SUBMITTED --> REJECTED : HOD direct rejection
    SUBMITTED --> REVISION_REQUESTED : HOD requests revisions
    
    UNDER_REVIEW --> APPROVED : HOD approves
    UNDER_REVIEW --> REVISION_REQUESTED : HOD requests revisions
    UNDER_REVIEW --> REJECTED : HOD rejects (reason required)
    
    REVISION_REQUESTED --> RESUBMITTED : Coordinator edits & resubmits
    REVISION_REQUESTED --> CANCELLED : Coordinator abandons
    
    RESUBMITTED --> UNDER_REVIEW : HOD re-evaluates
    RESUBMITTED --> APPROVED : HOD approves
    RESUBMITTED --> REJECTED : HOD rejects
    
    APPROVED --> [*] : Automatically spawns published Event
    REJECTED --> [*] : Preserved for audit record
    CANCELLED --> [*]
```

---

## 4. Proposal Schema & Data Dictionary

The domain model is defined in `campuspulse_app/models.py:387–467` as the `EventProposal` entity.

### 4.1 Field-by-Field Technical Data Dictionary

| # | Field Name | Python / DB Data Type | Null / Blank | Default Value | Validation Rules in Code | Description & Semantics | Inter-Field Dependencies |
|---|---|---|---|---|---|---|---|
| 1 | `id` | `BigAutoField` (Integer) | `False` / `False` | Auto-increment | Primary Key | Unique system identifier for proposal | Foreign key target for comments & audit |
| 2 | `coordinator` | `ForeignKey(User)` | `False` / `False` | None | `on_delete=CASCADE` | User who authored and submitted proposal | Must have `role='EVENT_COORDINATOR'` or admin |
| 3 | `department` | `ForeignKey(Department)` | `False` / `False` | None | `on_delete=PROTECT` | Academic department hosting the event | Routes submission to `department.hod` |
| 4 | `category` | `ForeignKey(Category)` | `False` / `False` | None | `on_delete=PROTECT` | Event classification (Technical, Cultural, etc.) | Inherited by generated `Event.category` |
| 5 | `title` | `CharField(max_length=200)` | `False` / `False` | None | Non-empty string (`views.py:1452`) | Official title of the proposed event | Inherited by `Event.title` |
| 6 | `objectives` | `TextField` | `False` / `False` | None | Falls back to `description` if empty | Educational goals and campus benefits | Truncated to 320 chars for `Event.summary` |
| 7 | `description` | `TextField` | `False` / `False` | None | Non-empty string (`views.py:1460`) | Comprehensive event narrative and details | Inherited by `Event.description` |
| 8 | `intended_audience`| `CharField(max_length=255)`| `False` / `False` | `'All Students'` | Text input | Targeted student groups or prerequisites | Inherited by `Event.eligibility` |
| 9 | `expected_attendees`| `PositiveIntegerField` | `False` / `False` | `100` | Digit check; falls back to 100 | Projected student attendance | Inherited by `Event.capacity` |
| 10| `proposed_date` | `DateField` | `False` / `False` | None | `YYYY-MM-DD` string parsing | Date of event execution | Base date for `start_time` & `end_time` |
| 11| `start_time` | `DateTimeField` | `False` / `False` | None | Parsed with `proposed_date` | Proposed commencement timestamp | Must precede `end_time` (unverified in code) |
| 12| `end_time` | `DateTimeField` | `False` / `False` | None | Parsed with `proposed_date` | Proposed conclusion timestamp | Must succeed `start_time` (unverified in code) |
| 13| `venue` | `CharField(max_length=150)` | `False` / `False` | None | Non-empty string (`views.py:1458`) | Campus location, lab, or auditorium | Inherited by `Event.venue` |
| 14| `schedule_agenda`| `TextField` | `False` / `False` | None | Falls back to default string | Detailed time breakdown / itinerary | Formats DOCX Section 3 |
| 15| `speakers_guests`| `TextField` | `True` / `True` | None | Optional text | Resource persons, external VIPs, speakers | Checked for external guest compliance |
| 16| `estimated_budget`| `DecimalField(12, 2)` | `False` / `False` | `0.00` | Float parsing; defaults to 0.0 | Total financial allocation requested (INR) | Should match sum of `budget_breakdown` |
| 17| `budget_breakdown`| `TextField` | `True` / `True` | None | Optional text | Line-item itemization of costs | Cross-checked against `estimated_budget` |
| 18| `equipment_facilities`| `TextField` | `True` / `True` | None | Optional text | Required AV, computing labs, acoustics | Checked against facility availability |
| 19| `safety_logistics`| `TextField` | `True` / `True` | None | Optional text | Crowd control, security, first aid plans | Mandatory for high-risk / large events |
| 20| `additional_notes`| `TextField` | `True` / `True` | None | Optional text | Miscellaneous coordinator comments | None |
| 21| `supporting_document`| `FileField(upload_to='proposals/')`| `True` / `True` | None | Standard file upload | Attached syllabus, brochure, or quotation | Stored in media storage |
| 22| `status` | `CharField(max_length=30)` | `False` / `False` | `'DRAFT'` | Restricted to 8 `STATUS_CHOICES` | Lifecycle governance state | Dictates action permissions |
| 23| `assigned_hod` | `ForeignKey(User)` | `True` / `True` | None | `on_delete=SET_NULL` | HOD assigned to review proposal | Set to `department.hod` on submit |
| 24| `rejection_reason`| `TextField` | `True` / `True` | None | Required on rejection (`views.py:1931`) | Feedback explaining negative decision | Displayed on coordinator dashboard |
| 25| `revision_notes` | `TextField` | `True` / `True` | None | Required on revision (`views.py:1966`) | Specific corrective actions requested | Pre-populates coordinator edit view |
| 26| `event` | `OneToOneField(Event)` | `True` / `True` | None | `on_delete=SET_NULL` | Active published event instance | Created upon HOD approval |
| 27| `submitted_at` | `DateTimeField` | `True` / `True` | None | Timestamp set on submit | Submission timestamp | Used for review turnaround metrics |
| 28| `reviewed_at` | `DateTimeField` | `True` / `True` | None | Timestamp set on decision | HOD decision timestamp | Used for audit logging |
| 29| `created_at` | `DateTimeField` | `False` / `False` | Auto now add | Django auto-timestamp | Record creation timestamp | Audit trail |
| 30| `updated_at` | `DateTimeField` | `False` / `False` | Auto now | Django auto-timestamp | Last update timestamp | Ordering on dashboards |

### 4.2 Fictional Schema-Compliant Proposal Record (JSON Representation)

```json
{
  "id": 104,
  "coordinator_email": "coordinator.cse@campus.edu",
  "department_code": "CSE",
  "category_slug": "technical",
  "title": "National Symposium on Distributed Systems & Edge Computing",
  "objectives": "To expose undergraduate researchers to frontier edge orchestration algorithms, distributed consensus protocols, and low-latency IoT mesh architectures.",
  "description": "A 2-day national academic symposium featuring keynote addresses from industry architects, hands-on Kubernetes edge clustering labs, and competitive student research paper presentations.",
  "intended_audience": "Undergraduate students in CSE, EEE, and Data Science with basic networking knowledge.",
  "expected_attendees": 150,
  "proposed_date": "2026-12-15",
  "start_time": "2026-12-15T09:30:00+05:30",
  "end_time": "2026-12-16T17:30:00+05:30",
  "venue": "Dr. APJ Abdul Kalam Auditorium & Network Computing Lab 2",
  "schedule_agenda": "Day 1 (09:30 - 13:00): Distributed Consensus & Raft Protocol Keynote\nDay 1 (14:00 - 17:30): Hands-on Edge K3s Clustering\nDay 2 (09:30 - 13:00): Student Paper Track: Byzantine Fault Tolerance\nDay 2 (14:00 - 17:30): Industry Panel & Awards",
  "speakers_guests": "Dr. V. Ramanathan (Principal Distributed Architect, EdgeCloud Labs), Prof. Sunita Krishnan (IISc Bangalore)",
  "estimated_budget": "38500.00",
  "budget_breakdown": "Keynote Speaker Travel & Honorarium: Rs 15,000\nDelegate High Tea & Networking Lunch (150 pax): Rs 16,500\nPrinted Kits, Name Badges & Certificates: Rs 4,500\nContingency & AV Lab Support: Rs 2,500\nTotal: Rs 38,500",
  "equipment_facilities": "Auditorium Dual 4K Projectors, Podium Lapel Mics, 40 Workstations with Virtualization Enabled in Network Lab 2, 50Mbps High-Speed Dedicated Internet VLAN.",
  "safety_logistics": "Auditorium fire exits inspected; capacity capped at 150 (auditorium max 220); student security volunteers assigned for registration crowd control.",
  "additional_notes": "Formal department quotation and speaker confirmation emails attached.",
  "supporting_document": "proposals/edge_symposium_speaker_confirmations.pdf",
  "status": "SUBMITTED",
  "assigned_hod_email": "hod.cse@campus.edu",
  "rejection_reason": null,
  "revision_notes": null,
  "submitted_at": "2026-11-20T14:22:10+05:30",
  "reviewed_at": null,
  "event_id": null
}
```

---

## 5. Approval Workflow & Governance Engine

The approval mechanism is implemented in `campuspulse_app/views.py:1838–2004` within `hod_review_view`.

### 5.1 Enforcement of Institutional Trust Boundaries
1. **Department Gating:** `views.py:1845–1847` verifies that the requesting user is the officially assigned HOD of the proposal's department:
   ```python
   is_hod = (proposal.assigned_hod == request.user or (proposal.department and proposal.department.hod == request.user))
   if not is_hod and not request.user.is_admin_user:
       return HttpResponseForbidden("You are not authorized to review proposals for this department.")
   ```
2. **Self-Approval Isolation:** `views.py:1850–1853` enforces that a coordinator who also possesses HOD credentials cannot approve their own submission:
   ```python
   if proposal.coordinator == request.user and not request.user.is_admin_user:
       messages.error(request, "Coordinators are strictly prohibited from approving their own event proposals.")
       return redirect('proposal_detail', proposal_id=proposal.id)
   ```
3. **State Precondition Check:** Approval can only occur if proposal status is in `['SUBMITTED', 'UNDER_REVIEW', 'RESUBMITTED']` (`views.py:1870`).

### 5.2 Automatic Event Instantiation on Approval
When an HOD executes the `approve` action (`views.py:1865–1920`), the system executes four simultaneous mutations:
1. `EventProposal.status` is updated to `'APPROVED'`.
2. An active `Event` entity is instantiated with `status='PUBLISHED'` inheriting the proposal's title, summary, description, venue, start/end timestamps, capacity, and category.
3. An in-app `Notification` is dispatched to the coordinator.
4. An immutable `AuditLog` entry is written capturing actor, action (`PROPOSAL_APPROVED`), proposal ID, generated event ID, and client IP address.

---

## 6. Existing Validation Mechanisms

The table below catalogs every validation check actively implemented in CampusPulse Alpha V3, categorized by its computational nature:

| Validation Category | Rule Description | Execution Location | Enforcement Mechanism | Failure Behavior | Verification Status |
|---|---|---|---|---|---|
| **Completeness** | Proposal title must not be blank | `views.py:1452`, `1607` | Python `if not title:` | Renders form with error message; aborts save | Verified from Source |
| **Completeness** | Category and Department must be selected | `views.py:1454` | Python `if not category_id or not department_id:` | Aborts save with user flash error | Verified from Source |
| **Completeness** | Proposed date, start time, and end time must be present | `views.py:1456` | Python `if not proposed_date_val or not start_time_val or not end_time_val:` | Aborts save with user flash error | Verified from Source |
| **Completeness** | Venue string must not be blank | `views.py:1458` | Python `if not venue:` | Aborts save with user flash error | Verified from Source |
| **Completeness** | Description text must not be blank | `views.py:1460` | Python `if not description:` | Aborts save with user flash error | Verified from Source |
| **Completeness** | Rejection reason mandatory on reject | `views.py:1932` | Python `if not reason:` | Prevents status update; flashes warning | Verified from Source |
| **Completeness** | Revision notes mandatory on revision request | `views.py:1967` | Python `if not notes:` | Prevents status update; flashes warning | Verified from Source |
| **Numerical** | `expected_attendees` must be numeric digits | `views.py:1469`, `1627` | Python `expected_attendees.isdigit()` | Silently defaults to `100` if non-digit | Verified from Source |
| **Numerical** | `estimated_budget` must parse to floating point | `views.py:1470`, `1631` | Python `float(estimated_budget)` inside `try-except` | Silently defaults to `0.0` on failure | Verified from Source |
| **Temporal** | Proposed date must match ISO format | `views.py:1466`, `1618` | `datetime.strptime(val, '%Y-%m-%d')` | Throws exception; caught by broad `try-except` | Verified from Source |
| **Temporal** | Time values must parse to valid clock times | `views.py:1396–1421` | Helper `_parse_proposal_datetime` | Falls back to midnight (`00:00`) on format error | Verified from Source |
| **Conditional** | Department must have assigned HOD to permit submission | `views.py:1506`, `1641` | Python `if not dept.hod:` | Reverts status to `DRAFT`; informs coordinator | Verified from Source |
| **Conditional** | Only DRAFT, REVISION_REQUESTED, or REJECTED can be edited | `views.py:1577` | Python `if proposal.status not in [...]` | Redirects to detail view with error alert | Verified from Source |
| **Cross-Record** | Coordinator cannot self-approve own proposal | `views.py:1850` | Python `if proposal.coordinator == request.user` | HTTP 302 redirect with flash prohibition message | Verified from Source |
| **Cross-Record** | HOD can only review proposals within headed department | `views.py:1845` | Query check against `headed_departments` | HTTP 403 Forbidden | Verified from Source |
| **Cross-Record** | Duplicate approval blocked if proposal already approved | `views.py:1866` | Python `if proposal.status == 'APPROVED':` | Flashes warning; redirects to dashboard | Verified from Source |
| **Authorization** | View gating for coordinator routes | `views.py:62–69` | Decorator `@coordinator_required` | HTTP 403 Forbidden or redirect to login | Verified from Source |
| **Authorization** | View gating for HOD routes | `views.py:72–79` | Decorator `@hod_required` | HTTP 403 Forbidden or redirect to login | Verified from Source |

### 6.1 Critical Validation Deficits in Current System
Targeted source inspection confirms the complete absence of the following checks:
1. **No Temporal Order Enforcement:** `proposal_create_view` does **not** verify that `end_time > start_time`. An inverted interval (`17:00` to `09:00`) is accepted without error.
2. **No Historical Date Guard:** The system does **not** verify that `proposed_date >= today`. Proposals can be submitted for dates in the past.
3. **No Numerical Consistency Check:** The system does **not** parse or calculate whether the itemized entries in `budget_breakdown` sum to `estimated_budget`.
4. **No Venue Collision Check on Submission:** While `EventSimilarityChecker` exists (`services/similarity.py`), it is **only** invoked for event managers via `/api/check-duplicate/` and is **never** executed during proposal creation or HOD review.
5. **No Capacity vs. Venue Verification:** The system cannot verify whether `expected_attendees` exceeds the physical fire capacity of the specified `venue` because venues are unstructured strings without a linked capacity table.

---

## 7. Existing AI Functionality Audit

All AI-assisted features are centralized in `campuspulse_app/services/gemini.py` (`GeminiClient`).

### 7.1 Implemented AI Methods & Verification Capabilities

| Method Name | Intended Function | Model Invoked | Input Parameters | Grounding Source | Evidence Verification? | Limitations & Research Gaps |
|---|---|---|---|---|---|
| `suggest_event_details(idea_prompt)` | Generates creative event ideas | Google Gemini 2.0 Flash (via OpenRouter) | Natural language theme prompt (str) | None (Parametric model memory) | **NO VERIFICATION** | Pure text generation; output may suggest unfeasible durations, costs, or equipment. |
| `answer_event_faq(event, faqs, question)` | Answers student queries about event | Google Gemini 2.0 Flash (via OpenRouter) | Event dictionary, FAQ list, question string | Strict prompting using event dictionary & FAQs | **GROUNDED IN PROMPT** | Grounding relies strictly on system prompt instructions ("Use ONLY facts explicitly stated..."). No NLI verification. |
| `parse_natural_language_search(query, cats)` | Extracts search filters | Google Gemini 2.0 Flash (via OpenRouter) | User search string, category slug list | Injected category slug whitelist | **PARTIAL POST-PROCESSING** | Validates category slug against whitelist; no verification of date logic. |
| `polish_retrospective(draft_data)` | Rewrites post-event summaries | Google Gemini 2.0 Flash (via OpenRouter) | Raw retrospective dictionary | User-submitted draft notes | **NO VERIFICATION** | Prompts model to maintain factual figures, but lacks verification of numeric drift. |

### 7.2 Research Implications of the AI Audit
1. **Proposal Generation $\neq$ Proposal Verification:** `GeminiClient` contains methods for *generating* event concepts (`suggest_event_details`), but possesses **no capabilities for evaluating, verifying, or pre-reviewing proposals**.
2. **Lack of Evidence Retrieval:** There is no vector database, BM25 retriever, or dense embedding pipeline implemented in the repository to retrieve institutional policy documents or room capacity regulations.
3. **Absence of NLI / Fact-Checking Engines:** The codebase contains no Natural Language Inference (NLI) models (e.g., DeBERTa-v3), symbolic solvers (e.g., Z3), or rule engines to verify claims.

---

## 8. Supporting Information Sources Audit

To verify whether an automated verifier can cross-reference proposal claims against authoritative campus records, we audited all persistence tables in `campuspulse_app/models.py`:

| Information Source | Availability Status | Storage Location | Data Format / Attributes Available | Usability for Automated Verification |
|---|---|---|---|---|
| **Department Registry** | **AVAILABLE** | `Department` (`models.py:8`) | `name` (str), `code` (str), `hod_id` (FK to User) | Authoritative ground truth for department existence and HOD mapping. |
| **User Identity & Roles** | **AVAILABLE** | `User` (`models.py:22`) | `role`, `department_ref`, `email`, `year_of_study` | Authoritative ground truth for coordinator eligibility and department affiliation. |
| **Event Category Taxonomy** | **AVAILABLE** | `Category` (`models.py:80`) | `slug`, `name`, `description` | Controlled vocabulary for classifying event types. |
| **Existing Event Schedules**| **AVAILABLE** | `Event` (`models.py:96`) | `start_time`, `end_time`, `venue` (str), `status` | Can detect temporal overlaps against already published campus events. |
| **Historical Proposals** | **AVAILABLE** | `EventProposal` (`models.py:387`) | Past titles, budgets, venues, outcomes | Can detect proposal duplication and historical budget averages. |
| **Audit Log Trail** | **AVAILABLE** | `AuditLog` (`models.py:365`) | `actor`, `action`, `target_id`, `timestamp` | Provides historical review turnaround and decision traceability. |
| **Venue Master Registry** | **NOT AVAILABLE** | *Not Implemented* | None (`venue` is an unvalidated `CharField`) | **UNAVAILABLE:** Cannot verify physical seating capacity, AV equipment, or room bounds. |
| **Department Budget Ledgers**| **NOT AVAILABLE**| *Not Implemented* | None (`estimated_budget` is isolated) | **UNAVAILABLE:** Cannot verify whether requested budget exceeds department balance. |
| **Academic Calendar / Holidays**| **NOT AVAILABLE**| *Not Implemented*| None | **UNAVAILABLE:** Cannot verify whether proposed date clashes with exam weeks or holidays. |
| **Institutional Policy Docs**| **NOT AVAILABLE** | *Not Implemented* | None | **UNAVAILABLE:** Institutional bylaws, safety rules, and speaker clearance rules are unindexed. |

---

## 9. Implemented Institutional Rule Inventory

The following inventory details every hard-coded institutional and operational rule currently enforced within CampusPulse Alpha V3:

| Rule ID | Rule Formal Title | Applicability Condition | Required Evidence in Submission | Expected System Behavior | Code Enforcement Location |
|---|---|---|---|---|---|
| `RULE-AUTH-01` | Coordinator Role Gate | Accessing proposal creation or editing | `request.user.role == 'EVENT_COORDINATOR'` or admin | Allows view entry; blocks unauthorized users with HTTP 403 | `campuspulse_app/views.py:62–69` |
| `RULE-AUTH-02` | HOD Role Gate | Accessing review dashboard or review actions | `request.user.role == 'HOD'` or admin | Allows view entry; blocks unauthorized users with HTTP 403 | `campuspulse_app/views.py:72–79` |
| `RULE-ROUT-01` | Departmental HOD Routing | Submitting proposal (`status='SUBMITTED'`) | `proposal.department.hod` is not null | Sets `assigned_hod = department.hod`; dispatches in-app notification | `campuspulse_app/views.py:1506–1520` |
| `RULE-ROUT-02` | Unassigned HOD Suspension | Submitting proposal where department has no HOD | `proposal.department.hod is None` | Pauses submission; retains status as `DRAFT`; flashes warning | `campuspulse_app/views.py:1507` |
| `RULE-GOV-01` | Department Isolation | HOD attempting to review a proposal | `proposal.assigned_hod == user` or `department.hod == user` | Permits evaluation; blocks foreign department HODs with HTTP 403 | `campuspulse_app/views.py:1845–1847` |
| `RULE-GOV-02` | Coordinator Self-Approval Prohibition | HOD evaluating proposal approval | `proposal.coordinator != request.user` | Prohibits decision; redirects with policy violation message | `campuspulse_app/views.py:1850–1853` |
| `RULE-STAT-01` | Edit State Restriction | Coordinator editing proposal | `proposal.status in ['DRAFT', 'REVISION_REQUESTED', 'REJECTED']` | Allows modification; blocks `SUBMITTED` or `APPROVED` edits | `campuspulse_app/views.py:1577–1580` |
| `RULE-STAT-02` | Decision State Precondition | HOD executing decision action | `proposal.status in ['SUBMITTED', 'UNDER_REVIEW', 'RESUBMITTED']` | Executes transition; blocks decision if already decided | `campuspulse_app/views.py:1870` |
| `RULE-DEC-01` | Mandatory Rejection Rationale | HOD rejecting proposal (`action='reject'`) | `len(rejection_reason.strip()) > 0` | Transitions to `REJECTED`; notifies coordinator; logs audit | `campuspulse_app/views.py:1931–1959` |
| `RULE-DEC-02` | Mandatory Revision Feedback | HOD requesting revision (`action='revision'`) | `len(revision_notes.strip()) > 0` | Transitions to `REVISION_REQUESTED`; notifies coordinator | `campuspulse_app/views.py:1966–1995` |
| `RULE-PUB-01` | Automatic Event Creation | HOD approving proposal (`action='approve'`) | Valid approved proposal state | Instantiates active `Event(status='PUBLISHED')` linked to proposal | `campuspulse_app/views.py:1879–1899` |
| `RULE-AUD-01` | Governance Audit Trail | Any proposal creation, submission, review, or decision | User session, client IP, target ID | Appends immutable record to `AuditLog` table | `campuspulse_app/views.py:1496, 1522, 1910, 1949, 1985` |

---

## 10. Research Integration Opportunities for a Pre-Review Verifier

### 10.1 Optimal Workflow Interception Point
The most technically viable and non-disruptive integration point for an experimental pre-review verifier is **immediately following proposal submission**, prior to HOD notification.

```mermaid
sequenceDiagram
    autonumber
    actor C as Event Coordinator
    participant Web as Coordinator UI
    participant Views as views.py (proposal_submit_view)
    participant Verifier as Experimental Pre-Review Verifier (Research Component)
    participant DB as Django ORM / SQLite
    actor HOD as Head of Department

    C->>Web: Clicks "Submit Proposal for Approval"
    Web->>Views: POST /coordinator/proposals/{id}/submit/
    Views->>DB: Update proposal.status = 'SUBMITTED'
    
    rect rgb(238, 242, 255)
        Note over Views,Verifier: PROPOSED RESEARCH INTEGRATION BOUNDARY
        Views->>Verifier: execute_pre_review(proposal_id)
        Verifier->>DB: Fetch Proposal, Venue Schedules, Department Policies
        Verifier->>Verifier: Run Neural-Symbolic Multi-Requirement Verification
        Verifier->>DB: Store PreReviewReport(claims, evidence, verdicts, score)
    end
    
    Views->>HOD: Send Notification ("Proposal Submitted with Pre-Review Report")
    HOD->>Web: Opens HOD Review Portal
    Web->>HOD: Displays Proposal alongside Automated Verification Scorecard
```

### 10.2 Proposed Technical Specifications for the Research Verifier

#### A. Input Schema Delivered to Verifier
```python
{
    "proposal_id": 104,
    "textual_fields": {
        "title": "...",
        "objectives": "...",
        "description": "...",
        "schedule_agenda": "...",
        "safety_logistics": "..."
    },
    "numerical_fields": {
        "expected_attendees": 150,
        "estimated_budget": 38500.00,
        "budget_breakdown_raw": "..."
    },
    "temporal_fields": {
        "proposed_date": "2026-12-15",
        "start_time": "2026-12-15T09:30:00+05:30",
        "end_time": "2026-12-16T17:30:00+05:30"
    },
    "contextual_evidence": {
        "department_code": "CSE",
        "existing_conflicts": [/* Overlapping events at same venue/time */],
        "historical_department_budgets": [/* Past 5 event budgets in CSE */]
    }
}
```

#### B. Expected Output Schema from Verifier
```json
{
  "proposal_id": 104,
  "verification_timestamp": "2026-11-24T11:45:00Z",
  "overall_verdict": "FLAGGED_FOR_REVISION",
  "confidence_score": 0.88,
  "rule_evaluations": [
    {
      "requirement_id": "REQ-NUM-BUDGET-SUM",
      "requirement_type": "NUMERICAL",
      "claim_extracted": "Estimated budget: 38,500.00",
      "evidence_retrieved": "Itemized lines: 15,000 + 16,500 + 4,500 + 2,500 = 38,500.00",
      "verdict": "VERIFIED_PASS",
      "confidence": 1.0,
      "explanation": "Sum of line items exactly equals declared estimated budget."
    },
    {
      "requirement_id": "REQ-TIME-CHRONOLOGY",
      "requirement_type": "TEMPORAL",
      "claim_extracted": "Start: 2026-12-15 09:30, End: 2026-12-16 17:30",
      "evidence_retrieved": "Duration = 32 hours across 2 days",
      "verdict": "VERIFIED_PASS",
      "confidence": 1.0,
      "explanation": "End time succeeds start time."
    },
    {
      "requirement_id": "REQ-VENUE-CAPACITY",
      "requirement_type": "PHYSICAL_BOUND",
      "claim_extracted": "Venue: Kalam Auditorium, Expected Attendees: 150",
      "evidence_retrieved": "Kalam Auditorium seating capacity = 220",
      "verdict": "VERIFIED_PASS",
      "confidence": 0.95,
      "explanation": "Expected attendees (150) within safe occupancy threshold (220)."
    },
    {
      "requirement_id": "REQ-SAFETY-HIGH-RISK",
      "requirement_type": "CONDITIONAL_SAFETY",
      "claim_extracted": "Category: Technical, Description mentions drone flight trials",
      "evidence_retrieved": "Institutional Safety Policy Section 4.2 requires physical netting for indoor flight",
      "verdict": "FLAGGED_WARNING",
      "confidence": 0.82,
      "explanation": "Safety logistics section does not mention containment netting despite drone flight."
    }
  ],
  "recommendation_to_hod": "Require coordinator to confirm indoor flight safety enclosure prior to final approval."
}
```

### 10.3 Required Minimal Schema Extensions (For Future Implementation)
To persist verifier outcomes without corrupting core tables, a single auxiliary model can be linked:
```python
class ProposalVerificationReport(models.Model):
    proposal = models.OneToOneField(EventProposal, on_delete=models.CASCADE, related_name='verification_report')
    overall_verdict = models.CharField(max_length=30) # PASS, WARNING, FAIL, ABSTAIN
    confidence_score = models.FloatField()
    report_json = models.JSONField(help_text="Detailed requirement evaluation breakdown")
    execution_latency_ms = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
```

---

## 11. Synthetic Dataset Requirements for Research Evaluation

Because real university event proposals contain sensitive budget figures, vendor quotations, and student personal identifiers, the research paper will require a **controlled synthetic evaluation benchmark**.

### 11.1 Controlled Defect Taxonomy for Synthetic Proposals

| Defect Category | Failure Mode / Injected Error | Mathematical / Semantic Definition | Target Verifier Component |
|---|---|---|---|
| **D1: Numerical Contradiction** | Line items do not sum to total | $\sum \text{LineItems}_i \neq \text{estimated\_budget}$ | Symbolic arithmetic solver |
| **D2: Inverted Temporal Order** | Event concludes before it begins | $\text{end\_time} \le \text{start\_time}$ | Temporal constraint evaluator |
| **D3: Historical Scheduling** | Event scheduled in the past | $\text{start\_time} < \text{submission\_timestamp}$ | Temporal constraint evaluator |
| **D4: Venue Collision** | Overlapping booking at same venue | $\text{Overlaps}(\text{ProposedInterval}, \text{ExistingInterval}) \land \text{Sim}(\text{Venue}_A, \text{Venue}_B) \ge 0.8$ | Relational collision detector |
| **D5: Category-Objective Mismatch** | Text content contradicts category | Semantic similarity $\cos(\vec{E}_{\text{objectives}}, \vec{E}_{\text{category}}) < \tau$ | NLI / Sentence embedding model |
| **D6: Safety Policy Omission** | High crowd / physical activity lacks safety | $\text{Attendees} > 200 \land \text{len}(\text{safety\_logistics}) < 20$ | Conditional NLI rule check |
| **D7: Department Budget Exceeded** | Requested budget exceeds cap | $\text{estimated\_budget} > \text{DeptCap}_{\text{category}}$ | Symbolic bound checker |
| **D8: Ungrounded Speaker Claim** | Celebrity speaker claimed without proof | External VIP named with no supporting quotation PDF | Cross-document retrieval verifier |

### 11.2 Benchmark Generation Recipe
Using the verified 26-field schema of `EventProposal`:
1. Generate **100 seed valid proposals** across the 6 implemented categories (`technical`, `hackathon`, `cultural`, `workshop`, `seminar`, `sports`) and 4 departments.
2. Inject controlled defects from categories D1–D8 at parameterized error rates (e.g., 10% arithmetic defects, 15% temporal defects, 15% safety omissions, 10% multi-defect combinations).
3. Evaluate the verifier on **Precision, Recall, F1-Score, Abstention Rate, and Verification Latency** across defect classes.

---

## 12. Verified Limitations of Current System

The following weaknesses are confirmed through direct code inspection and delineate the boundary between existing engineering and prospective research:

1. **Unstructured Free-Text Storage:** Fields such as `schedule_agenda`, `budget_breakdown`, `equipment_facilities`, and `safety_logistics` are stored as unconstrained `TextField` blocks. There is no sub-field JSON schema or structured table to isolate line items.
2. **Absence of Domain Truth Data:** CampusPulse stores no master registry of physical campus rooms, their seating capacities, or fire codes. Any venue verification must rely on external ground truth injected at test time.
3. **Broad Error Catching in Views:** View controllers (`views.py:1463–1539`) wrap model creation in broad `try-except Exception as e:` blocks, masking validation failures and converting parsing exceptions into generic UI error strings.
4. **Lack of Concurrency Locking on Proposal Approval:** Multiple HOD requests executed simultaneously on the same proposal can trigger duplicate event creation because `views.py:1865` does not employ `select_for_update()` on `EventProposal`.

---

## 13. Missing Information & Research Prerequisites

The following operational details cannot be extracted from the repository source code and must be defined as research assumptions in the paper:
- **Institutional Policy Rulebook:** The exact financial delegation thresholds (e.g., maximum budget a department HOD can approve without Dean approval) are not codified in the repository.
- **Venue Master Table:** Floor plans, capacities, and AV equipment inventories for campus auditoriums are absent.
- **Academic Calendar Schedule:** University semester term dates, examination weeks, and public holidays are not present in the database.

---

## 14. Source Code Evidence Register

Every technical claim in this document is traceable to the source files and line ranges in the pinned repository (`main` branch):

| Claim / Subsystem Component | File Path | Line Range | Verified Behavioral Fact | Evidence Classification |
|---|---|---|---|---|
| `EventProposal` Model Schema | `campuspulse_app/models.py` | Lines 387–467 | 26 relational fields, 8 status choices, relationships to User, Department, Category, Event. | Verified from Source |
| Proposal Comments Schema | `campuspulse_app/models.py` | Lines 469–480 | Discussion thread linking author, proposal, text, timestamp. | Verified from Source |
| Coordinator View Security | `campuspulse_app/views.py` | Lines 62–69 | Role gate decorator `@coordinator_required`. | Verified from Source |
| HOD View Security | `campuspulse_app/views.py` | Lines 72–79 | Role gate decorator `@hod_required`. | Verified from Source |
| Proposal Create Handler | `campuspulse_app/views.py` | Lines 1424–1545 | Form parsing, completeness checks, DRAFT vs SUBMITTED status routing. | Verified from Source |
| Proposal Detail Handler | `campuspulse_app/views.py` | Lines 1548–1569 | Gating access strictly to coordinator, assigned HOD, or admin. | Verified from Source |
| Proposal Edit Handler | `campuspulse_app/views.py` | Lines 1571–1683 | Blocks editing if not DRAFT/REVISION_REQUESTED/REJECTED. | Verified from Source |
| Proposal Submit Handler | `campuspulse_app/views.py` | Lines 1685–1725 | Transitions DRAFT $\to$ SUBMITTED or REVISION $\to$ RESUBMITTED; notifies HOD. | Verified from Source |
| Proposal Comment Handler | `campuspulse_app/views.py` | Lines 1727–1768 | Dual-party messaging between coordinator and HOD. | Verified from Source |
| Proposal DOCX Generator View | `campuspulse_app/views.py` | Lines 1770–1788 | Compiles binary `.docx` prior-approval document for administrative signatures. | Verified from Source |
| HOD Review Handler | `campuspulse_app/views.py` | Lines 1838–2004 | Enforces department isolation, self-approval ban, and handles Approve, Reject, Revise. | Verified from Source |
| Self-Approval Ban Logic | `campuspulse_app/views.py` | Lines 1850–1853 | Prohibits coordinator from approving their own event proposal. | Verified from Source |
| Event Instantiation on Approval | `campuspulse_app/views.py` | Lines 1879–1899 | Auto-creates `Event(status='PUBLISHED')` inheriting proposal data. | Verified from Source |
| Mandatory Rejection Reason | `campuspulse_app/views.py` | Lines 1931–1934 | Mandates non-empty rejection explanation text. | Verified from Source |
| Mandatory Revision Notes | `campuspulse_app/views.py` | Lines 1966–1969 | Mandates actionable revision notes text. | Verified from Source |
| Formal DOCX Generator Engine | `campuspulse_app/services/docx_proposal.py` | Lines 26–289 | Formats metadata tables, objectives, agenda, budget table, and dual signature blocks. | Verified from Source |
| AI Client Implementation | `campuspulse_app/services/gemini.py` | Lines 12–360 | Implements OpenRouter / Gemini API client; lacks proposal verification methods. | Verified from Source |
| Similarity & Conflict Detector | `campuspulse_app/services/similarity.py` | Lines 14–103 | Implements `SequenceMatcher` and Jaccard similarity; not connected to proposal pipeline. | Verified from Source |
| URL Routing Configurations | `campuspulse_project/urls.py` | Lines 50–62 | Route mappings for coordinator and HOD proposal views. | Verified from Source |

---

*This technical foundation document is compiled and verified from direct code analysis of the CampusPulse repository and serves as an evidence-grounded baseline for subsequent research problem formulation, verifier architecture design, and synthetic benchmark dataset construction.*
