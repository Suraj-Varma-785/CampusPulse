"""
URL Configuration for DEHV Verification Subsystem.
"""

from django.urls import path
from dehv import views

urlpatterns = [
    # Admin Policy Governance
    path('admin-portal/policies/', views.policy_list_view, name='dehv_policy_list'),
    path('admin-portal/policies/create/', views.policy_create_view, name='dehv_policy_create'),
    path('admin-portal/policies/<str:policy_id>/edit/', views.policy_edit_view, name='dehv_policy_edit'),
    path('admin-portal/verification/', views.verification_dashboard_view, name='dehv_verification_dashboard'),

    # Coordinator / HOD Proposal Verification & Reports
    path('coordinator/proposals/<int:proposal_id>/verify/', views.proposal_verify_view, name='dehv_proposal_verify'),
    path('coordinator/proposals/<int:proposal_id>/report/', views.proposal_report_view, name='dehv_proposal_report'),
    path('coordinator/proposals/<int:proposal_id>/evidence/', views.proposal_evidence_manage_view, name='dehv_evidence_manage'),

    # HOD Review Aliases
    path('hod/proposals/<int:proposal_id>/dehv-report/', views.proposal_report_view, name='dehv_hod_report'),
]
