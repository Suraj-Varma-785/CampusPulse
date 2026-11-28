"""
DEHV Database Models for Institutional Event Proposal Verification
Integrates Belnap-Dunn paraconsistent logic, dependency-aware policies,
provenance-tracked supporting evidence, and multi-state verification runs.
"""

from django.db import models
from django.conf import settings
from django.utils import timezone


class VerificationState(models.TextChoices):
    COMPLIANT = 'COMPLIANT', 'Compliant'
    NON_COMPLIANT = 'NON_COMPLIANT', 'Non-Compliant'
    UNKNOWN = 'UNKNOWN', 'Unknown'
    CONFLICTING = 'CONFLICTING', 'Conflicting'
    NOT_APPLICABLE = 'NOT_APPLICABLE', 'Not Applicable'


class BelnapState(models.TextChoices):
    TRUE = 'TRUE', 'True <1, 0>'
    FALSE = 'FALSE', 'False <0, 1>'
    UNKNOWN = 'UNKNOWN', 'Unknown <0, 0>'
    CONFLICTING = 'CONFLICTING', 'Conflicting <1, 1>'


class PolicyCategory(models.TextChoices):
    ADMINISTRATIVE = 'ADMINISTRATIVE', 'Administrative'
    FINANCIAL = 'FINANCIAL', 'Financial'
    TEMPORAL = 'TEMPORAL', 'Temporal'
    VENUE = 'VENUE', 'Venue Management'
    SAFETY = 'SAFETY', 'Event Safety'
    SEMANTIC = 'SEMANTIC', 'Semantic Consistency'
    SPEAKER = 'EXTERNAL_SPEAKER', 'External Speaker Management'
    SPONSORSHIP = 'SPONSORSHIP', 'Sponsorship'
    APPROVALS = 'APPROVALS', 'Institutional Approvals'


class PolicySeverity(models.TextChoices):
    MANDATORY = 'MANDATORY', 'Mandatory Requirement'
    ADVISORY = 'ADVISORY', 'Advisory Check'
    WARNING = 'WARNING', 'Warning / Informational'


class EvidenceType(models.TextChoices):
    SPONSOR = 'SPONSOR', 'Sponsorship Confirmation'
    FINANCE = 'FINANCE', 'Finance Office Approval'
    REGISTRY = 'REGISTRY', 'Approval Registry Reference'
    RELEASE = 'RELEASE', 'Expenditure Release Authorization'
    SPEAKER = 'SPEAKER', 'External Speaker Confirmation'
    TRAVEL = 'TRAVEL', 'Guest Speaker Travel Clearance'
    VENUE_CAPACITY = 'VENUE_CAPACITY', 'Verified Venue Capacity'
    VENUE_BOOKING = 'VENUE_BOOKING', 'Venue Booking Reservation Snapshot'
    DEPARTMENT_CAP = 'DEPARTMENT_CAP', 'Department Budget Cap'
    SAFETY_PLAN = 'SAFETY_PLAN', 'Crowd Safety Plan & Logistics'
    AGENDA = 'AGENDA', 'Detailed Agenda Specification'
    OTHER = 'OTHER', 'Other Supporting Documentation'


class EvidenceSource(models.TextChoices):
    USER_DECLARED = 'USER_DECLARED', 'User-Declared in Proposal'
    ADMIN_CONFIRMED = 'ADMIN_CONFIRMED', 'Administrator-Confirmed Record'
    DATABASE_RECORD = 'DATABASE_RECORD', 'Existing Institutional Database Record'
    SUPPORTING_DOCUMENT = 'SUPPORTING_DOCUMENT', 'Uploaded Supporting Document'
    AI_OBSERVATION = 'AI_OBSERVATION', 'AI-Extracted Observation'


