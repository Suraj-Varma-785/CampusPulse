# DEHV Integration Architecture

## 1. Executive Overview
The **DEHV (Dependency-Aware Neuro-Symbolic Verification of Institutional Event Proposals Under Incomplete and Conflicting Evidence)** engine has been integrated into the CampusPulse Django web application as a dedicated, modular Django app (`dehv`). 

DEHV acts as an intelligent, automated advisory layer that evaluates event proposals against institutional policies before and during Head of Department (HOD) review. It replaces naive single-value checks with a formal neuro-symbolic reasoning pipeline capable of paraconsistent multi-source reconciliation, interval arithmetic, temporal scheduling verification, and topological prerequisite gating.

```
                      +-----------------------------------+
                      |   Event Coordinator / Proposal    |
                      +-----------------------------------+
                                        | (Submit / Re-verify)
                                        v
+---------------------------------------------------------------------------------+
|                               DEHV Verification Engine                          |
|                                                                                 |
|  +--------------------+     +---------------------+     +--------------------+  |
|  | Evidence Extractor | --> | Applicability Check | --> | Moore Interval     |  |
|  | & Provenance Store |     | (R01-R15 Predicates)|     | Numerical Resolver |  |
|  +--------------------+     +---------------------+     +--------------------+  |
|            |                                                       |            |
|            v                                                       v            |
|  +--------------------+     +---------------------+     +--------------------+  |
|  | Belnap-Dunn Logic  | --> | Refined Semantic    | --> | DAG Prerequisite   |  |
|  | Multi-Source Merge |     | Verifier (NLI/Lex)  |     | & Uncertainty Gate |  |
|  +--------------------+     +---------------------+     +--------------------+  |
+---------------------------------------------------------------------------------+
                                        |
               +------------------------+------------------------+
               |                                                 |
               v                                                 v
+-----------------------------+                   +-----------------------------+
|    Coordinator Feedback     |                   |    HOD Review Dashboard     |
| - 5-State Status Cards      |                   | - Priority Review Order     |
| - Actionable Suggestions    |                   | - Evidence Audit Inspector  |
| - Pre-submission Advisory   |                   | - 1-Click Revision Notes    |
+-----------------------------+                   +-----------------------------+
```

---

## 2. Core Mathematical & Symbolic Foundations

### 2.1 Belnap–Dunn Four-Valued Logic ($\mathcal{B}_4$)
Real-world institutional proposals frequently suffer from incomplete records (missing certificates) or conflicting records (security claims capacity is 250 while the fire permit limits the room to 180). Standard two-valued Boolean logic collapses under conflict (principle of explosion). 

DEHV represents evidence truth values in the four-valued paraconsistent bilattice $\mathcal{B}_4$:
$$\mathcal{B}_4 = \{\text{NONE} (N), \text{TRUE} (T), \text{FALSE} (F), \text{BOTH} (B)\}$$
Where:
- $\text{NONE} (N)$: Incomplete information (no evidence submitted).
- $\text{TRUE} (T)$: Affirmative compliance established without dispute.
- $\text{FALSE} (F)$: Explicit non-compliance established without dispute.
- $\text{BOTH} (B)$: Conflicting evidence present (affirmative and negative evidence both asserted).

The logic supports two partial orderings:
1. **Truth Ordering ($\le_t$)**: $F \le_t N, B \le_t T$
2. **Knowledge / Information Ordering ($\le_k$)**: $N \le_k T, F \le_k B$

Bilattice operations:
- Conjunction ($\land_t$): $\min_t(p, q)$
- Disjunction ($\lor_t$): $\max_t(p, q)$
- Information Meet ($\land_k$): Consensus of shared information.
- Information Join ($\lor_k$): Accumulation of multi-source evidence. Adding contradictory evidence to $T$ produces $B$, isolating inconsistency without crash.

### 2.2 Moore Interval Arithmetic & Outcome Invariance
Financial items and attendance figures are often imprecise during proposal phases. DEHV represents quantities as closed intervals $[x_1, x_2] \in \mathbb{I}\mathbb{R}$:
$$[x_1, x_2] + [y_1, y_2] = [x_1 + y_1, x_2 + y_2]$$
$$[x_1, x_2] - [y_1, y_2] = [x_1 - y_2, x_2 - y_1]$$

**Outcome-Invariant Uncertainty Resolution**:
When a policy requires a net budget ceiling (e.g., Net $\le$ 50,000 INR), and expected sponsorship is unknown ($[0, \text{Gross}]$):
- If the entire feasible net budget interval $[\text{Net}_{\min}, \text{Net}_{\max}]$ lies below 50,000 INR, the requirement is decisively verified as `COMPLIANT`.
- If the entire interval lies strictly above 50,000 INR, it is decisively `NON_COMPLIANT`.
- Only when the threshold bifurcates the interval does DEHV report `UNKNOWN`.

### 2.3 Topological DAG Dependency Propagation
Institutional policies are not isolated; they form a Directed Acyclic Graph (DAG) of prerequisite requirements (e.g., Venue Safety R01 must pass before Equipment Approval R06 can be evaluated).

