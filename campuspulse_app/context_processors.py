"""
Context Processors for CampusPulse
"""
from campuspulse_app.models import Notification

def app_globals(request):
    user = request.user
    is_authenticated = user.is_authenticated
    role = getattr(user, 'role', '') if is_authenticated else ''

    is_manager = is_authenticated and role == 'EVENT_MANAGER'
    is_student = is_authenticated and role == 'STUDENT'
    is_coordinator = is_authenticated and role == 'EVENT_COORDINATOR'
    is_hod = is_authenticated and role == 'HOD'
    is_admin = is_authenticated and (role == 'ADMIN' or user.is_superuser or user.is_staff)

    first_name = ''
    unread_notifications_count = 0
    if is_authenticated:
        if user.full_name:
            first_name = user.full_name.split()[0]
        else:
            first_name = user.username
        unread_notifications_count = Notification.objects.filter(recipient=user, is_read=False).count()

    return {
        'APP_NAME': 'CampusPulse',
        'APP_VERSION': '1.0.0',
        'is_manager': is_manager,
        'is_student': is_student,
        'is_coordinator': is_coordinator,
        'is_hod': is_hod,
        'is_admin': is_admin,
        'current_user': user if is_authenticated else None,
        'first_name': first_name,
        'unread_notifications_count': unread_notifications_count,
    }