class InstitutionalPolicy(models.Model):
    """
    Configurable institutional policy rule.
    Supports controlled rule schema without arbitrary code execution.
    """
    policy_id = models.CharField(max_length=20, unique=True, help_text="e.g. R01, R02, etc.")
    name = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(max_length=50, choices=PolicyCategory.choices, default=PolicyCategory.ADMINISTRATIVE)
    rule_type = models.CharField(max_length=50, help_text="Identifies rule solver: e.g. BUDGET_ITEMIZATION, VENUE_CAPACITY, etc.")
    severity = models.CharField(max_length=20, choices=PolicySeverity.choices, default=PolicySeverity.MANDATORY)

    applicable_departments = models.ManyToManyField(
        'campuspulse_app.Department', blank=True, related_name='dehv_policies',
        help_text="Leave blank to apply to all academic departments."
    )
    applicable_categories = models.ManyToManyField(
        'campuspulse_app.Category', blank=True, related_name='dehv_policies',
        help_text="Leave blank to apply to all event categories."
    )

    parameters = models.JSONField(
        default=dict, blank=True,
        help_text="Structured parameter schema (e.g. thresholds, budget limits, minimum attendees)."
    )

    is_active = models.BooleanField(default=True, db_index=True)
    is_demonstration = models.BooleanField(
        default=False,
        help_text="True if this policy belongs to the synthetic demonstration research set."
    )
    version = models.PositiveIntegerField(default=1)
    source_justification = models.TextField(blank=True, default='')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['policy_id']
        verbose_name = 'Institutional Policy'
        verbose_name_plural = 'Institutional Policies'

    def __str__(self):
        status = "Active" if self.is_active else "Inactive"
        demo = " [Demo]" if self.is_demonstration else ""
        return f"[{self.policy_id}] {self.name} ({status}){demo}"

    def get_parameter(self, key, default=None):
        if isinstance(self.parameters, dict):
            return self.parameters.get(key, default)
        return default


class PolicyDependency(models.Model):
    """
    Typed dependency edge in the policy DAG.
    parent_policy -> child_policy: child requirement cannot be evaluated or is gated by parent.
    """
    parent_policy = models.ForeignKey(
        InstitutionalPolicy, on_delete=models.CASCADE, related_name='downstream_dependencies'
    )
    child_policy = models.ForeignKey(
        InstitutionalPolicy, on_delete=models.CASCADE, related_name='upstream_dependencies'
    )
    dependency_type = models.CharField(
        max_length=50, default='PREREQUISITE',
        choices=[
            ('PREREQUISITE', 'Prerequisite Gating'),
            ('EVIDENCE', 'Evidence Dependency'),
            ('TEMPORAL', 'Temporal Precedence'),
        ]
    )
    description = models.CharField(max_length=255, blank=True, default='')

    class Meta:
        unique_together = ('parent_policy', 'child_policy')
        verbose_name = 'Policy Dependency'
        verbose_name_plural = 'Policy Dependencies'

    def __str__(self):
        return f"{self.parent_policy.policy_id} → {self.child_policy.policy_id} ({self.dependency_type})"


class ProposalEvidence(models.Model):
    """
    Multi-source supporting evidence record for an event proposal.
    Preserves provenance and supports multiple conflicting or corroborating records.
    """
    proposal = models.ForeignKey(
        'campuspulse_app.EventProposal', on_delete=models.CASCADE, related_name='dehv_evidence_records'
    )
    evidence_type = models.CharField(max_length=50, choices=EvidenceType.choices)
    source = models.CharField(max_length=50, choices=EvidenceSource.choices, default=EvidenceSource.USER_DECLARED)
    
    text_value = models.TextField(help_text="Extracted text observation or declared claim")
    numeric_value = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    boolean_indicator = models.BooleanField(
        null=True, blank=True,
        help_text="True=Confirmed/Affirmative, False=Rejected/Negative, Null=Unstated"
    )
    supporting_document = models.FileField(upload_to='dehv_evidence/', null=True, blank=True)
    is_verified = models.BooleanField(default=False, help_text="True if confirmed by institutional admin")

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='uploaded_evidence'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['proposal', 'evidence_type']),
        ]

    def __str__(self):
        ind = " [Affirmative]" if self.boolean_indicator is True else (" [Negative]" if self.boolean_indicator is False else "")
        return f"Evidence #{self.id} for Proposal #{self.proposal_id} ({self.get_evidence_type_display()}){ind}"


