"""
Django Admin Registration for DEHV Subsystem Models.
"""

from django.contrib import admin
from dehv.models import (
    InstitutionalPolicy, PolicyDependency, ProposalEvidence,
    VerificationRun, VerificationResult, VerificationAuditLog
)


class PolicyDependencyInline(admin.TabularInline):
    model = PolicyDependency
    fk_name = 'child_policy'
    extra = 1


@admin.register(InstitutionalPolicy)
class InstitutionalPolicyAdmin(admin.ModelAdmin):
    list_display = ('policy_id', 'name', 'category', 'rule_type', 'severity', 'is_active', 'is_demonstration', 'version')
    list_filter = ('category', 'severity', 'is_active', 'is_demonstration')
    search_fields = ('policy_id', 'name', 'description')
    inlines = [PolicyDependencyInline]


@admin.register(ProposalEvidence)
class ProposalEvidenceAdmin(admin.ModelAdmin):
    list_display = ('id', 'proposal', 'evidence_type', 'source', 'boolean_indicator', 'is_verified', 'created_at')
    list_filter = ('evidence_type', 'source', 'is_verified')
    search_fields = ('proposal__title', 'text_value')


class VerificationResultInline(admin.TabularInline):
    model = VerificationResult
    extra = 0
    readonly_fields = ('requirement_id', 'requirement_name', 'state', 'is_applicable', 'explanation', 'execution_time_ms')


@admin.register(VerificationRun)
class VerificationRunAdmin(admin.ModelAdmin):
    list_display = ('id', 'proposal', 'run_timestamp', 'summary_verdict', 'compliant_count', 'non_compliant_count', 'unknown_count', 'conflicting_count', 'is_current')
    list_filter = ('is_current', 'semantic_mode')
    search_fields = ('proposal__title', 'summary_verdict')
    inlines = [VerificationResultInline]


@admin.register(VerificationAuditLog)
class VerificationAuditLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'proposal', 'actor', 'action', 'timestamp')
    list_filter = ('action',)
    search_fields = ('action', 'details')
