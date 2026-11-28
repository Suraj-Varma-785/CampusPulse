"""
DEHV Views for CampusPulse.
Provides Admin Institutional Policy Management, Coordinator Proposal Verification,
Evidence Management, HOD Advisory Review Integration, and Verification Analytics.
"""

import json
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponseForbidden, HttpResponse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.db.models import Count, Q

from campuspulse_app.models import EventProposal, Department, Category, User, AuditLog
from campuspulse_app.views import admin_required
from dehv.models import (
    InstitutionalPolicy, PolicyDependency, ProposalEvidence,
    VerificationRun, VerificationResult, VerificationState,
    PolicyCategory, PolicySeverity, EvidenceType, EvidenceSource
)
from dehv.forms import PolicyConfigForm, ProposalEvidenceForm
from dehv.services.verifier import DEHVVerifier
from dehv.services.seed_policies import SeedDemonstrationPolicies
from dehv.services.reporting import HODReportGenerator, CoordinatorSuggestionsGenerator


# -------------------------------------------------------------------------
# Phase 5 & 12: Admin Institutional Policy Management & Verification Dashboard
# -------------------------------------------------------------------------

@admin_required
def policy_list_view(request):
    """
    Admin Institutional Policy Management Dashboard.
    Allows viewing, filtering, activating/deactivating, and seeding demo policies.
    """
    category_filter = request.GET.get('category', '').strip()
    status_filter = request.GET.get('status', '').strip()
    search_q = request.GET.get('q', '').strip()

    policies_qs = InstitutionalPolicy.objects.prefetch_related(
        'upstream_dependencies__parent_policy', 'downstream_dependencies__child_policy'
    ).all()

    if category_filter:
        policies_qs = policies_qs.filter(category=category_filter)
    if status_filter == 'active':
        policies_qs = policies_qs.filter(is_active=True)
    elif status_filter == 'inactive':
        policies_qs = policies_qs.filter(is_active=False)
    elif status_filter == 'demo':
        policies_qs = policies_qs.filter(is_demonstration=True)

    if search_q:
        policies_qs = policies_qs.filter(
            Q(policy_id__icontains=search_q) |
            Q(name__icontains=search_q) |
            Q(description__icontains=search_q) |
            Q(rule_type__icontains=search_q)
        )

    policies = list(policies_qs.order_by('policy_id'))

    # Quick action: Toggle active or load demonstration set
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'seed_demo':
            count = SeedDemonstrationPolicies.seed_demo_policies(activate_all=True)
            messages.success(request, f"Loaded {count} Demonstration Policies (Synthetic Research Configuration).")
            return redirect('dehv_policy_list')
        elif action == 'toggle_status':
            pol_id = request.POST.get('policy_id')
            pol = get_object_or_404(InstitutionalPolicy, policy_id=pol_id)
            pol.is_active = not pol.is_active
            pol.save()
            status_text = "activated" if pol.is_active else "deactivated"
            messages.info(request, f"Policy [{pol.policy_id}] {status_text}.")
            return redirect('dehv_policy_list')

    return render(request, 'dehv/policy_list.html', {
        'page_title': 'Institutional Policy Governance',
        'policies': policies,
        'categories': PolicyCategory.choices,
        'category_filter': category_filter,
        'status_filter': status_filter,
        'search_q': search_q,
        'total_policies': len(policies),
        'active_count': sum(1 for p in policies if p.is_active),
    })


@admin_required
def policy_create_view(request):
    """Admin create new institutional policy with schema validation."""
    if request.method == 'POST':
        form = PolicyConfigForm(request.POST)
        if form.is_valid():
            pol = form.save()
            messages.success(request, f"Policy [{pol.policy_id}] registered successfully.")
            return redirect('dehv_policy_list')
    else:
        form = PolicyConfigForm()

    return render(request, 'dehv/policy_form.html', {
        'page_title': 'Create Institutional Policy',
        'form': form,
        'is_edit': False,
    })