class VerificationRun(models.Model):
    """
    An immutable execution snapshot of DEHV verification for a proposal.
    Stores complete requirement results, timestamps, and policy versions.
    """
    proposal = models.ForeignKey(
        'campuspulse_app.EventProposal', on_delete=models.CASCADE, related_name='dehv_verification_runs'
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='initiated_verifications'
    )
    run_timestamp = models.DateTimeField(default=timezone.now, db_index=True)
    policy_version_snapshot = models.PositiveIntegerField(default=1)
    semantic_mode = models.CharField(max_length=50, default='calibrated_lexical')
    semantic_status = models.CharField(max_length=100, default='ACTIVE')

    summary_verdict = models.CharField(max_length=255)
    total_checks = models.PositiveIntegerField(default=0)
    compliant_count = models.PositiveIntegerField(default=0)
    non_compliant_count = models.PositiveIntegerField(default=0)
    unknown_count = models.PositiveIntegerField(default=0)
    conflicting_count = models.PositiveIntegerField(default=0)
    not_applicable_count = models.PositiveIntegerField(default=0)

    is_current = models.BooleanField(default=True, db_index=True)
    total_execution_ms = models.FloatField(default=0.0)

    class Meta:
        ordering = ['-run_timestamp']

    def __str__(self):
        return f"Verification Run #{self.id} for Proposal #{self.proposal_id} ({self.summary_verdict})"

    @property
    def has_issues(self):
        return (self.non_compliant_count > 0 or self.conflicting_count > 0 or self.unknown_count > 0)


class VerificationResult(models.Model):
    """
    Requirement-level outcome inside a VerificationRun.
    Contains 5-state verdict, evidence references, derived facts, and corrective recommendations.
    """
    verification_run = models.ForeignKey(
        VerificationRun, on_delete=models.CASCADE, related_name='results'
    )
    policy = models.ForeignKey(
        InstitutionalPolicy, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='verification_results'
    )
    requirement_id = models.CharField(max_length=20, db_index=True)
    requirement_name = models.CharField(max_length=200)
    category = models.CharField(max_length=50, default='ADMINISTRATIVE')
    
    state = models.CharField(
        max_length=20, choices=VerificationState.choices, default=VerificationState.UNKNOWN,
        db_index=True
    )
    is_applicable = models.BooleanField(default=True)
    explanation = models.TextField()
    suggested_action = models.TextField(blank=True, default='')

    evidence_refs = models.JSONField(default=list, blank=True)
    derived_facts = models.JSONField(default=dict, blank=True)
    relevant_dependencies = models.JSONField(default=list, blank=True)
    missing_evidence = models.JSONField(default=list, blank=True)
    conflicting_evidence = models.JSONField(default=list, blank=True)
    execution_time_ms = models.FloatField(default=0.0)

    class Meta:
        ordering = ['requirement_id']
        indexes = [
            models.Index(fields=['verification_run', 'state']),
        ]

    def __str__(self):
        return f"{self.requirement_id}: {self.state} ({self.requirement_name})"


class VerificationAuditLog(models.Model):
    """
    Records administrative interactions with the DEHV verification subsystem.
    """
    proposal = models.ForeignKey(
        'campuspulse_app.EventProposal', on_delete=models.CASCADE, null=True, blank=True,
        related_name='dehv_audit_events'
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    action = models.CharField(max_length=100)
    details = models.TextField(blank=True, default='')
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"DEHV Audit: {self.action} by {self.actor} at {self.timestamp}"
