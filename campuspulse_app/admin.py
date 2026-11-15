from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from campuspulse_app.models import (
    User, Department, Category, Event, EventFAQ, EventRSVP, EventBookmark,
    AttendanceSession, AttendanceRecord, EventPhoto, EventRetrospective,
    OrganizerCredit, Review, RateLimit, AuditLog, EventProposal, ProposalComment,
    EventMessage, AttendanceCertificate, Notification, EventReport
)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'hod', 'created_at')
    search_fields = ('name', 'code', 'hod__full_name', 'hod__email')


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('email', 'full_name', 'role', 'department', 'department_ref', 'student_id', 'is_staff')
    list_filter = ('role', 'is_staff', 'is_superuser')
    search_fields = ('email', 'full_name', 'student_id', 'department')
    ordering = ('email',)
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal Info', {'fields': ('full_name', 'role', 'student_id', 'department', 'department_ref', 'year_of_study', 'interests', 'avatar_url')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'icon', 'color', 'display_order')
    prepopulated_fields = {'slug': ('name',)}


class EventFAQInline(admin.TabularInline):
    model = EventFAQ
    extra = 1


class OrganizerCreditInline(admin.TabularInline):
    model = OrganizerCredit
    extra = 1


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'manager', 'status', 'start_time', 'capacity')
    list_filter = ('status', 'category')
    search_fields = ('title', 'summary', 'description', 'venue')
    prepopulated_fields = {'slug': ('title',)}
    inlines = [EventFAQInline, OrganizerCreditInline]


@admin.register(EventRSVP)
class EventRSVPAdmin(admin.ModelAdmin):
    list_display = ('event', 'student', 'status', 'registered_at')
    list_filter = ('status',)
    search_fields = ('event__title', 'student__full_name', 'student__email')


@admin.register(AttendanceSession)
class AttendanceSessionAdmin(admin.ModelAdmin):
    list_display = ('id', 'event', 'manager', 'status', 'started_at', 'stopped_at')
    list_filter = ('status',)


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ('event', 'student', 'method', 'verified_at')
    list_filter = ('method',)
    search_fields = ('event__title', 'student__full_name', 'student__email')


@admin.register(EventBookmark)
class EventBookmarkAdmin(admin.ModelAdmin):
    list_display = ('student', 'event', 'created_at')


@admin.register(EventPhoto)
class EventPhotoAdmin(admin.ModelAdmin):
    list_display = ('event', 'original_name', 'is_published', 'has_exif_gps', 'created_at')
    list_filter = ('is_published', 'has_exif_gps')


@admin.register(EventRetrospective)
class EventRetrospectiveAdmin(admin.ModelAdmin):
    list_display = ('event', 'manager', 'is_published', 'created_at')
    list_filter = ('is_published',)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('event', 'student', 'rating', 'created_at')
    list_filter = ('rating',)


@admin.register(RateLimit)
class RateLimitAdmin(admin.ModelAdmin):
    list_display = ('action_key', 'attempts', 'window_start')


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'actor', 'action', 'target_type', 'target_id', 'ip_address')
    list_filter = ('action', 'target_type')
    search_fields = ('actor__email', 'action', 'details')


@admin.register(EventProposal)
class EventProposalAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'coordinator', 'department', 'status', 'proposed_date', 'assigned_hod')
    list_filter = ('status', 'department', 'category')
    search_fields = ('title', 'coordinator__full_name', 'coordinator__email', 'venue')


@admin.register(ProposalComment)
class ProposalCommentAdmin(admin.ModelAdmin):
    list_display = ('proposal', 'author', 'created_at')
    search_fields = ('proposal__title', 'author__full_name', 'message')


@admin.register(EventMessage)
class EventMessageAdmin(admin.ModelAdmin):
    list_display = ('event', 'sender', 'is_announcement', 'created_at')
    list_filter = ('is_announcement',)
    search_fields = ('event__title', 'sender__full_name', 'message')


@admin.register(AttendanceCertificate)
class AttendanceCertificateAdmin(admin.ModelAdmin):
    list_display = ('certificate_code', 'event', 'student', 'issue_date', 'created_at')
    search_fields = ('certificate_code', 'event__title', 'student__full_name', 'student__email')


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('recipient', 'title', 'notification_type', 'is_read', 'created_at')
    list_filter = ('notification_type', 'is_read')
    search_fields = ('recipient__email', 'title', 'message')


@admin.register(EventReport)
class EventReportAdmin(admin.ModelAdmin):
    list_display = ('event', 'version', 'total_rsvps', 'total_attended', 'attendance_rate', 'generated_at')