@admin_required
def policy_edit_view(request, policy_id):
    """Admin edit policy parameters, applicability, and severity."""
    policy = get_object_or_404(InstitutionalPolicy, policy_id=policy_id)

    if request.method == 'POST':
        form = PolicyConfigForm(request.POST, instance=policy)
        if form.is_valid():
            pol = form.save(commit=False)
            pol.version += 1
            pol.save()
            form.save_m2m()
            messages.success(request, f"Updated Policy [{pol.policy_id}] to Version {pol.version}.")
            return redirect('dehv_policy_list')
    else:
        form = PolicyConfigForm(instance=policy)

    dependencies = PolicyDependency.objects.filter(child_policy=policy).select_related('parent_policy')
    downstream = PolicyDependency.objects.filter(parent_policy=policy).select_related('child_policy')

    return render(request, 'dehv/policy_form.html', {
        'page_title': f'Configure Policy [{policy.policy_id}]',
        'form': form,
        'policy': policy,
        'dependencies': dependencies,
        'downstream': downstream,
        'is_edit': True,
    })


@admin_required
def verification_dashboard_view(request):
    """
    Admin Verification Management Dashboard.
    Provides live system statistics, run logs, missing evidence analytics,
    and semantic inference availability.
    """
    total_runs = VerificationRun.objects.count()
    verified_proposals_count = VerificationRun.objects.values('proposal').distinct().count()
    recent_runs = VerificationRun.objects.select_related('proposal', 'verified_by').order_by('-run_timestamp')[:25]

    # Non-compliant and unknown counts across current verification runs
    current_runs = VerificationRun.objects.filter(is_current=True)
    non_compliant_breakdown = (
        VerificationResult.objects.filter(verification_run__in=current_runs, state=VerificationState.NON_COMPLIANT)
        .values('requirement_id', 'requirement_name')
        .annotate(count=Count('id'))
        .order_by('-count')[:5]
    )
    unknown_breakdown = (
        VerificationResult.objects.filter(verification_run__in=current_runs, state=VerificationState.UNKNOWN)
        .values('requirement_id', 'requirement_name')
        .annotate(count=Count('id'))
        .order_by('-count')[:5]
    )
    conflicting_breakdown = (
        VerificationResult.objects.filter(verification_run__in=current_runs, state=VerificationState.CONFLICTING)
        .values('requirement_id', 'requirement_name')
        .annotate(count=Count('id'))
        .order_by('-count')[:5]
    )

    verifier = DEHVVerifier()
    semantic_status = verifier.semantic_verifier.method_id
    semantic_avail = verifier.semantic_verifier.is_available

    return render(request, 'dehv/verification_dashboard.html', {
        'page_title': 'DEHV Verification Management',
        'total_runs': total_runs,
        'verified_proposals_count': verified_proposals_count,
        'recent_runs': recent_runs,
        'non_compliant_breakdown': non_compliant_breakdown,
        'unknown_breakdown': unknown_breakdown,
        'conflicting_breakdown': conflicting_breakdown,
        'semantic_status': semantic_status,
        'semantic_avail': semantic_avail,
    })


# -------------------------------------------------------------------------
# Phase 10: Event Coordinator Workflow Integration & Advisory Verification
# -------------------------------------------------------------------------

@login_required(login_url='login')
def proposal_verify_view(request, proposal_id):
    """
    Executes advisory verification on a draft proposal.
    Accessible to proposal coordinator, assigned HOD, and administrators.
    """
    proposal = get_object_or_404(
        EventProposal.objects.select_related('coordinator', 'department', 'category'),
        id=proposal_id
    )

    # Server-side authorization check
    is_coord = (proposal.coordinator == request.user)
    is_hod = (proposal.department and proposal.department.hod == request.user) or (proposal.assigned_hod == request.user)
    if not (is_coord or is_hod or request.user.is_admin_user):
        return HttpResponseForbidden("You are not authorized to verify this proposal.")

    if request.method == 'POST':
        verifier = DEHVVerifier()
        run, results = verifier.verify_proposal(proposal=proposal, user=request.user, persist=True)

        if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.GET.get('format') == 'json':
            return JsonResponse({
                "status": "success",
                "run_id": run.id,
                "summary": run.summary_verdict,
                "counts": {
                    "compliant": run.compliant_count,
                    "non_compliant": run.non_compliant_count,
                    "unknown": run.unknown_count,
                    "conflicting": run.conflicting_count,
                    "not_applicable": run.not_applicable_count,
                }
            })

        messages.info(request, f"Proposal verified under DEHV: {run.summary_verdict}")
        return redirect('dehv_proposal_report', proposal_id=proposal.id)

    # If GET, redirect to report view
    return redirect('dehv_proposal_report', proposal_id=proposal.id)


