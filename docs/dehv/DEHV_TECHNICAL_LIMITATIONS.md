# DEHV Technical Limitations & Production Boundaries

## 1. Scope & Purpose
The integration of DEHV into CampusPulse bridges formal neuro-symbolic research and real-world web engineering. This document clearly articulates the technical limitations, operational boundaries, and architectural trade-offs of the current implementation.

---

## 2. Synthetic Policy Demonstrator Set
The 15 baseline institutional policies (`R01` through `R15`) are derived from the DEHV synthetic research benchmark.
- **Demonstration Nature**: These policies serve as a concrete, functional demonstrator of the four-valued logic, interval arithmetic, temporal verification, and DAG prerequisite propagation engines.
- **Customization Required for Production Use**: While fully functional out of the box, real-world educational institutions will need to adjust parameter thresholds (e.g. fire safety ratios, budget limits, lead time requirements) via the Admin Policy Dashboard to reflect their specific administrative regulations.

---

## 3. Real-World Evidence vs. Benchmark Datasets
- **Research Benchmark**: In the experimental research environment, evidence was ingested from pre-annotated synthetic JSON datasets with explicit gold-standard ground truths.
- **Production Web Application**: In CampusPulse, evidence is extracted dynamically from two sources:
  1. *Native proposal fields* (e.g. event dates, expected attendees, itemized budget, venue type).
  2. *User-submitted `ProposalEvidence` records* (e.g. uploaded certificates, safety plans, external clearances).
- **Limitation**: Unstructured binary attachments (e.g. raw scanned PDF permits) are currently verified via coordinator-entered metadata and structured assertions. An automated OCR/document parser can be attached as a future enhancement.

---

## 4. Semantic Verification & Neural Inference
DEHV incorporates two semantic verification modes:
1. **Calibrated Lexical Verifier (`calibrated_lexical`)**:
   - Zero-dependency, ultra-fast (<1ms) heuristic matcher.
   - Evaluates token overlap, paraconsistent negation indicators, and institutional sentiment keywords.
   - **Limitation**: Cannot capture complex pragmatic nuances or deep semantic contradictions that lack surface lexical cues.
2. **Genuine Neural NLI Mode (`genuine_nli`)**:
   - Evaluates premise-hypothesis textual entailment using pre-trained Transformer cross-encoders (`cross-encoder/nli-deberta-v3-small` or `roberta-large-mnli`).
   - **Limitation**: Requires PyTorch and HuggingFace Transformers. On CPU-only servers, neural inference introduces a 200–800ms latency per check and requires ~500MB of RAM. The system gracefully falls back to `calibrated_lexical` when PyTorch is not installed.

---

## 5. Paraconsistency & Human-in-the-Loop Governance
- **No Automatic Decision Overrides**: DEHV is strictly a **decision-support advisory system**. It never automatically marks an event proposal as `APPROVED` or `REJECTED`.
- **Reasoning Behind Paraconsistency**: When conflicting evidence is discovered (e.g. one department officer asserts room capacity is 200, while a fire safety audit states 150), standard systems either crash, take an arbitrary guess, or default to an error. DEHV isolates the contradiction as Belnap state $\text{BOTH}$ (`CONFLICTING`) and presents the exact conflicting provenance to the HOD for human adjudication.
- **Human Authority**: The Head of Department retains unconstrained institutional authority to approve or reject any proposal regardless of DEHV advisory findings.
