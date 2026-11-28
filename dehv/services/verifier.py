"""
Core DEHV Verification Engine for CampusPulse.
Executes dependency-aware forward propagation over institutional policies,
extracting multi-source evidence and resolving verdicts under incomplete and conflicting records.
"""

import time
from typing import Dict, List, Any, Optional, Tuple
from django.utils import timezone
from django.db import models, transaction

from dehv.models import (
    InstitutionalPolicy, PolicyDependency, ProposalEvidence,
    VerificationRun, VerificationResult, VerificationState, BelnapState,
    EvidenceType
)
from dehv.services.dependency_graph import DependencyGraphManager
from dehv.services.evidence import EvidenceExtractor
from dehv.services.numerical import NumericalVerifier
from dehv.services.temporal import TemporalVerifier
from dehv.services.semantic import RefinedSemanticVerifier
from dehv.services.applicability import ApplicabilityEvaluator
from dehv.services.propagation import UncertaintyPropagator
from dehv.services.provenance import ProvenanceManager, ProvenanceRecord
from dehv.services.reporting import CoordinatorSuggestionsGenerator


class DEHVVerifier:
    """
    Production-grade verification engine integrating neuro-symbolic reasoning
    into CampusPulse institutional proposal workflows.
    """

    def __init__(
        self,
        semantic_verifier: Optional[RefinedSemanticVerifier] = None,
        semantic_mode: str = "calibrated_lexical"
    ):
        self.semantic_mode = semantic_mode
        self.semantic_verifier = semantic_verifier or RefinedSemanticVerifier(engine_type=semantic_mode)

    def verify_proposal(
        self,
        proposal,
        user=None,
        persist: bool = True
    ) -> Tuple[VerificationRun, List[VerificationResult]]:
        """
        Executes complete verification pipeline on an EventProposal instance.
        """
        t_start = time.perf_counter()

        # 1. Fetch applicable policies from DB
        dept = proposal.department
        category = proposal.category

        policies_qs = InstitutionalPolicy.objects.filter(is_active=True)
        # Filter by department: either matches proposal dept or applies to all (empty set)
        if dept:
            policies_qs = policies_qs.filter(
                models_q := (
                    models.Q(applicable_departments__isnull=True) |
                    models.Q(applicable_departments=dept)
                )
            ).distinct()
        if category:
            policies_qs = policies_qs.filter(
                models.Q(applicable_categories__isnull=True) |
                models.Q(applicable_categories=category)
            ).distinct()

        policies_list = list(policies_qs.prefetch_related('upstream_dependencies', 'downstream_dependencies'))

        # If database has zero policies configured, initialize demonstration set
        if not policies_list:
            from dehv.services.seed_policies import SeedDemonstrationPolicies
            SeedDemonstrationPolicies.seed_demo_policies()
            policies_list = list(InstitutionalPolicy.objects.filter(is_active=True))

        # Build policy dictionaries for DAG manager
        policy_dicts = []
        for p in policies_list:
            deps = list(
                PolicyDependency.objects.filter(child_policy=p).values_list('parent_policy__policy_id', flat=True)
            )
            policy_dicts.append({
                "policy_id": p.policy_id,
                "requirement_id": p.policy_id,
                "name": p.name,
                "category": p.category,
                "rule_type": p.rule_type,
                "parameters": p.parameters or {},
                "dependencies": deps,
                "policy_obj": p,
            })

        graph_mgr = DependencyGraphManager(policy_dicts)
        topological_order = graph_mgr.get_topological_order()

        # 2. Extract supporting evidence records from DB
        evidence_records = list(
            ProposalEvidence.objects.filter(proposal=proposal).order_by('created_at')
        )

        sponsor_state, sponsor_refs, sponsor_amounts = EvidenceExtractor.extract_sponsor_records(evidence_records)
        finance_state, finance_refs = EvidenceExtractor.extract_finance_records(evidence_records)
        registry_state, registry_refs = EvidenceExtractor.extract_registry_records(evidence_records)
        release_state, release_refs = EvidenceExtractor.extract_release_records(evidence_records)
        speaker_state, speaker_refs = EvidenceExtractor.extract_speaker_records(evidence_records)
        travel_state, travel_refs = EvidenceExtractor.extract_travel_records(evidence_records)
        capacities, capacity_refs = EvidenceExtractor.extract_venue_capacities(evidence_records)
        booking_snapshots, booking_refs = EvidenceExtractor.extract_booking_records(evidence_records)

        # Department cap
        dept_code = dept.code if dept else "GENERAL"
        dept_cap, cap_refs = EvidenceExtractor.extract_department_caps(evidence_records, dept_code)

        # Context dictionary for inter-requirement facts
        context: Dict[str, Any] = {
            "sponsor_state": sponsor_state,
            "finance_state": finance_state,
            "registry_state": registry_state,
            "release_state": release_state,
            "speaker_state": speaker_state,
            "travel_state": travel_state,
            "dept_cap": dept_cap,
            "capacities": capacities,
            "booking_snapshots": booking_snapshots,
        }

        # Proposal dictionary for standardized access
        proposal_dict = {
            "title": proposal.title,
            "objectives": proposal.objectives or "",
            "description": proposal.description or "",
            "expected_attendees": proposal.expected_attendees or 0,
            "proposed_date": proposal.proposed_date,
            "start_time": proposal.start_time,
            "end_time": proposal.end_time,
            "venue": proposal.venue or "",
            "schedule_agenda": proposal.schedule_agenda or "",
            "speakers_guests": proposal.speakers_guests or "",
            "estimated_budget": float(proposal.estimated_budget or 0.0),
            "budget_breakdown": proposal.budget_breakdown or "",
            "safety_logistics": proposal.safety_logistics or "",
            "additional_notes": proposal.additional_notes or "",
            "submitted_at": proposal.submitted_at or proposal.created_at,
            "category_slug": proposal.category.slug if proposal.category else "general",
        }

        provenance_results: List[ProvenanceRecord] = []
        policy_map = {p["policy_id"]: p for p in policy_dicts}

        # 3. Forward topological propagation
        for req_id in topological_order:
            t0 = time.perf_counter()
            pol_info = policy_map.get(req_id)
            if not pol_info:
                continue

            pol_name = pol_info["name"]
            pol_cat = pol_info["category"]
            rule_type = pol_info["rule_type"]
            params = pol_info["parameters"]
            deps = graph_mgr.get_dependencies(req_id)

            # Evaluate Applicability
            app_state, app_refs, app_expl = ApplicabilityEvaluator.evaluate_applicability(
                req_id, proposal_dict, context, params
            )
            context[f"{req_id}_applicability"] = app_state

            if app_state == BelnapState.FALSE:
                dt_ms = (time.perf_counter() - t0) * 1000.0
                rec = ProvenanceManager.build_provenance_trace(
                    proposal_id=proposal.id,
                    req_id=req_id,
                    req_name=pol_name,
                    category=pol_cat,
                    state=VerificationState.NOT_APPLICABLE,
                    evidence_refs=app_refs,
                    derived_facts={"applicability": "FALSE"},
                    relevant_deps=deps,
                    explanation=app_expl,
                    suggested_action="",
                    execution_time_ms=dt_ms
                )
                provenance_results.append(rec)
                continue

            # Evaluate Local Rule
            state, ev_refs, derived_facts, expl, action = self._evaluate_rule(
                req_id=req_id,
                pol_name=pol_name,
                rule_type=rule_type,
                params=params,
                proposal=proposal,
                proposal_dict=proposal_dict,
                app_state=app_state,
                context=context,
                evidence_records=evidence_records,
                sponsor_state=sponsor_state, sponsor_refs=sponsor_refs,
                finance_state=finance_state, finance_refs=finance_refs,
                registry_state=registry_state, registry_refs=registry_refs,
                release_state=release_state, release_refs=release_refs,
                speaker_state=speaker_state, speaker_refs=speaker_refs,
                travel_state=travel_state, travel_refs=travel_refs,
                dept_cap=dept_cap, cap_refs=cap_refs,
                capacities=capacities, capacity_refs=capacity_refs,
                booking_snapshots=booking_snapshots, booking_refs=booking_refs
            )

            dt_ms = (time.perf_counter() - t0) * 1000.0
            rec = ProvenanceManager.build_provenance_trace(
                proposal_id=proposal.id,
                req_id=req_id,
                req_name=pol_name,
                category=pol_cat,
                state=state,
                evidence_refs=ev_refs,
                derived_facts=derived_facts,
                relevant_deps=deps,
                explanation=expl,
                suggested_action=action,
                execution_time_ms=dt_ms
            )
            provenance_results.append(rec)

        total_ms = (time.perf_counter() - t_start) * 1000.0

        # Calculate counts
        counts = {
            "COMPLIANT": sum(1 for r in provenance_results if r.state == VerificationState.COMPLIANT),
            "NON_COMPLIANT": sum(1 for r in provenance_results if r.state == VerificationState.NON_COMPLIANT),
            "UNKNOWN": sum(1 for r in provenance_results if r.state == VerificationState.UNKNOWN),
            "CONFLICTING": sum(1 for r in provenance_results if r.state == VerificationState.CONFLICTING),
            "NOT_APPLICABLE": sum(1 for r in provenance_results if r.state == VerificationState.NOT_APPLICABLE),
        }

        # Summary verdict text
        if counts["NON_COMPLIANT"] > 0:
            summary = "ACTION REQUIRED: Proposal contains policy violations."
        elif counts["CONFLICTING"] > 0:
            summary = "ACTION REQUIRED: Multi-source administrative records in conflict."
        elif counts["UNKNOWN"] > 0:
            summary = "INCOMPLETE: Supporting documentation or evidence missing."
        else:
            summary = "ADVISORY PASS: All applicable requirements verified."

        if not persist:
            run = VerificationRun(
                proposal=proposal,
                verified_by=user,
                run_timestamp=timezone.now(),
                policy_version_snapshot=1,
                semantic_mode=self.semantic_mode,
                semantic_status=self.semantic_verifier.method_id,
                summary_verdict=summary,
                total_checks=len(provenance_results),
                compliant_count=counts["COMPLIANT"],
                non_compliant_count=counts["NON_COMPLIANT"],
                unknown_count=counts["UNKNOWN"],
                conflicting_count=counts["CONFLICTING"],
                not_applicable_count=counts["NOT_APPLICABLE"],
                is_current=True,
                total_execution_ms=total_ms
            )
            results = [
                VerificationResult(
                    verification_run=run,
                    policy=policy_map.get(r.requirement_id, {}).get("policy_obj"),
                    requirement_id=r.requirement_id,
                    requirement_name=r.requirement_name,
                    category=r.category,
                    state=r.state,
                    is_applicable=r.is_applicable,
                    explanation=r.explanation,
                    suggested_action=r.suggested_action,
                    evidence_refs=r.evidence_refs,
                    derived_facts=r.derived_facts,
                    relevant_dependencies=r.relevant_dependencies,
                    missing_evidence=r.missing_evidence,
                    conflicting_evidence=r.conflicting_evidence,
                    execution_time_ms=r.execution_time_ms
                ) for r in provenance_results
            ]
            return run, results

        # Persist to database inside atomic transaction
        with transaction.atomic():
            # Mark previous runs as not current
            VerificationRun.objects.filter(proposal=proposal, is_current=True).update(is_current=False)

            run = VerificationRun.objects.create(
                proposal=proposal,
                verified_by=user,
                run_timestamp=timezone.now(),
                policy_version_snapshot=max([p["policy_obj"].version for p in policy_dicts] or [1]),
                semantic_mode=self.semantic_mode,
                semantic_status=self.semantic_verifier.method_id,
                summary_verdict=summary,
                total_checks=len(provenance_results),
                compliant_count=counts["COMPLIANT"],
                non_compliant_count=counts["NON_COMPLIANT"],
                unknown_count=counts["UNKNOWN"],
                conflicting_count=counts["CONFLICTING"],
                not_applicable_count=counts["NOT_APPLICABLE"],
                is_current=True,
                total_execution_ms=total_ms
            )

            results_to_create = []
            for r in provenance_results:
                pol_obj = policy_map.get(r.requirement_id, {}).get("policy_obj")
                results_to_create.append(
                    VerificationResult(
                        verification_run=run,
                        policy=pol_obj,
                        requirement_id=r.requirement_id,
                        requirement_name=r.requirement_name,
                        category=r.category,
                        state=r.state,
                        is_applicable=r.is_applicable,
                        explanation=r.explanation,
                        suggested_action=r.suggested_action,
                        evidence_refs=r.evidence_refs,
                        derived_facts=r.derived_facts,
                        relevant_dependencies=r.relevant_dependencies,
                        missing_evidence=r.missing_evidence,
                        conflicting_evidence=r.conflicting_evidence,
                        execution_time_ms=r.execution_time_ms
                    )
                )
            created_results = VerificationResult.objects.bulk_create(results_to_create)

        return run, created_results

    def _evaluate_rule(
        self,
        req_id: str,
        pol_name: str,
        rule_type: str,
        params: Dict[str, Any],
        proposal,
        proposal_dict: Dict[str, Any],
        app_state: BelnapState,
        context: Dict[str, Any],
        evidence_records: List[ProposalEvidence],
        sponsor_state, sponsor_refs,
        finance_state, finance_refs,
        registry_state, registry_refs,
        release_state, release_refs,
        speaker_state, speaker_refs,
        travel_state, travel_refs,
        dept_cap, cap_refs,
        capacities, capacity_refs,
        booking_snapshots, booking_refs
    ) -> Tuple[VerificationState, List[str], Dict[str, Any], str, str]:
        """
        Solves local rule predicate using domain solvers and returns:
        (state, evidence_refs, derived_facts, explanation, suggested_action)
        """
        action = CoordinatorSuggestionsGenerator.get_action_for_requirement(req_id)

        # R01: Budget Itemization Consistency
        if req_id == "R01" or rule_type == "BUDGET_ITEMIZATION":
            b_state, gross, items_sum = NumericalVerifier.verify_budget_itemization(
                proposal_dict["estimated_budget"], proposal_dict["budget_breakdown"]
            )
            valid = (b_state == BelnapState.TRUE)
            context["R01_valid"] = valid
            state = VerificationState.COMPLIANT if valid else VerificationState.NON_COMPLIANT
            refs = ["estimated_budget", "budget_breakdown"]
            facts = {"gross_budget": gross, "itemized_sum": items_sum, "delta": abs(gross - items_sum)}
            if valid:
                expl = f"Itemized breakdown (INR {items_sum:,.2f}) matches declared gross budget (INR {gross:,.2f})."
                action = ""
            else:
                expl = f"Itemized sum (INR {items_sum:,.2f}) differs from declared gross budget (INR {gross:,.2f}). Discrepancy: INR {abs(gross - items_sum):,.2f}."
            return state, refs, facts, expl, action

        # R02: Event Time Validity (End strictly after Start)
        if req_id == "R02" or rule_type == "EVENT_TIME_VALIDITY":
            b_state = TemporalVerifier.verify_end_after_start(
                proposal_dict["start_time"], proposal_dict["end_time"]
            )
            valid = (b_state == BelnapState.TRUE)
            context["R02_valid"] = valid
            state = VerificationState.COMPLIANT if valid else VerificationState.NON_COMPLIANT
            refs = ["start_time", "end_time"]
            facts = {"valid_interval": valid}
            if valid:
                expl = "Scheduled end time occurs strictly after start time."
                action = ""
            else:
                expl = "Scheduled end time occurs before or at the start time."
            return state, refs, facts, expl, action

        # R03: Event Chronology (Start >= Submission)
        if req_id == "R03" or rule_type == "EVENT_CHRONOLOGY":
            b_state = TemporalVerifier.verify_start_after_submission(
                proposal_dict["start_time"], proposal_dict["submitted_at"]
            )
            valid = (b_state == BelnapState.TRUE)
            state = VerificationState.COMPLIANT if valid else VerificationState.NON_COMPLIANT
            refs = ["start_time", "submitted_at"]
            facts = {"valid_chronology": valid}
            if valid:
                expl = "Event date is scheduled in advance of submission."
                action = ""
            else:
                expl = "Proposed event date is scheduled in the past relative to proposal submission."
            return state, refs, facts, expl, action

        # R04: Venue Availability & Collision
        if req_id == "R04" or rule_type == "VENUE_COLLISION":
            r02_valid = context.get("R02_valid", True)
            b_state, desc = TemporalVerifier.verify_venue_booking_collision(
                proposal_dict["start_time"], proposal_dict["end_time"],
                proposal_dict["venue"], booking_snapshots, r02_valid
            )
            refs = ["start_time", "end_time", "venue"] + booking_refs
            facts = {"collision_details": desc, "snapshots_checked": len(booking_snapshots)}
            if b_state == BelnapState.TRUE:
                return VerificationState.COMPLIANT, refs, facts, "No overlapping bookings detected in venue reservation snapshots.", ""
            elif b_state == BelnapState.FALSE:
                return VerificationState.NON_COMPLIANT, refs, facts, desc, action
            else:
                return VerificationState.UNKNOWN, refs, facts, desc, "Upload authorized venue reservation snapshot."

        # R05: Semantic Consistency
        if req_id == "R05" or rule_type == "SEMANTIC_CONSISTENCY":
            premise = f"{proposal_dict['title']}. {proposal_dict['objectives']} {proposal_dict['description']}"
            attached_texts = [r.text_value for r in evidence_records if r.evidence_type == EvidenceType.AGENDA]
            b_state, conf, meta = self.semantic_verifier.verify_premise_hypothesis(
                premise=premise,
                category_slug=proposal_dict["category_slug"],
                attached_records=attached_texts
            )
            refs = ["objectives", "description", "category"]
            facts = {"confidence": conf, "metadata": meta}
            if b_state == BelnapState.TRUE:
                return VerificationState.COMPLIANT, refs, facts, f"Stated objectives match '{proposal_dict['category_slug']}' category (confidence: {conf:.2f}).", ""
            elif b_state == BelnapState.FALSE:
                return VerificationState.NON_COMPLIANT, refs, facts, f"Objectives contradict '{proposal_dict['category_slug']}' category (confidence: {conf:.2f}).", action
            elif b_state == BelnapState.CONFLICTING:
                return VerificationState.CONFLICTING, refs, facts, "Conflicting category signals between objectives and attached agenda records.", action
            else:
                return VerificationState.UNKNOWN, refs, facts, "Insufficient semantic evidence to confirm category match.", action

        # R06: Crowd Safety Requirements
        if req_id == "R06" or rule_type == "CROWD_SAFETY":
            refs = ["expected_attendees", "safety_logistics"]
            safety = proposal_dict["safety_logistics"].strip()
            if not safety:
                return VerificationState.UNKNOWN, refs, {"plan_present": False}, "Attendance exceeds 200; crowd safety and logistics plan is missing.", action
            return VerificationState.COMPLIANT, refs, {"plan_present": True}, "Crowd safety and logistics plan verified.", ""

        # R07: Department Budget Limits
        if req_id == "R07" or rule_type == "DEPARTMENT_BUDGET_CAP":
            gross = proposal_dict["estimated_budget"]
            refs = ["estimated_budget"] + cap_refs
            facts = {"gross_budget": gross, "department_cap": dept_cap}
            if gross <= dept_cap:
                return VerificationState.COMPLIANT, refs, facts, f"Budget (INR {gross:,.2f}) is within departmental cap (INR {dept_cap:,.2f}).", ""
            else:
                return VerificationState.NON_COMPLIANT, refs, facts, f"Budget (INR {gross:,.2f}) exceeds departmental cap (INR {dept_cap:,.2f}).", action

        # R08: External Speaker Confirmation
        if req_id == "R08" or rule_type == "EXTERNAL_SPEAKER_CONFIRMATION":
            refs = ["speakers_guests"] + speaker_refs
            context["R08_refs"] = refs
            if speaker_state == BelnapState.TRUE:
                return VerificationState.COMPLIANT, refs, {}, "External speaker confirmation letter verified.", ""
            elif speaker_state == BelnapState.FALSE:
                return VerificationState.NON_COMPLIANT, refs, {}, "External speaker declined or cancelled attendance.", action
            elif speaker_state == BelnapState.CONFLICTING:
                return VerificationState.CONFLICTING, refs, {}, "Conflicting speaker records (corroborating and declining records found).", action
            return VerificationState.UNKNOWN, refs, {}, "External speaker declared, but confirmation record is missing.", action

        # R09: Venue Capacity
        if req_id == "R09" or rule_type == "VENUE_CAPACITY":
            att = proposal_dict["expected_attendees"]
            b_state = NumericalVerifier.evaluate_venue_capacity(att, capacities)
            refs = ["expected_attendees", "venue"] + capacity_refs
            facts = {"attendees": att, "capacities": capacities}
            if b_state == BelnapState.TRUE:
                return VerificationState.COMPLIANT, refs, facts, f"Expected attendance ({att}) is within venue capacity ({max(capacities)}).", ""
            elif b_state == BelnapState.FALSE:
                return VerificationState.NON_COMPLIANT, refs, facts, f"Expected attendance ({att}) exceeds venue capacity ({min(capacities)}).", action
            elif b_state == BelnapState.CONFLICTING:
                return VerificationState.CONFLICTING, refs, facts, f"Conflicting venue capacity records: {capacities}.", action
            return VerificationState.UNKNOWN, refs, facts, "No verified venue capacity records found for this venue.", action

        # R10: Sponsorship Confirmation
        if req_id == "R10" or rule_type == "SPONSORSHIP_CONFIRMATION":
            claim = NumericalVerifier.parse_claimed_sponsorship(proposal_dict["additional_notes"])
            refs = ["additional_notes"] + sponsor_refs
            facts = {"claimed_sponsorship": claim, "evidence_state": str(sponsor_state)}
            if sponsor_state == BelnapState.TRUE:
                return VerificationState.COMPLIANT, refs, facts, f"Claimed sponsorship of INR {claim:,.2f} verified by sponsor record.", ""
            elif sponsor_state == BelnapState.FALSE:
                return VerificationState.NON_COMPLIANT, refs, facts, f"Claimed sponsorship of INR {claim:,.2f} rejected by sponsor.", action
            elif sponsor_state == BelnapState.CONFLICTING:
                return VerificationState.CONFLICTING, refs, facts, "Conflicting sponsorship evidence records.", action
            return VerificationState.UNKNOWN, refs, facts, f"Sponsorship of INR {claim:,.2f} claimed, but confirmation record is missing.", action

        # R11: Net Financial Approval Applicability
        if req_id == "R11" or rule_type == "NET_FINANCE_THRESHOLD":
            r01_valid = context.get("R01_valid", True)
            gross = proposal_dict["estimated_budget"]
            claim = NumericalVerifier.parse_claimed_sponsorship(proposal_dict["additional_notes"])
            thresh_val = params.get("threshold", 50000.0)

            thresh_state, feasible_net = NumericalVerifier.evaluate_net_expenditure_threshold(
                gross, r01_valid, claim, sponsor_state, thresh_val
            )
            context["net_threshold_state"] = thresh_state
            context["feasible_net"] = feasible_net
            refs = ["estimated_budget", "budget_breakdown", "additional_notes"] + sponsor_refs + finance_refs
            context["R11_refs"] = refs

            state = UncertaintyPropagator.resolve_implication_rule(thresh_state, finance_state)
            facts = {"threshold_state": str(thresh_state), "feasible_net": feasible_net, "finance_state": str(finance_state)}

            if state == VerificationState.COMPLIANT:
                expl = f"Net institutional expenditure requirement satisfied (Threshold state: {thresh_state}, Finance approval: {finance_state})."
                action = ""
            elif state == VerificationState.NON_COMPLIANT:
                expl = f"Net expenditure exceeds INR {thresh_val:,.2f}, and mandatory finance approval was denied."
            elif state == VerificationState.CONFLICTING:
                expl = "Contradictory evidence in sponsorship or financial approval records."
            else:
                if feasible_net:
                    expl = f"Sponsorship confirmation is missing. Feasible net expenditure ranges from INR {min(feasible_net):,.2f} to INR {max(feasible_net):,.2f}. Uncertainty preserved."
                else:
                    expl = "Budget itemization is inconsistent; net institutional expenditure cannot yet be determined."

            return state, refs, facts, expl, action

        # R12: Mandatory Finance Approval Verification
        if req_id == "R12" or rule_type == "FINANCE_APPROVAL_VERIFICATION":
            refs = context.get("R11_refs", []) + finance_refs
            context["R12_refs"] = refs
            state = UncertaintyPropagator.resolve_conditional_requirement(app_state, finance_state)
            facts = {"applicability": str(app_state), "finance_state": str(finance_state)}
            if state == VerificationState.COMPLIANT:
                expl = "Dean / Finance Office approval verified."
                action = ""
            elif state == VerificationState.NON_COMPLIANT:
                expl = "Dean / Finance Office approval denied."
            elif state == VerificationState.CONFLICTING:
                expl = "Contradictory finance approval records found."
            else:
                expl = "Dean / Finance Office approval required; record is missing."
            return state, refs, facts, expl, action

        # R13: Registered Approval Reference
        if req_id == "R13" or rule_type == "APPROVAL_REGISTRATION":
            refs = context.get("R12_refs", []) + registry_refs
            context["R13_refs"] = refs
            state = UncertaintyPropagator.resolve_conditional_requirement(app_state, registry_state)
            facts = {"applicability": str(app_state), "registry_state": str(registry_state)}
            if state == VerificationState.COMPLIANT:
                expl = "Finance approval registration reference verified in institutional registry."
                action = ""
            elif state == VerificationState.NON_COMPLIANT:
                expl = "Finance approval reference was rejected or unregistered."
            elif state == VerificationState.CONFLICTING:
                expl = "Contradictory registry entries for approval reference."
            else:
                expl = "Finance approval reference registration is required; record is missing."
            return state, refs, facts, expl, action

        # R14: Expenditure Release Authorization
        if req_id == "R14" or rule_type == "EXPENDITURE_RELEASE":
            refs = context.get("R13_refs", []) + release_refs
            state = UncertaintyPropagator.resolve_conditional_requirement(app_state, release_state)
            facts = {"applicability": str(app_state), "release_state": str(release_state)}
            if state == VerificationState.COMPLIANT:
                expl = "Expenditure release authorization verified."
                action = ""
            elif state == VerificationState.NON_COMPLIANT:
                expl = "Expenditure release authorization denied or withheld."
            elif state == VerificationState.CONFLICTING:
                expl = "Contradictory expenditure release records."
            else:
                expl = "Expenditure release authorization required; record is missing."
            return state, refs, facts, expl, action

        # R15: External Speaker Travel Clearance
        if req_id == "R15" or rule_type == "TRAVEL_CLEARANCE":
            refs = context.get("R08_refs", []) + travel_refs
            state = UncertaintyPropagator.resolve_conditional_requirement(app_state, travel_state)
            facts = {"applicability": str(app_state), "travel_state": str(travel_state)}
            if state == VerificationState.COMPLIANT:
                expl = "External guest speaker travel clearance verified."
                action = ""
            elif state == VerificationState.NON_COMPLIANT:
                expl = "Guest speaker travel clearance denied."
            elif state == VerificationState.CONFLICTING:
                expl = "Contradictory travel clearance records."
            else:
                expl = "Visiting guest speaker travel clearance required; record is missing."
            return state, refs, facts, expl, action

        # Fallback for unknown rule types
        return VerificationState.UNKNOWN, [], {}, f"Rule type '{rule_type}' solver not configured.", "Configure rule parameters in Admin dashboard."