@login_required(login_url='login')
def proposal_report_view(request, proposal_id):
    """
    Displays detailed verification report with actionable corrective suggestions.
    Accessible to proposal coordinator, assigned HOD, and administrators.
    """
    proposal = get_object_or_404(
        EventProposal.objects.select_related('coordinator', 'department', 'category', 'assigned_hod'),
        id=proposal_id
    )

    is_coord = (proposal.coordinator == request.user)
    is_hod = (proposal.department and proposal.department.hod == request.user) or (proposal.assigned_hod == request.user)
    if not (is_coord or is_hod or request.user.is_admin_user):
        return HttpResponseForbidden("You are not authorized to view this verification report.")

    latest_run = (
        VerificationRun.objects.filter(proposal=proposal, is_current=True)
        .prefetch_related('results__policy')
        .first()
    )

    # If no run exists yet, execute first advisory run
    if not latest_run:
        verifier = DEHVVerifier()
        latest_run, _ = verifier.verify_proposal(proposal=proposal, user=request.user, persist=True)

    results = list(latest_run.results.all().order_by('requirement_id'))
    advisory_summary = HODReportGenerator.generate_advisory_summary(results)
    evidence_records = ProposalEvidence.objects.filter(proposal=proposal).order_by('-created_at')

    # Check if report is outdated (proposal updated after verification run)
    is_outdated = (proposal.updated_at > latest_run.run_timestamp)

    return render(request, 'dehv/report_detail.html', {
        'page_title': f"DEHV Verification Report — {proposal.title}",
        'proposal': proposal,
        'run': latest_run,
        'results': results,
        'advisory_summary': advisory_summary,
        'evidence_records': evidence_records,
        'is_outdated': is_outdated,
        'is_coord': is_coord,
        'is_hod': is_hod,
    })


# -------------------------------------------------------------------------
# Phase 7: Supporting Evidence Management
# -------------------------------------------------------------------------

@login_required(login_url='login')
def proposal_evidence_manage_view(request, proposal_id):
    """
    Allows coordinator or admin to upload, declare, or inspect multi-source evidence.
    """
    proposal = get_object_or_404(
        EventProposal.objects.select_related('coordinator', 'department'),
        id=proposal_id
    )

    is_coord = (proposal.coordinator == request.user)
    is_hod = (proposal.department and proposal.department.hod == request.user)
    if not (is_coord or is_hod or request.user.is_admin_user):
        return HttpResponseForbidden("You are not authorized to manage evidence for this proposal.")

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'delete':
            ev_id = request.POST.get('evidence_id')
            ev = get_object_or_404(ProposalEvidence, id=ev_id, proposal=proposal)
            ev.delete()
            # Mark existing runs outdated
            VerificationRun.objects.filter(proposal=proposal, is_current=True).update(is_current=False)
            messages.info(request, "Supporting evidence record removed.")
            return redirect('dehv_evidence_manage', proposal_id=proposal.id)

        form = ProposalEvidenceForm(request.POST, request.FILES)
        if form.is_valid():
            ev = form.save(commit=False)
            ev.proposal = proposal
            ev.created_by = request.user
            if request.user.is_admin_user:
                ev.is_verified = True
            ev.save()

            # Invalidate cached verification run since evidence changed
            VerificationRun.objects.filter(proposal=proposal, is_current=True).update(is_current=False)
            messages.success(request, f"Attached {ev.get_evidence_type_display()} evidence record.")
            return redirect('dehv_evidence_manage', proposal_id=proposal.id)
    else:
        form = ProposalEvidenceForm()

    evidence_records = ProposalEvidence.objects.filter(proposal=proposal).order_by('-created_at')

    return render(request, 'dehv/evidence_manage.html', {
        'page_title': f"Evidence Records — {proposal.title}",
        'proposal': proposal,
        'form': form,
        'evidence_records': evidence_records,
    })