- **Cycle Detection**: Pure-Python 3-color DFS graph traversal detects any accidental cyclic dependencies during policy configuration.
- **Topological Sorting**: Kahn's algorithm computes execution order.
- **Paraconsistent Propagation**:
  - If a prerequisite policy $P$ evaluates to `NON_COMPLIANT`, child policies dependent on $P$ are marked `BLOCKED` or evaluated with propagated uncertainty.
  - If a prerequisite evaluates to `CONFLICTING`, child policies are gated with propagated `CONFLICTING` status to prevent unsafe approvals under contradictory foundations.

### 2.4 Refined Semantic Verification
Evaluates qualitative criteria (e.g., event descriptions, speaker vetting, safety plans):
1. **Calibrated Lexical Verifier (Default Production)**: Zero-dependency, domain-calibrated lexical matcher using token-overlap metrics, paraconsistent negation detection, and institutional sentiment thresholds. Ultra-fast (<1ms) and deterministic.
2. **Genuine NLI Mode**: Evaluates premise-hypothesis textual entailment via PyTorch / HuggingFace Transformers (`cross-encoder/nli-deberta-v3-small` or `roberta-large-mnli`), lazy-loaded only when requested and available.

---

## 3. Modular Django Architecture (`dehv/`)

```
campuspulse/dehv/
├── __init__.py
├── admin.py                    # Django Admin registration
├── apps.py                     # DehvConfig application configuration
├── forms.py                    # PolicyConfigForm, ProposalEvidenceForm
├── models.py                   # Relational ORM models
├── urls.py                     # URL routing
├── views.py                    # Admin, Coordinator, and HOD views
├── services/
│   ├── __init__.py
│   ├── applicability.py        # Predicates for R01-R15
│   ├── dependency_graph.py     # Pure-Python DAG & Kahn's topological sort
│   ├── evidence.py             # Evidence extractor & multi-source aggregator
│   ├── logic.py                # Belnap-Dunn B4 logic & bilattice algebra
│   ├── numerical.py            # Moore interval arithmetic & net resolution
│   ├── propagation.py          # Uncertainty & prerequisite gating
│   ├── provenance.py           # Verification audit trail & timestamps
│   ├── reporting.py            # Priority-sorted HOD & coordinator reports
│   ├── seed_policies.py        # Seed demonstration policies R01-R15
│   ├── semantic.py             # Calibrated lexical & NLI verifier
│   ├── temporal.py             # Chronological lead time & collision checks
│   └── verifier.py             # Main verification orchestrator
└── tests.py                    # Unit, interval, logic, DAG, and E2E scenario tests
```

---

## 4. Database Schema & Data Models

1. **`InstitutionalPolicy`**:
   - `policy_code` (unique, e.g., `R01`, `R11`), `title`, `description`, `category`, `severity` (`BLOCKING`, `WARNING`, `INFORMATIONAL`).
   - `parameters` (`JSONField` storing thresholds, lead times, required docs).
   - `is_active`, `version`, `created_at`, `updated_at`.
2. **`PolicyDependency`**:
   - `parent` (`ForeignKey` to `InstitutionalPolicy`).
   - `child` (`ForeignKey` to `InstitutionalPolicy`).
   - `strictness` (`HARD_BLOCK`, `SOFT_WARNING`).
3. **`ProposalEvidence`**:
   - `proposal` (`ForeignKey` to `EventProposal`).
   - `policy` (`ForeignKey` to `InstitutionalPolicy`).
   - `evidence_type` (`DOCUMENT`, `STRUCTURED_FIELD`, `CERTIFICATE`, `COMMUNICATION`, `NUMERICAL_RECORD`).
   - `source` (`COORDINATOR_INPUT`, `SYSTEM_METRIC`, `THIRD_PARTY`, `FACULTY_VETTING`).
   - `provenance` (Author, timestamp, reference URL/file).
   - `affirmative` (boolean: asserts compliance vs. asserts non-compliance).
   - `confidence` (0.0 to 1.0).
4. **`VerificationRun`**:
   - `proposal`, `triggered_by`, `status`, `summary_counts`, `execution_time_ms`, `created_at`.
5. **`VerificationResult`**:
   - `run`, `policy`, `state` (`COMPLIANT`, `NON_COMPLIANT`, `UNKNOWN`, `CONFLICTING`, `NOT_APPLICABLE`), `belnap_value`, `confidence`, `explanation`, `suggested_remedy`.
6. **`VerificationAuditLog`**:
   - Detailed immutable event log for compliance audits.

---

## 5. Non-Blocking Advisory Principle
DEHV operates under a strict **human-in-the-loop advisory model**:
- DEHV never autonomously modifies the core proposal status (e.g. `APPROVED` or `REJECTED`).
- Findings are rendered as structured decision-support intelligence for the HOD.
- HODs retain full discretion to approve, reject, or request revisions based on their institutional judgment, with one-click copying of DEHV corrective findings into their revision notes.
