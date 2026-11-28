"""
CampusPulse URL Configuration
"""

from django.contrib import admin
from django.urls import path, re_path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve
from campuspulse_app import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('dehv.urls')),

    # Core Pages - Modern Clean Routes
    path('', views.index_view, name='index'),
    path('events/', views.events_view, name='events'),
    path('events/<slug:slug>/', views.event_detail_view, name='event_detail'),
    path('calendar/', views.calendar_view, name='calendar'),
    path('api/calendar/events/', views.api_calendar_events, name='api_calendar_events'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),

    # Student Portal - Clean Routes
    path('student/dashboard/', views.student_dashboard_view, name='student_dashboard'),
    path('student/profile/', views.student_profile_view, name='student_profile'),
    path('student/checkin/', views.student_checkin_view, name='student_checkin'),
    path('student/review/', views.student_review_view, name='student_review'),
    path('student/certificates/', views.student_certificates_view, name='student_certificates'),
    path('student/certificates/<int:cert_id>/', views.certificate_detail_view, name='certificate_detail'),
    path('student/certificates/<int:cert_id>/pdf/', views.certificate_pdf_download_view, name='certificate_pdf_download'),

    # Manager Portal - Clean Routes
    path('manager/dashboard/', views.manager_dashboard_view, name='manager_dashboard'),
    path('manager/event-create/', views.manager_event_create_view, name='manager_event_create'),
    path('manager/event-edit/<int:event_id>/', views.manager_event_edit_view, name='manager_event_edit'),
    path('manager/event-edit/', views.manager_event_edit_view),
    path('manager/event-end/<int:event_id>/', views.manager_event_end_view, name='manager_event_end'),
    path('manager/event-report/<int:event_id>/docx/', views.event_report_docx_download_view, name='event_report_docx_download'),
    path('manager/attendance/', views.manager_attendance_view, name='manager_attendance'),
    path('manager/attendance-export/', views.manager_attendance_export_view, name='manager_attendance_export'),
    path('manager/gallery/<int:event_id>/', views.manager_gallery_view, name='manager_gallery'),
    path('manager/gallery/', views.manager_gallery_view),
    path('manager/retrospective/<int:event_id>/', views.manager_retrospective_view, name='manager_retrospective'),
    path('manager/retrospective/', views.manager_retrospective_view),
    path('manager/credits/<int:event_id>/', views.manager_credits_view, name='manager_credits'),
    path('manager/credits/', views.manager_credits_view),

    # Event Coordinator Portal - Prior Approval
    path('coordinator/dashboard/', views.coordinator_dashboard_view, name='coordinator_dashboard'),
    path('coordinator/proposals/create/', views.proposal_create_view, name='proposal_create'),
    path('coordinator/proposals/<int:proposal_id>/', views.proposal_detail_view, name='proposal_detail'),
    path('coordinator/proposals/<int:proposal_id>/edit/', views.proposal_edit_view, name='proposal_edit'),
    path('coordinator/proposals/<int:proposal_id>/submit/', views.proposal_submit_view, name='proposal_submit'),
    path('coordinator/proposals/<int:proposal_id>/comment/', views.proposal_comment_add_view, name='proposal_comment_add'),
    path('coordinator/proposals/<int:proposal_id>/docx/', views.proposal_docx_download_view, name='proposal_docx_download'),

    # HOD Portal - Review & Prior Approval
    path('hod/dashboard/', views.hod_dashboard_view, name='hod_dashboard'),
    path('hod/proposals/<int:proposal_id>/review/', views.hod_review_view, name='hod_review'),

    # Event Group Chat & Announcements
    path('events/<str:slug>/chat/', views.event_chat_view, name='event_chat'),
    path('events/<str:slug>/chat/messages/', views.api_event_chat_messages, name='event_chat_messages'),
    path('api/events/<str:slug>/chat/send/', views.api_event_chat_send, name='api_event_chat_send'),
    path('api/events/<str:slug>/chat/messages/', views.api_event_chat_messages, name='api_event_chat_messages'),

    # Event Completion & Post-Event Report Action
    path('events/<int:event_id>/end/', views.manager_event_end_view, name='event_end'),
    path('events/<int:event_id>/report/docx/', views.event_report_docx_download_view, name='event_report_docx'),

    # In-App Notifications Center
    path('notifications/', views.notifications_list_view, name='notifications_list'),
    path('notifications/mark-read/', views.notifications_mark_read_view, name='notifications_mark_read'),
    path('api/notifications/<int:notif_id>/read/', views.api_notification_mark_read, name='api_notification_mark_read'),
    path('api/notifications/mark-all-read/', views.api_notifications_mark_all_read, name='api_notifications_mark_all_read'),
    path('api/attendance/checkin/', views.api_checkin_verify, name='api_attendance_checkin'),

    # Administrator Portal
    path('admin-portal/', views.admin_portal_view, name='admin_portal'),
    path('admin-portal/users/', views.admin_users_view, name='admin_users'),
    path('admin-portal/departments/', views.admin_departments_view, name='admin_departments'),
    path('admin-portal/audit-logs/', views.admin_audit_logs_view, name='admin_audit_logs'),

    # Full Compatibility with Legacy PHP Routes (Guarantees zero breaking changes for existing HTML/JS)
    path('index.php', views.index_view),
    path('events.php', views.events_view),
    path('event-detail.php', views.event_detail_view),
    path('login.php', views.login_view),
    path('register.php', views.register_view),
    path('logout.php', views.logout_view),
    path('student/dashboard.php', views.student_dashboard_view),
    path('student/profile.php', views.student_profile_view),
    path('student/checkin.php', views.student_checkin_view),
    path('student/review.php', views.student_review_view),
    path('manager/dashboard.php', views.manager_dashboard_view),
    path('manager/event-create.php', views.manager_event_create_view),
    path('manager/event-edit.php', views.manager_event_edit_view),
    path('manager/attendance.php', views.manager_attendance_view),
    path('manager/attendance-export.php', views.manager_attendance_export_view),
    path('manager/gallery.php', views.manager_gallery_view),
    path('manager/retrospective.php', views.manager_retrospective_view),
    path('manager/credits.php', views.manager_credits_view),

    # JSON API Endpoints (both modern and .php)
    path('api/bookmark-toggle/', views.api_bookmark_toggle, name='api_bookmark_toggle'),
    path('api/bookmark-toggle.php', views.api_bookmark_toggle),

    path('api/rsvp-toggle/', views.api_rsvp_toggle, name='api_rsvp_toggle'),
    path('api/rsvp-toggle.php', views.api_rsvp_toggle),

    path('api/checkin-verify/', views.api_checkin_verify, name='api_checkin_verify'),
    path('api/checkin-verify.php', views.api_checkin_verify),

    path('api/attendance-token/', views.api_attendance_token, name='api_attendance_token'),
    path('api/attendance-token.php', views.api_attendance_token),

    path('api/ai-faq-assistant/', views.api_ai_faq_assistant, name='api_ai_faq_assistant'),
    path('api/ai-faq-assistant.php', views.api_ai_faq_assistant),

    path('api/ai-nl-search/', views.api_ai_nl_search, name='api_ai_nl_search'),
    path('api/ai-nl-search.php', views.api_ai_nl_search),

    path('api/ai-event-suggest/', views.api_ai_event_suggest, name='api_ai_event_suggest'),
    path('api/ai-event-suggest.php', views.api_ai_event_suggest),

    path('api/ai-retro-polish/', views.api_ai_retro_polish, name='api_ai_retro_polish'),
    path('api/ai-retro-polish.php', views.api_ai_retro_polish),

    path('api/check-duplicate/', views.api_check_duplicate, name='api_check_duplicate'),
    path('api/check-duplicate.php', views.api_check_duplicate),

    # Explicit fallback static & media serving in development
    re_path(r'^assets/(?P<path>.*)$', serve, {'document_root': settings.BASE_DIR / 'public' / 'assets'}),
    re_path(r'^uploads/(?P<path>.*)$', serve, {'document_root': settings.BASE_DIR / 'public' / 'uploads'}),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.BASE_DIR / 'public' / 'assets')
