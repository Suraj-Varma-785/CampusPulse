"""
CampusPulse Django Views
Handles Event Discovery, Management, Attendance Control Center,
Personalized Scoring, and Gemini AI Integrations.
"""

import json
from datetime import datetime, timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponse, HttpResponseForbidden
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_POST, require_http_methods
from django.db.models import Count, Avg, Q
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from django.conf import settings

from campuspulse_app.models import (
    User, Department, Category, Event, EventFAQ, EventRSVP, EventBookmark,
    AttendanceSession, AttendanceRecord, EventPhoto, EventRetrospective,
    OrganizerCredit, Review, AuditLog, EventProposal, ProposalComment,
    EventMessage, AttendanceCertificate, Notification, EventReport
)
from campuspulse_app.services.qr import AttendanceService
from campuspulse_app.services.attendance_stats import AttendancePredictor
from campuspulse_app.services.similarity import EventSimilarityChecker
from campuspulse_app.services.recommendations import RecommendationEngine
from campuspulse_app.services.excel_exporter import AttendanceExcelExporter
from campuspulse_app.services.exif_helper import ImageUploadHelper
from campuspulse_app.services.gemini import GeminiClient
from campuspulse_app.services.rate_limiter import RateLimiter
from campuspulse_app.services.docx_proposal import ProposalDocxGenerator
from campuspulse_app.services.docx_event_report import EventReportDocxGenerator
from campuspulse_app.services.certificate_generator import CertificateService


# Helper Decorators
def student_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if not getattr(request.user, 'is_student', False) and not getattr(request.user, 'is_admin_user', False):
            return HttpResponseForbidden("Access restricted to student accounts.")
        return view_func(request, *args, **kwargs)
    return wrapper


def manager_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if not getattr(request.user, 'is_event_manager', False) and not getattr(request.user, 'is_coordinator', False) and not getattr(request.user, 'is_admin_user', False):
            return HttpResponseForbidden("Access restricted to Event Managers.")
        return view_func(request, *args, **kwargs)
    return wrapper


def coordinator_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if not getattr(request.user, 'is_coordinator', False) and not getattr(request.user, 'is_admin_user', False):
            return HttpResponseForbidden("Access restricted to Event Coordinators.")
        return view_func(request, *args, **kwargs)
    return wrapper


def hod_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if not getattr(request.user, 'is_hod', False) and not getattr(request.user, 'is_admin_user', False):
            return HttpResponseForbidden("Access restricted to Heads of Department.")
        return view_func(request, *args, **kwargs)
    return wrapper


def admin_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if not getattr(request.user, 'is_admin_user', False):
            return HttpResponseForbidden("Access restricted to Administrators.")
        return view_func(request, *args, **kwargs)
    return wrapper


# -------------------------------------------------------------------------
# Public Discovery Views
# -------------------------------------------------------------------------

@ensure_csrf_cookie
def index_view(request):
    categories = Category.objects.all().order_by('display_order')
    now = timezone.now()

    upcoming_events = (
        Event.objects.filter(status='PUBLISHED', start_time__gte=now)
        .select_related('category')
        .order_by('start_time')[:8]
    )

    if request.user.is_authenticated and request.user.is_student:
        recommended_events = RecommendationEngine.get_recommendations_for_student(request.user, limit=4)
    else:
        recommended_events = RecommendationEngine.get_fallback_popular_events(limit=4)

    # Completed events showcase with aggregates
    completed_events = (
        Event.objects.filter(status='COMPLETED')
        .select_related('category')
        .annotate(
            total_rsvps=Count('rsvps', filter=Q(rsvps__status='REGISTERED'), distinct=True),
            total_attended=Count('attendance_records', distinct=True),
            review_count=Count('reviews', distinct=True),
            avg_rating=Avg('reviews__rating')
        )
        .order_by('-end_time')[:2]
    )

    user_bookmarks = set()
    if request.user.is_authenticated:
        user_bookmarks = set(
            EventBookmark.objects.filter(student=request.user).values_list('event_id', flat=True)
        )

    return render(request, 'index.html', {
        'page_title': 'Discover & Manage Campus Events',
        'categories': categories,
        'upcoming_events': upcoming_events,
        'recommended_events': recommended_events,
        'completed_showcase': completed_events,
        'user_bookmarks': user_bookmarks,
    })


@ensure_csrf_cookie
def events_view(request):
    search_query = request.GET.get('q', '').strip()
    category_slug = request.GET.get('category', '').strip()
    date_filter = request.GET.get('date_filter', 'upcoming').strip()
    status_filter = request.GET.get('status', 'PUBLISHED').strip()

    categories = Category.objects.all().order_by('display_order')
    events_qs = Event.objects.select_related('category')

    # Status filter
    if status_filter == 'ALL':
        events_qs = events_qs.filter(status__in=['PUBLISHED', 'COMPLETED'])
    elif status_filter == 'COMPLETED':
        events_qs = events_qs.filter(status='COMPLETED')
    else:
        events_qs = events_qs.filter(status='PUBLISHED')

    # Keyword search
    if search_query:
        events_qs = events_qs.filter(
            Q(title__icontains=search_query) |
            Q(summary__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(tags__icontains=search_query)
        )

    # Category filter
    if category_slug:
        events_qs = events_qs.filter(category__slug=category_slug)

    # Date filter
    now = timezone.now()
    today = now.date()
    if date_filter == 'today':
        events_qs = events_qs.filter(start_time__date=today)
    elif date_filter == 'this_week':
        week_end = now + timedelta(days=7)
        events_qs = events_qs.filter(start_time__gte=now, start_time__lte=week_end)
    elif date_filter == 'next_week':
        next_week_start = now + timedelta(days=7)
        next_week_end = now + timedelta(days=14)
        events_qs = events_qs.filter(start_time__gte=next_week_start, start_time__lte=next_week_end)
    elif date_filter == 'this_month':
        events_qs = events_qs.filter(start_time__year=now.year, start_time__month=now.month)
    else:  # upcoming
        if status_filter != 'COMPLETED':
            events_qs = events_qs.filter(start_time__gte=now)

    order_by_col = '-end_time' if status_filter == 'COMPLETED' else 'start_time'
    events = events_qs.order_by(order_by_col)

    user_bookmarks = set()
    if request.user.is_authenticated:
        user_bookmarks = set(
            EventBookmark.objects.filter(student=request.user).values_list('event_id', flat=True)
        )

    return render(request, 'events.html', {
        'page_title': 'Browse All Campus Events',
        'events': events,
        'categories': categories,
        'search_query': search_query,
        'selected_category': category_slug,
        'selected_date_filter': date_filter,
        'selected_status': status_filter,
        'user_bookmarks': user_bookmarks,
    })


@ensure_csrf_cookie
def event_detail_view(request, slug=None):
    event_id = request.GET.get('id')
    event_slug = slug or request.GET.get('slug')

    if event_id:
        event = get_object_or_404(Event.objects.select_related('category', 'manager'), id=event_id)
    elif event_slug:
        event = get_object_or_404(Event.objects.select_related('category', 'manager'), slug=event_slug)
    else:
        messages.error(request, "Event not found.")
        return redirect('events')

    faqs = event.faqs.all().order_by('display_order', 'id')
    credits = event.credits.all().order_by('display_order', 'id')
    photos = event.photos.filter(is_published=True).order_by('id')
    retrospective = getattr(event, 'retrospective', None)
    if retrospective and not retrospective.is_published:
        retrospective = None

    reviews = event.reviews.select_related('student').order_by('-created_at')
    avg_rating = reviews.aggregate(Avg('rating'))['rating__avg']
    if avg_rating:
        avg_rating = round(avg_rating, 1)

    # Active attendance session
    active_attendance_session = event.attendance_sessions.filter(status='ACTIVE').first()

    # User-specific states
    user_rsvp = None
    user_rsvp = None
    is_bookmarked = False
    user_attendance = None
    user_certificate = None

    if request.user.is_authenticated:
        user_rsvp = event.rsvps.filter(student=request.user).first()
        is_bookmarked = event.bookmarks.filter(student=request.user).exists()
        user_attendance = event.attendance_records.filter(student=request.user).first()
        user_certificate = event.certificates.filter(student=request.user).first()

    is_manager_owner = request.user.is_authenticated and (
        event.manager_id == request.user.id or
        request.user.is_admin_user or
        (event.proposal and event.proposal.coordinator_id == request.user.id)
    )

    return render(request, 'event_detail.html', {
        'page_title': f"{event.title} — CampusPulse",
        'event': event,
        'faqs': faqs,
        'credits': credits,
        'photos': photos,
        'retrospective': retrospective,
        'reviews': reviews,
        'avg_rating': avg_rating,
        'active_attendance_session': active_attendance_session,
        'user_rsvp': user_rsvp,
        'is_bookmarked': is_bookmarked,
        'user_attendance': user_attendance,
        'user_certificate': user_certificate,
        'is_manager_owner': is_manager_owner,
    })


# -------------------------------------------------------------------------
# Authentication Views
# -------------------------------------------------------------------------

def _redirect_for_user(user):
    if user.is_admin_user:
        return redirect('admin_portal')
    elif user.is_hod:
        return redirect('hod_dashboard')
    elif user.is_event_coordinator:
        return redirect('coordinator_dashboard')
    elif user.is_event_manager:
        return redirect('manager_dashboard')
    return redirect('student_dashboard')


def login_view(request):
    if request.user.is_authenticated:
        return _redirect_for_user(request.user)

    error = None
    email_val = request.POST.get('email', '')
    selected_role = request.POST.get('role', 'STUDENT')
    redirect_target = request.GET.get('redirect', '')

    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        selected_role = request.POST.get('role', '').strip()
        client_ip = request.META.get('REMOTE_ADDR', '127.0.0.1')

        rate_key = f"login_ip:{client_ip}"
        rate_status = RateLimiter.check(rate_key, max_attempts=5, window_seconds=300)

        if not rate_status['allowed']:
            error = f"Too many failed sign-in attempts. Please wait {rate_status['retry_after']} seconds before trying again."
        else:
            user = authenticate(request, username=email, password=password)
            if user is not None:
                # Role validation: if selected_role is provided, it MUST match the user's actual database role
                role_dict = dict(User.ROLE_CHOICES)
                is_admin_override = (user.is_superuser or user.is_staff) and selected_role == 'ADMIN'
                is_role_match = (user.role == selected_role) or is_admin_override

                if selected_role and not is_role_match:
                    RateLimiter.hit(rate_key, window_seconds=300)
                    error = (
                        f"Authentication rejected: Your account is assigned the role '{user.get_role_display()}', "
                        f"but you selected '{role_dict.get(selected_role, selected_role)}'. "
                        f"Please select the role matching your authorized account."
                    )
                else:
                    RateLimiter.reset(rate_key)
                    login(request, user)
                    messages.success(request, f"Welcome back, {user.full_name}!")
                    if redirect_target and redirect_target.startswith('/'):
                        return redirect(redirect_target)
                    return _redirect_for_user(user)
            else:
                RateLimiter.hit(rate_key, window_seconds=300)
                remaining = max(0, rate_status['remaining'] - 1)
                error = f"Invalid email address or password. ({remaining} attempts remaining before temporary lockout)"

    return render(request, 'login.html', {
        'page_title': 'Sign In',
        'error': error,
        'email_value': email_val,
        'selected_role': selected_role,
        'role_choices': User.ROLE_CHOICES,
        'redirect': redirect_target,
    })


def register_view(request):
    if request.user.is_authenticated:
        return _redirect_for_user(request.user)

    categories = Category.objects.all().order_by('display_order')
    error = None

    full_name = request.POST.get('full_name', '').strip()
    email = request.POST.get('email', '').strip()
    role = request.POST.get('role', request.GET.get('role', 'STUDENT'))
    student_id = request.POST.get('student_id', '').strip()
    department = request.POST.get('department', '').strip()
    year_of_study = request.POST.get('year_of_study', '1')

    if request.method == 'POST':
        password = request.POST.get('password', '')
        password_confirm = request.POST.get('password_confirm', '')
        selected_interests = request.POST.getlist('interests')

        if not full_name:
            error = 'Please provide your full name.'
        elif '@' not in email or '.' not in email:
            error = 'Please enter a valid email address.'
        elif len(password) < 6:
            error = 'Password must be at least 6 characters long.'
        elif password != password_confirm:
            error = 'Password confirmation does not match.'
        elif role not in ['STUDENT', 'EVENT_MANAGER']:
            error = 'Invalid account role selected.'
        elif User.objects.filter(email__iexact=email).exists():
            error = 'An account with that email address already exists. Please sign in instead.'
        else:
            try:
                y = int(year_of_study) if (role == 'STUDENT' and year_of_study) else None
            except ValueError:
                y = 1

            new_user = User.objects.create_user(
                username=email,
                email=email,
                password=password,
                full_name=full_name,
                role=role,
                student_id=student_id if role == 'STUDENT' else None,
                department=department or None,
                year_of_study=y,
                interests=selected_interests if role == 'STUDENT' else []
            )

            login(request, new_user, backend='campuspulse_app.backends.EmailOrUsernameModelBackend')
            messages.success(request, f"Account created successfully! Welcome to CampusPulse, {full_name}.")
            if role == 'EVENT_MANAGER':
                return redirect('manager_dashboard')
            return redirect('student_dashboard')

    return render(request, 'register.html', {
        'page_title': 'Create Your CampusPulse Account',
        'categories': categories,
        'error': error,
        'full_name': full_name,
        'email': email,
        'role': role,
        'student_id': student_id,
        'department': department,
        'year_of_study': int(year_of_study) if year_of_study.isdigit() else 1,
    })


def logout_view(request):
    logout(request)
    messages.info(request, "You have been signed out.")
    return redirect('index')


# -------------------------------------------------------------------------
# Student Portal Views
# -------------------------------------------------------------------------

@student_required
def student_dashboard_view(request):
    student = request.user
    now = timezone.now()

    # 1. Upcoming RSVPs
    upcoming_rsvps = (
        EventRSVP.objects.filter(
            student=student, status='REGISTERED', event__start_time__gte=now - timedelta(days=1)
        )
        .select_related('event', 'event__category')
        .order_by('event__start_time')
    )

    # Attach live attendance indicator
    for r in upcoming_rsvps:
        r.is_attendance_live = r.event.attendance_sessions.filter(status='ACTIVE').exists()

    # 2. Attendance History
    past_attended = (
        AttendanceRecord.objects.filter(student=student)
        .select_related('event', 'event__category')
        .order_by('-verified_at')
    )

    # Map existing reviews
    user_reviews = {
        rev.event_id: rev
        for rev in Review.objects.filter(student=student)
    }
    for rec in past_attended:
        rec.user_review = user_reviews.get(rec.event_id)

    # 3. Bookmarked Events
    bookmarked_events = (
        EventBookmark.objects.filter(student=student)
        .select_related('event', 'event__category')
        .order_by('-created_at')
    )

    # Map user RSVP status on bookmarks
    user_rsvps_map = {
        r.event_id: r.status
        for r in EventRSVP.objects.filter(student=student)
    }
    for bm in bookmarked_events:
        bm.rsvp_status = user_rsvps_map.get(bm.event_id)

    return render(request, 'student/dashboard.html', {
        'page_title': 'Student Dashboard',
        'upcoming_rsvps': upcoming_rsvps,
        'past_attended': past_attended,
        'bookmarked_events': bookmarked_events,
        'interests_list': student.interests or [],
    })


@student_required
def student_profile_view(request):
    student = request.user
    categories = Category.objects.all().order_by('display_order')

    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        student_id = request.POST.get('student_id', '').strip()
        department = request.POST.get('department', '').strip()
        year_val = request.POST.get('year_of_study', '')
        selected_interests = request.POST.getlist('interests')

        if full_name:
            student.full_name = full_name
        student.student_id = student_id or None
        student.department = department or None
        try:
            student.year_of_study = int(year_val) if year_val else None
        except ValueError:
            pass
        student.interests = selected_interests
        student.save()

        messages.success(request, "Profile preferences updated successfully!")
        return redirect('student_profile')

    return render(request, 'student/profile.html', {
        'page_title': 'Profile & Category Preferences',
        'categories': categories,
        'user_interests': set(student.interests or []),
    })


@student_required
def student_checkin_view(request):
    student = request.user

    # Pre-selected event if id in query
    selected_event_id = request.GET.get('event_id')
    try:
        selected_event_id = int(selected_event_id) if selected_event_id else None
    except ValueError:
        selected_event_id = None

    # Fetch active registered events student can check into
    registered_events = list(
        Event.objects.filter(
            rsvps__student=student,
            rsvps__status='REGISTERED',
            status__in=['PUBLISHED', 'COMPLETED']
        )
        .select_related('category')
        .order_by('-start_time')
    )

    # Attach live attendance indicator
    for evt in registered_events:
        evt.is_live = evt.attendance_sessions.filter(status='ACTIVE').exists()

    selected_event = None
    if selected_event_id:
        selected_event = next((e for e in registered_events if e.id == selected_event_id), None)
    if not selected_event and registered_events:
        selected_event = registered_events[0]

    existing_record = None
    if selected_event:
        existing_record = AttendanceRecord.objects.filter(event=selected_event, student=student).first()

    return render(request, 'student/checkin.html', {
        'page_title': 'Event Attendance Check-In',
        'registered_events': registered_events,
        'selected_event': selected_event,
        'selected_event_id': selected_event.id if selected_event else None,
        'existing_record': existing_record,
    })


@student_required
def student_review_view(request):
    student = request.user
    event_id = request.GET.get('event_id')
    event = get_object_or_404(Event, id=event_id)

    # Verification: must have attended
    has_attended = AttendanceRecord.objects.filter(event=event, student=student).exists()
    if not has_attended:
        messages.error(request, "Only verified attendees who checked in can write a review.")
        return redirect('event_detail', slug=event.slug)

    existing_review = Review.objects.filter(event=event, student=student).first()

    if request.method == 'POST':
        rating = int(request.POST.get('rating', 5))
        feedback = request.POST.get('feedback', '').strip()

        if not feedback:
            messages.error(request, "Please enter your review feedback.")
        elif rating < 1 or rating > 5:
            messages.error(request, "Rating must be between 1 and 5.")
        else:
            Review.objects.update_or_create(
                event=event,
                student=student,
                defaults={
                    'rating': rating,
                    'feedback': feedback,
                }
            )
            messages.success(request, "Thank you! Your verified review has been published.")
            return redirect('event_detail', slug=event.slug)

    return render(request, 'student/review.html', {
        'page_title': f"Review {event.title}",
        'event': event,
        'existing_review': existing_review,
    })


# -------------------------------------------------------------------------
# Event Manager Portal Views
# -------------------------------------------------------------------------

@manager_required
def manager_dashboard_view(request):
    manager = request.user
    my_events = (
        Event.objects.filter(manager=manager)
        .select_related('category')
        .annotate(
            rsvp_count_ann=Count('rsvps', filter=Q(rsvps__status='REGISTERED'), distinct=True),
            attended_count_ann=Count('attendance_records', distinct=True)
        )
        .order_by('-created_at')
    )

    # Attach active session id
    for evt in my_events:
        active_sess = evt.attendance_sessions.filter(status='ACTIVE').first()
        evt.active_session_id = active_sess.id if active_sess else None

    # Predictor for next upcoming event
    next_upcoming = None
    attendance_prediction = None
    now = timezone.now()

    for evt in my_events:
        if evt.status == 'PUBLISHED' and evt.start_time > now:
            next_upcoming = evt
            attendance_prediction = AttendancePredictor.predict_for_event(evt.id)
            break

    return render(request, 'manager/dashboard.html', {
        'page_title': 'Organizer Event Hub',
        'my_events': my_events,
        'next_upcoming_event': next_upcoming,
        'attendance_prediction': attendance_prediction,
    })


@manager_required
def manager_event_create_view(request):
    manager = request.user
    categories = Category.objects.all().order_by('display_order')

    error = None
    similarity_warnings = []

    title = request.POST.get('title', '').strip()
    category_id = request.POST.get('category_id', categories.first().id if categories.exists() else 1)
    summary = request.POST.get('summary', '').strip()
    description = request.POST.get('description', '').strip()
    venue = request.POST.get('venue', '').strip()
    map_link = request.POST.get('map_link', '').strip()
    start_time_str = request.POST.get('start_time', (timezone.now() + timedelta(days=3)).strftime('%Y-%m-%dT10:00'))
    end_time_str = request.POST.get('end_time', (timezone.now() + timedelta(days=3, hours=3)).strftime('%Y-%m-%dT13:00'))
    deadline_str = request.POST.get('registration_deadline', (timezone.now() + timedelta(days=2)).strftime('%Y-%m-%dT23:59'))
    capacity = int(request.POST.get('capacity', 100))
    eligibility = request.POST.get('eligibility', 'Open to all students').strip()
    required_materials = request.POST.get('required_materials', 'None').strip()
    tags = request.POST.get('tags', '').strip()
    status = request.POST.get('status', 'PUBLISHED')
    confirmed_duplicate = bool(request.POST.get('confirm_duplicate_override'))

    if request.method == 'POST':
        if not title:
            error = 'Event title is required.'
        elif not summary:
            error = 'Please provide a short summary for event cards.'
        elif not description:
            error = 'Full description is required.'
        elif not venue:
            error = 'Please specify the event venue or campus hall.'
        elif capacity < 1:
            error = 'Capacity must be at least 1 spot.'
        else:
            try:
                start_dt = datetime.fromisoformat(start_time_str)
                end_dt = datetime.fromisoformat(end_time_str)
                deadline_dt = datetime.fromisoformat(deadline_str)
            except ValueError:
                error = 'Invalid date format provided.'
                start_dt = end_dt = deadline_dt = None

            if start_dt and end_dt and deadline_dt:
                if start_dt >= end_dt:
                    error = 'Event end time must be after the start time.'
                elif deadline_dt > start_dt:
                    error = 'Registration deadline cannot be after the event start time.'
                else:
                    # Check duplicate collision
                    sim_check = EventSimilarityChecker.check({
                        'title': title,
                        'description': description,
                        'venue': venue,
                        'start_time': start_dt,
                        'end_time': end_dt,
                        'manager_id': manager.id
                    })

                    if sim_check['has_warnings'] and not confirmed_duplicate:
                        similarity_warnings = sim_check['warnings']
                    else:
                        event = Event.objects.create(
                            manager=manager,
                            category_id=category_id,
                            title=title,
                            summary=summary,
                            description=description,
                            venue=venue,
                            map_link=map_link or None,
                            start_time=start_dt,
                            end_time=end_dt,
                            registration_deadline=deadline_dt,
                            capacity=capacity,
                            eligibility=eligibility,
                            required_materials=required_materials,
                            status=status,
                            tags=tags or None
                        )

                        # Handle uploaded cover photo if any
                        cover_file = request.FILES.get('cover_image')
                        if cover_file:
                            up_res = ImageUploadHelper.process_upload(cover_file, sub_dir='covers')
                            if up_res['success']:
                                event.cover_image = up_res['file_path']
                                event.save(update_fields=['cover_image'])

                        messages.success(request, f'Event "{title}" created successfully!')
                        return redirect('event_detail', slug=event.slug)

    return render(request, 'manager/event_create.html', {
        'page_title': 'Create New Event',
        'categories': categories,
        'error': error,
        'similarity_warnings': similarity_warnings,
        'title': title,
        'category_id': int(category_id),
        'summary': summary,
        'description': description,
        'venue': venue,
        'map_link': map_link,
        'start_time': start_time_str,
        'end_time': end_time_str,
        'registration_deadline': deadline_str,
        'capacity': capacity,
        'eligibility': eligibility,
        'required_materials': required_materials,
        'tags': tags,
        'status': status,
    })


@manager_required
def manager_event_edit_view(request, event_id=None):
    eid = event_id or request.GET.get('id')
    event = get_object_or_404(Event, id=eid, manager=request.user)
    categories = Category.objects.all().order_by('display_order')
    faqs = event.faqs.all().order_by('display_order', 'id')
    error = None

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        category_id = int(request.POST.get('category_id', event.category_id))
        summary = request.POST.get('summary', '').strip()
        description = request.POST.get('description', '').strip()
        venue = request.POST.get('venue', '').strip()
        map_link = request.POST.get('map_link', '').strip()
        start_time_str = request.POST.get('start_time', '')
        end_time_str = request.POST.get('end_time', '')
        deadline_str = request.POST.get('registration_deadline', '')
        capacity = int(request.POST.get('capacity', event.capacity))
        eligibility = request.POST.get('eligibility', '').strip()
        required_materials = request.POST.get('required_materials', '').strip()
        tags = request.POST.get('tags', '').strip()
        status = request.POST.get('status', event.status)

        if not title or not summary or not description or not venue:
            error = 'Please fill in all required fields (title, summary, description, venue).'
        else:
            try:
                event.title = title
                event.category_id = category_id
                event.summary = summary
                event.description = description
                event.venue = venue
                event.map_link = map_link or None
                if start_time_str:
                    event.start_time = datetime.fromisoformat(start_time_str)
                if end_time_str:
                    event.end_time = datetime.fromisoformat(end_time_str)
                if deadline_str:
                    event.registration_deadline = datetime.fromisoformat(deadline_str)
                event.capacity = capacity
                event.eligibility = eligibility
                event.required_materials = required_materials
                event.status = status
                event.tags = tags or None

                cover_file = request.FILES.get('cover_image')
                if cover_file:
                    up_res = ImageUploadHelper.process_upload(cover_file, sub_dir='covers')
                    if up_res['success']:
                        event.cover_image = up_res['file_path']

                event.save()

                # Update FAQs
                event.faqs.all().delete()
                faq_questions = request.POST.getlist('faq_question')
                faq_answers = request.POST.getlist('faq_answer')

                for idx, (q, a) in enumerate(zip(faq_questions, faq_answers), 1):
                    q = q.strip()
                    a = a.strip()
                    if q and a:
                        EventFAQ.objects.create(
                            event=event,
                            question=q,
                            answer=a,
                            display_order=idx
                        )

                messages.success(request, 'Event details updated successfully!')
                return redirect('event_detail', slug=event.slug)
            except Exception as e:
                error = f"Failed to update event: {str(e)}"

    return render(request, 'manager/event_edit.html', {
        'page_title': f"Edit Event — {event.title}",
        'event': event,
        'categories': categories,
        'faqs': faqs,
        'error': error,
    })


def manager_attendance_view(request):
    if not request.user.is_authenticated or not (request.user.is_event_manager or request.user.is_event_coordinator or request.user.is_admin_user):
        messages.error(request, "Access restricted to authorized organizers.")
        return redirect('index')

    event_id = request.GET.get('event_id') or request.POST.get('event_id')
    event = get_object_or_404(Event, id=event_id)
    if event.manager != request.user and not request.user.is_admin_user:
        return HttpResponseForbidden("You are not authorized to manage attendance for this event.")
    manager = request.user

    active_session = event.attendance_sessions.filter(status='ACTIVE').order_by('-id').first()

    # Handle "Start Session" & "Stop Session" POST
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'start':
            if not active_session:
                import secrets
                secret = secrets.token_hex(32)
                active_session = AttendanceSession.objects.create(
                    event=event,
                    manager=manager,
                    status='ACTIVE',
                    session_secret=secret
                )
                messages.success(request, 'Attendance session started! Rotating QR and PIN codes are now live.')
                return redirect(f"{request.path}?event_id={event.id}")
        elif action == 'stop':
            if active_session:
                active_session.status = 'STOPPED'
                active_session.stopped_at = timezone.now()
                active_session.save()
                messages.info(request, 'Attendance session stopped. All active rotating QR and PIN codes have been invalidated.')
                return redirect(f"{request.path}?event_id={event.id}")

    # Fetch participant list
    participants = []
    rsvps = event.rsvps.filter(status='REGISTERED').select_related('student').order_by('student__full_name')
    attendance_map = {
        rec.student_id: rec
        for rec in event.attendance_records.all()
    }

    checked_in_count = 0
    total_rsvps = rsvps.count()

    for r in rsvps:
        u = r.student
        att = attendance_map.get(u.id)
        if att:
            checked_in_count += 1
        participants.append({
            'student_id': u.id,
            'full_name': u.full_name,
            'email': u.email,
            'student_code': u.student_id or '—',
            'department': u.department or '—',
            'registered_at': r.registered_at,
            'attendance_id': att.id if att else None,
            'verified_at': att.verified_at if att else None,
            'checkin_method': att.method if att else None,
        })

    absent_count = total_rsvps - checked_in_count
    turnout_pct = round((checked_in_count / total_rsvps) * 100, 1) if total_rsvps > 0 else 0.0

    return render(request, 'manager/attendance.html', {
        'page_title': f"Attendance Session — {event.title}",
        'event': event,
        'active_session': active_session,
        'participants': participants,
        'total_rsvps': total_rsvps,
        'checked_in_count': checked_in_count,
        'absent_count': absent_count,
        'turnout_pct': turnout_pct,
    })


@manager_required
def manager_attendance_export_view(request):
    event_id = request.GET.get('event_id')
    event = get_object_or_404(Event, id=event_id, manager=request.user)
    return AttendanceExcelExporter.export(event, request.user)


@manager_required
def manager_gallery_view(request, event_id=None):
    eid = event_id or request.GET.get('event_id')
    event = get_object_or_404(Event, id=eid, manager=request.user)
    photos = event.photos.all().order_by('-id')

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'upload':
            photo_file = request.FILES.get('photo_file') or request.FILES.get('photo')
            caption = request.POST.get('caption', '').strip()
            loc_name = request.POST.get('location_name', '').strip()
            publish_gps = bool(request.POST.get('publish_gps'))

            if photo_file:
                res = ImageUploadHelper.process_upload(photo_file, sub_dir='photos')
                if res['success']:
                    lat = res['latitude'] if (publish_gps and res['has_gps']) else None
                    lng = res['longitude'] if (publish_gps and res['has_gps']) else None
                    EventPhoto.objects.create(
                        event=event,
                        manager=request.user,
                        file_path=res['file_path'],
                        original_name=res['original_name'],
                        caption=caption or None,
                        latitude=lat,
                        longitude=lng,
                        location_name=loc_name or None,
                        has_exif_gps=res['has_gps'],
                        is_published=True
                    )
                    gps_msg = " (EXIF GPS detected)" if res['has_gps'] else ""
                    messages.success(request, f"Event photo uploaded successfully!{gps_msg}")
                else:
                    messages.error(request, res['error'])
            return redirect(f"{request.path}?event_id={event.id}")

        elif action == 'update_meta':
            photo_id = int(request.POST.get('photo_id', 0))
            photo = get_object_or_404(EventPhoto, id=photo_id, event=event)
            caption = request.POST.get('caption', '').strip()
            loc_name = request.POST.get('location_name', '').strip()
            photo.caption = caption or None
            photo.location_name = loc_name or None
            photo.is_published = bool(request.POST.get('is_published'))
            photo.save()
            messages.success(request, "Photo metadata updated.")
            return redirect(f"{request.path}?event_id={event.id}")

        elif action == 'toggle_visibility':
            photo_id = int(request.POST.get('photo_id', 0))
            photo = get_object_or_404(EventPhoto, id=photo_id, event=event)
            photo.is_published = not photo.is_published
            photo.save()
            messages.info(request, "Photo visibility toggled.")
            return redirect(f"{request.path}?event_id={event.id}")

        elif action == 'delete':
            photo_id = int(request.POST.get('photo_id', 0))
            photo = get_object_or_404(EventPhoto, id=photo_id, event=event)
            photo.delete()
            messages.info(request, "Photo removed from gallery.")
            return redirect(f"{request.path}?event_id={event.id}")

    return render(request, 'manager/gallery.html', {
        'page_title': f"Photo Gallery — {event.title}",
        'event': event,
        'photos': photos,
    })


@manager_required
def manager_retrospective_view(request, event_id=None):
    eid = event_id or request.GET.get('event_id')
    event = get_object_or_404(Event, id=eid, manager=request.user)
    retrospective, _ = EventRetrospective.objects.get_or_create(
        event=event,
        defaults={'manager': request.user}
    )

    if request.method == 'POST':
        retrospective.overview = request.POST.get('overview', '').strip() or None
        retrospective.outcomes = request.POST.get('outcomes', '').strip() or None
        retrospective.what_went_well = request.POST.get('what_went_well', '').strip() or None
        retrospective.challenges = request.POST.get('challenges', '').strip() or None
        retrospective.lessons_learned = request.POST.get('lessons_learned', '').strip() or None
        retrospective.recommendations = request.POST.get('recommendations', '').strip() or None
        retrospective.is_published = bool(request.POST.get('is_published'))
        retrospective.save()

        messages.success(request, "Retrospective report updated successfully!")
        return redirect(f"{request.path}?event_id={event.id}")

    total_rsvps = event.rsvps.filter(status='REGISTERED').count()
    total_attended = event.attendance_records.count()
    turnout_pct = round((total_attended / total_rsvps) * 100, 1) if total_rsvps > 0 else 0.0

    return render(request, 'manager/retrospective.html', {
        'page_title': f"Post-Event Retrospective — {event.title}",
        'event': event,
        'retrospective': retrospective,
        'total_rsvps': total_rsvps,
        'total_attended': total_attended,
        'turnout_pct': turnout_pct,
    })


@manager_required
def manager_credits_view(request, event_id=None):
    eid = event_id or request.GET.get('event_id')
    event = get_object_or_404(Event, id=eid, manager=request.user)
    credits = event.credits.all().order_by('display_order', 'id')

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'add':
            name = request.POST.get('name', '').strip()
            role = request.POST.get('role', '').strip()
            contribution = request.POST.get('contribution', '').strip()
            public_link = request.POST.get('public_link', '').strip()
            display_order_str = request.POST.get('display_order')
            try:
                order_val = int(display_order_str) if display_order_str else credits.count() + 1
            except ValueError:
                order_val = credits.count() + 1

            if name and role:
                OrganizerCredit.objects.create(
                    event=event,
                    name=name,
                    role=role,
                    contribution=contribution or None,
                    public_link=public_link or None,
                    display_order=order_val
                )
                messages.success(request, f"Contributor credit added for {name}.")
            else:
                messages.error(request, "Name and role are required.")
            return redirect(f"{request.path}?event_id={event.id}")

        elif action == 'delete':
            credit_id = int(request.POST.get('credit_id', 0))
            get_object_or_404(OrganizerCredit, id=credit_id, event=event).delete()
            messages.info(request, "Credit entry removed.")
            return redirect(f"{request.path}?event_id={event.id}")

    return render(request, 'manager/credits.html', {
        'page_title': f"Team Credits — {event.title}",
        'event': event,
        'credits': credits,
    })


# -------------------------------------------------------------------------
# JSON API Endpoints (Matched with Frontend JavaScript)
# -------------------------------------------------------------------------

def _parse_json_request(request):
    try:
        if request.body:
            return json.loads(request.body.decode('utf-8'))
    except Exception:
        pass
    return request.POST


@require_POST
def api_bookmark_toggle(request):
    if not request.user.is_authenticated:
        return JsonResponse({'success': False, 'require_login': True, 'error': 'Sign in to bookmark events.'}, status=401)

    data = _parse_json_request(request)
    event_id = int(data.get('event_id', 0))
    event = get_object_or_404(Event, id=event_id)

    bookmark = EventBookmark.objects.filter(student=request.user, event=event).first()
    if bookmark:
        bookmark.delete()
        is_bookmarked = False
    else:
        EventBookmark.objects.create(student=request.user, event=event)
        is_bookmarked = True

    return JsonResponse({
        'success': True,
        'bookmarked': is_bookmarked,
        'event_id': event_id
    })


@require_POST
def api_rsvp_toggle(request):
    if not request.user.is_authenticated:
        return JsonResponse({'success': False, 'require_login': True, 'error': 'Sign in to RSVP for events.'}, status=401)

    if not request.user.is_student:
        return JsonResponse({'success': False, 'error': 'Only student accounts can register for events.'}, status=403)

    data = _parse_json_request(request)
    event_id = int(data.get('event_id', 0))
    action = data.get('action', 'register')

    try:
        with transaction.atomic():
            event = Event.objects.select_for_update().get(id=event_id)

            if event.status != 'PUBLISHED':
                return JsonResponse({'success': False, 'error': 'Registrations are closed for this event.'}, status=400)

            if timezone.now() > event.registration_deadline:
                return JsonResponse({'success': False, 'error': 'The registration deadline has passed.'}, status=400)

            rsvp = EventRSVP.objects.select_for_update().filter(event=event, student=request.user).first()

            if action == 'cancel':
                if not rsvp or rsvp.status != 'REGISTERED':
                    return JsonResponse({'success': False, 'error': 'No active registration found to cancel.'}, status=400)
                rsvp.status = 'CANCELLED'
                rsvp.cancelled_at = timezone.now()
                rsvp.save()
                msg = f"Your reservation for {event.title} has been cancelled."
                status_str = 'CANCELLED'
            else:
                current_count = event.rsvps.filter(status='REGISTERED').count()
                if current_count >= event.capacity:
                    return JsonResponse({'success': False, 'error': 'Event is full! No remaining capacity.'}, status=400)

                if rsvp:
                    rsvp.status = 'REGISTERED'
                    rsvp.cancelled_at = None
                    rsvp.save()
                else:
                    EventRSVP.objects.create(
                        event=event,
                        student=request.user,
                        status='REGISTERED'
                    )
                msg = f"Spot confirmed for {event.title}!"
                status_str = 'REGISTERED'

            updated_count = event.rsvps.filter(status='REGISTERED').count()
            spots_left = max(0, event.capacity - updated_count)

        return JsonResponse({
            'success': True,
            'message': msg,
            'status': status_str,
            'rsvp_count': updated_count,
            'spots_left': spots_left,
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@require_POST
def api_checkin_verify(request):
    if not request.user.is_authenticated or not request.user.is_student:
        return JsonResponse({'success': False, 'error': 'Unauthorized student check-in access.'}, status=403)

    data = _parse_json_request(request)
    event_id = int(data.get('event_id', 0))
    # Accept both 'code' and 'manual_code' fields for backward compatibility
    code = str(data.get('manual_code') or data.get('code') or '').strip()
    raw_method = data.get('method')
    if raw_method:
        if raw_method.upper() in ('PIN', 'MANUAL_CODE'):
            method = 'MANUAL_CODE'
        else:
            method = 'QR_SCAN'
    else:
        if code.isdigit() and len(code) == 6:
            method = 'MANUAL_CODE'
        else:
            method = 'QR_SCAN'
    client_ip = request.META.get('REMOTE_ADDR')

    result = AttendanceService.verify_check_in(
        event_id=event_id,
        submitted_input=code,
        student=request.user,
        method=method,
        client_ip=client_ip
    )

    if result.get('success'):
        result.setdefault('status', 'success')
    else:
        result.setdefault('status', 'error')
        if 'error' in result and 'message' not in result:
            result['message'] = result['error']

    return JsonResponse(result, status=200 if result['success'] else 400)


@require_http_methods(["GET", "POST"])
def api_attendance_token(request):
    if not request.user.is_authenticated or not (request.user.is_event_manager or request.user.is_event_coordinator or request.user.is_admin_user):
        return JsonResponse({'success': False, 'error': 'Unauthorized organizer access.'}, status=403)

    if request.method == 'GET':
        session_id = int(request.GET.get('session_id', 0))
        codes = AttendanceService.get_current_session_codes(session_id, request.user.id)
        if not codes:
            return JsonResponse({'success': False, 'session_stopped': True, 'error': 'Session is stopped or not found.'})

        # Calculate live attendance stats
        event_id = codes['event_id']
        total_rsvps = EventRSVP.objects.filter(event_id=event_id, status='REGISTERED').count()
        checked_in = AttendanceRecord.objects.filter(event_id=event_id).count()
        absent = max(0, total_rsvps - checked_in)
        pct = round((checked_in / total_rsvps) * 100, 1) if total_rsvps > 0 else 0.0

        codes['success'] = True
        codes['stats'] = {
            'checked_in': checked_in,
            'absent': absent,
            'turnout_pct': pct
        }
        return JsonResponse(codes)

    else:
        # POST action = stop
        data = _parse_json_request(request)
        session_id = int(data.get('session_id', 0))
        session_query = AttendanceSession.objects.filter(id=session_id, status='ACTIVE')
        if not request.user.is_admin_user:
            session_query = session_query.filter(Q(manager=request.user) | Q(event__manager=request.user))
        session = session_query.first()
        if session:
            session.status = 'STOPPED'
            session.stopped_at = timezone.now()
            session.save()
            return JsonResponse({'success': True, 'message': 'Attendance session stopped.'})
        return JsonResponse({'success': False, 'error': 'Session not found or already stopped.'}, status=404)


@require_POST
def api_ai_faq_assistant(request):
    data = _parse_json_request(request)
    event_id = int(data.get('event_id', 0))
    question = (data.get('question') or '').strip()

    if not question:
        return JsonResponse({'success': False, 'error': 'Question cannot be blank.'}, status=400)

    event = get_object_or_404(Event.objects.select_related('category'), id=event_id)
    faqs = list(event.faqs.values('question', 'answer'))

    event_dict = {
        'title': event.title,
        'category_name': event.category.name,
        'start_time': event.start_time.strftime('%b %d, %Y %I:%M %p'),
        'end_time': event.end_time.strftime('%I:%M %p'),
        'registration_deadline': event.registration_deadline.strftime('%b %d, %Y %I:%M %p'),
        'venue': event.venue,
        'eligibility': event.eligibility,
        'required_materials': event.required_materials,
        'summary': event.summary,
        'description': event.description,
    }

    result = GeminiClient.answer_event_faq(event_dict, faqs, question)
    return JsonResponse(result)


@require_POST
def api_ai_nl_search(request):
    data = _parse_json_request(request)
    query = (data.get('query') or '').strip()

    if not query:
        return JsonResponse({'success': False, 'error': 'Search query cannot be empty.'}, status=400)

    categories = list(Category.objects.values('slug', 'name'))
    result = GeminiClient.parse_natural_language_search(query, categories)
    return JsonResponse(result)


@require_POST
def api_ai_event_suggest(request):
    if not request.user.is_authenticated or not request.user.is_event_manager:
        return JsonResponse({'success': False, 'error': 'Unauthorized.'}, status=403)

    data = _parse_json_request(request)
    idea = (data.get('idea') or '').strip()

    if not idea:
        return JsonResponse({'success': False, 'error': 'Please provide an event idea prompt.'}, status=400)

    result = GeminiClient.suggest_event_details(idea)
    return JsonResponse(result)


@require_POST
def api_ai_retro_polish(request):
    if not request.user.is_authenticated or not request.user.is_event_manager:
        return JsonResponse({'success': False, 'error': 'Unauthorized.'}, status=403)

    data = _parse_json_request(request)
    result = GeminiClient.polish_retrospective(data)
    return JsonResponse(result)


@require_POST
def api_check_duplicate(request):
    if not request.user.is_authenticated or not request.user.is_event_manager:
        return JsonResponse({'success': False, 'error': 'Unauthorized.'}, status=403)

    data = _parse_json_request(request)
    start_time_val = data.get('start_time')
    end_time_val = data.get('end_time')

    start_dt = None
    end_dt = None
    if start_time_val:
        try:
            start_dt = datetime.fromisoformat(start_time_val)
        except Exception:
            pass
    if end_time_val:
        try:
            end_dt = datetime.fromisoformat(end_time_val)
        except Exception:
            pass

    result = EventSimilarityChecker.check({
        'title': data.get('title', ''),
        'description': data.get('description', ''),
        'venue': data.get('venue', ''),
        'start_time': start_dt,
        'end_time': end_dt,
        'id': int(data.get('id', 0)),
        'manager_id': request.user.id
    })

    return JsonResponse({
        'success': True,
        'has_warnings': result['has_warnings'],
        'warnings': result['warnings']
    })


# -------------------------------------------------------------------------
# STAGE 3 — Prior Approval Workflow Views
# -------------------------------------------------------------------------

@coordinator_required
def coordinator_dashboard_view(request):
    proposals = EventProposal.objects.filter(coordinator=request.user).select_related('department', 'category', 'assigned_hod').order_by('-updated_at')
    
    counts = {
        'total': proposals.count(),
        'drafts': proposals.filter(status='DRAFT').count(),
        'submitted': proposals.filter(status__in=['SUBMITTED', 'UNDER_REVIEW', 'RESUBMITTED']).count(),
        'revisions': proposals.filter(status='REVISION_REQUESTED').count(),
        'approved': proposals.filter(status='APPROVED').count(),
        'rejected': proposals.filter(status='REJECTED').count(),
    }
    
    return render(request, 'coordinator/dashboard.html', {
        'page_title': 'Coordinator Proposals Hub',
        'proposals': proposals,
        'counts': counts,
    })


def _parse_proposal_datetime(date_obj, time_val):
    if not time_val:
        return None
    time_val = str(time_val).strip()
    try:
        if 'T' in time_val:
            dt = datetime.fromisoformat(time_val)
        elif ' ' in time_val:
            dt = datetime.strptime(time_val, '%Y-%m-%d %H:%M:%S')
        else:
            parts = time_val.split(':')
            h = int(parts[0])
            m = int(parts[1]) if len(parts) > 1 else 0
            s = int(parts[2]) if len(parts) > 2 else 0
            from datetime import time as dt_time
            dt = datetime.combine(date_obj, dt_time(hour=h, minute=m, second=s))
    except Exception:
        dt = datetime.combine(date_obj, datetime.min.time())

    if getattr(settings, 'USE_TZ', False):
        if timezone.is_naive(dt):
            dt = timezone.make_aware(dt)
    else:
        if timezone.is_aware(dt):
            dt = timezone.make_naive(dt)
    return dt


@coordinator_required
def proposal_create_view(request):
    categories = Category.objects.all().order_by('display_order')
    departments = Department.objects.all().select_related('hod').order_by('name')
    error = None

    if request.method == 'POST':
        action = request.POST.get('action', 'draft') # 'draft' or 'submit'
        title = request.POST.get('title', '').strip()
        category_id = request.POST.get('category_id') or request.POST.get('category')
        department_id = request.POST.get('department_id') or request.POST.get('department')
        proposed_date_val = request.POST.get('proposed_date')
        start_time_val = request.POST.get('start_time')
        end_time_val = request.POST.get('end_time')
        venue = request.POST.get('venue', '').strip()
        objectives = request.POST.get('objectives', '').strip()
        description = request.POST.get('description', '').strip()
        intended_audience = (request.POST.get('intended_audience') or request.POST.get('target_audience') or 'All Students').strip()
        expected_attendees = str(request.POST.get('expected_attendees', '100')).strip()
        schedule_agenda = (request.POST.get('schedule_agenda') or request.POST.get('agenda') or 'Program Schedule').strip()
        speakers_guests = (request.POST.get('speakers_guests') or request.POST.get('speakers') or '').strip()
        estimated_budget = str(request.POST.get('estimated_budget', '0.00')).strip()
        budget_breakdown = request.POST.get('budget_breakdown', '').strip()
        equipment_facilities = (request.POST.get('equipment_facilities') or request.POST.get('equipment_needed') or '').strip()
        safety_logistics = (request.POST.get('safety_logistics') or request.POST.get('safety_measures') or '').strip()
        additional_notes = request.POST.get('additional_notes', '').strip()
        supporting_file = request.FILES.get('supporting_document')

        if not title:
            error = "Please provide an event title."
        elif not category_id or not department_id:
            error = "Please select both an event category and organizing department."
        elif not proposed_date_val or not start_time_val or not end_time_val:
            error = "Please specify the proposed date, start time, and end time."
        elif not venue:
            error = "Please specify the event venue or location."
        elif not description:
            error = "Please provide a comprehensive event description."
        else:
            try:
                dept = Department.objects.get(id=department_id)
                cat = Category.objects.get(id=category_id)
                parsed_date = datetime.strptime(proposed_date_val, '%Y-%m-%d').date()
                parsed_start = _parse_proposal_datetime(parsed_date, start_time_val)
                parsed_end = _parse_proposal_datetime(parsed_date, end_time_val)
                expected_int = int(expected_attendees) if expected_attendees.isdigit() else 100
                budget_float = float(estimated_budget) if estimated_budget else 0.0

                proposal = EventProposal.objects.create(
                    coordinator=request.user,
                    department=dept,
                    category=cat,
                    title=title,
                    objectives=objectives or description,
                    description=description,
                    intended_audience=intended_audience,
                    expected_attendees=expected_int,
                    proposed_date=parsed_date,
                    start_time=parsed_start,
                    end_time=parsed_end,
                    venue=venue,
                    schedule_agenda=schedule_agenda,
                    speakers_guests=speakers_guests,
                    estimated_budget=budget_float,
                    budget_breakdown=budget_breakdown,
                    equipment_facilities=equipment_facilities,
                    safety_logistics=safety_logistics,
                    additional_notes=additional_notes,
                    supporting_document=supporting_file,
                    status='DRAFT'
                )

                AuditLog.objects.create(
                    actor=request.user,
                    action='PROPOSAL_CREATED',
                    target_type='EventProposal',
                    target_id=proposal.id,
                    details=f"Created proposal '{proposal.title}'",
                    ip_address=request.META.get('REMOTE_ADDR')
                )

                if action == 'submit':
                    if not dept.hod:
                        messages.warning(request, f"Proposal '{proposal.title}' saved as Draft. Notice: The {dept.name} department currently has no assigned HOD, so direct submission is paused.")
                    else:
                        proposal.status = 'SUBMITTED'
                        proposal.assigned_hod = dept.hod
                        proposal.submitted_at = timezone.now()
                        proposal.save()

                        Notification.objects.create(
                            recipient=dept.hod,
                            title="New Event Proposal Awaiting Review 📋",
                            message=f"Event Coordinator {request.user.full_name} submitted a new proposal: '{proposal.title}' for {dept.name}.",
                            notification_type='PROPOSAL_SUBMITTED',
                            link_url=f"/hod/proposals/{proposal.id}/review/"
                        )

                        AuditLog.objects.create(
                            actor=request.user,
                            action='PROPOSAL_SUBMITTED',
                            target_type='EventProposal',
                            target_id=proposal.id,
                            details=f"Submitted to HOD {dept.hod.full_name}",
                            ip_address=request.META.get('REMOTE_ADDR')
                        )
                        messages.success(request, f"Event proposal submitted successfully to HOD {dept.hod.full_name}!")

                else:
                    messages.success(request, f"Draft proposal '{proposal.title}' saved successfully.")

                return redirect('proposal_detail', proposal_id=proposal.id)

            except Exception as e:
                error = f"Error saving proposal: {str(e)}"

    return render(request, 'coordinator/proposal_create.html', {
        'page_title': 'Draft Event Prior-Approval Proposal',
        'categories': categories,
        'departments': departments,
        'error': error,
    })


@coordinator_required
def proposal_detail_view(request, proposal_id):
    proposal = get_object_or_404(
        EventProposal.objects.select_related('department', 'department__hod', 'category', 'coordinator', 'assigned_hod', 'event'),
        id=proposal_id
    )

    is_owner = (proposal.coordinator == request.user)
    is_assigned_hod = (proposal.assigned_hod == request.user or (proposal.department and proposal.department.hod == request.user))
    if not is_owner and not is_assigned_hod and not request.user.is_admin_user:
        return HttpResponseForbidden("You are not authorized to view this event proposal.")

    comments = proposal.comments.select_related('author').order_by('created_at')
    latest_run = proposal.dehv_verification_runs.filter(is_current=True).first() if hasattr(proposal, 'dehv_verification_runs') else None

    return render(request, 'coordinator/proposal_detail.html', {
        'page_title': f"Proposal: {proposal.title}",
        'proposal': proposal,
        'comments': comments,
        'is_owner': is_owner,
        'is_assigned_hod': is_assigned_hod,
        'latest_run': latest_run,
    })


@coordinator_required
def proposal_edit_view(request, proposal_id):
    proposal = get_object_or_404(EventProposal, id=proposal_id)
    if proposal.coordinator != request.user and not request.user.is_admin_user:
        return HttpResponseForbidden("You are not authorized to edit this proposal.")

    if proposal.status not in ['DRAFT', 'REVISION_REQUESTED', 'REJECTED']:
        messages.error(request, f"Proposals currently in '{proposal.status}' state cannot be edited.")
        return redirect('proposal_detail', proposal_id=proposal.id)

    categories = Category.objects.all().order_by('display_order')
    departments = Department.objects.all().select_related('hod').order_by('name')
    error = None

    if request.method == 'POST':
        action = request.POST.get('action', 'save')
        title = request.POST.get('title', '').strip()
        category_id = request.POST.get('category_id') or request.POST.get('category')
        department_id = request.POST.get('department_id') or request.POST.get('department')
        proposed_date_val = request.POST.get('proposed_date')
        start_time_val = request.POST.get('start_time')
        end_time_val = request.POST.get('end_time')
        venue = request.POST.get('venue', '').strip()
        objectives = request.POST.get('objectives', '').strip()
        description = request.POST.get('description', '').strip()
        intended_audience = (request.POST.get('intended_audience') or request.POST.get('target_audience') or proposal.intended_audience).strip()
        expected_attendees = str(request.POST.get('expected_attendees', str(proposal.expected_attendees))).strip()
        schedule_agenda = (request.POST.get('schedule_agenda') or request.POST.get('agenda') or proposal.schedule_agenda).strip()
        speakers_guests = (request.POST.get('speakers_guests') or request.POST.get('speakers') or proposal.speakers_guests or '').strip()
        estimated_budget = str(request.POST.get('estimated_budget', str(proposal.estimated_budget))).strip()
        budget_breakdown = request.POST.get('budget_breakdown', proposal.budget_breakdown or '').strip()
        equipment_facilities = (request.POST.get('equipment_facilities') or request.POST.get('equipment_needed') or proposal.equipment_facilities or '').strip()
        safety_logistics = (request.POST.get('safety_logistics') or request.POST.get('safety_measures') or proposal.safety_logistics or '').strip()
        additional_notes = request.POST.get('additional_notes', proposal.additional_notes or '').strip()
        supporting_file = request.FILES.get('supporting_document')

        if not title:
            error = "Please provide an event title."
        else:
            try:
                dept = Department.objects.get(id=department_id) if department_id else proposal.department
                cat = Category.objects.get(id=category_id) if category_id else proposal.category
                
                proposal.title = title
                proposal.department = dept
                proposal.category = cat
                if proposed_date_val:
                    proposal.proposed_date = datetime.strptime(proposed_date_val, '%Y-%m-%d').date()
                if start_time_val:
                    proposal.start_time = _parse_proposal_datetime(proposal.proposed_date, start_time_val)
                if end_time_val:
                    proposal.end_time = _parse_proposal_datetime(proposal.proposed_date, end_time_val)
                proposal.venue = venue or proposal.venue
                proposal.objectives = objectives or proposal.objectives or description
                proposal.description = description or proposal.description
                proposal.intended_audience = intended_audience
                if expected_attendees.isdigit():
                    proposal.expected_attendees = int(expected_attendees)
                proposal.schedule_agenda = schedule_agenda or proposal.schedule_agenda
                proposal.speakers_guests = speakers_guests
                if estimated_budget:
                    proposal.estimated_budget = float(estimated_budget)
                proposal.budget_breakdown = budget_breakdown
                proposal.equipment_facilities = equipment_facilities
                proposal.safety_logistics = safety_logistics
                proposal.additional_notes = additional_notes
                if supporting_file:
                    proposal.supporting_document = supporting_file

                if action in ['resubmit', 'submit']:
                    if not dept.hod:
                        proposal.save()
                        messages.warning(request, "Changes saved. However, no HOD is assigned to this department to receive the submission.")
                    else:
                        proposal.status = 'SUBMITTED'
                        proposal.assigned_hod = dept.hod
                        proposal.submitted_at = timezone.now()
                        proposal.save()

                        Notification.objects.create(
                            recipient=dept.hod,
                            title="Event Proposal Revised & Resubmitted 🔄",
                            message=f"Coordinator {request.user.full_name} has revised and resubmitted proposal '{proposal.title}'.",
                            notification_type='PROPOSAL_SUBMITTED',
                            link_url=f"/hod/proposals/{proposal.id}/review/"
                        )

                        AuditLog.objects.create(
                            actor=request.user,
                            action='PROPOSAL_RESUBMITTED',
                            target_type='EventProposal',
                            target_id=proposal.id,
                            details="Proposal revised and resubmitted to HOD.",
                            ip_address=request.META.get('REMOTE_ADDR')
                        )
                        messages.success(request, "Proposal successfully resubmitted to HOD!")
                    return redirect('proposal_detail', proposal_id=proposal.id)
                else:
                    proposal.save()
                    messages.success(request, "Proposal changes saved.")
                    return redirect('proposal_detail', proposal_id=proposal.id)

            except Exception as e:
                error = f"Error updating proposal: {str(e)}"

    return render(request, 'coordinator/proposal_edit.html', {
        'page_title': f"Edit Proposal: {proposal.title}",
        'proposal': proposal,
        'categories': categories,
        'departments': departments,
        'error': error,
    })


@require_POST
def proposal_submit_view(request, proposal_id):
    proposal = get_object_or_404(EventProposal, id=proposal_id)
    if proposal.coordinator != request.user and not request.user.is_admin_user:
        return HttpResponseForbidden("Unauthorized submission.")

    if proposal.status not in ['DRAFT', 'REVISION_REQUESTED']:
        messages.error(request, f"Proposal cannot be submitted from status '{proposal.status}'.")
        return redirect('proposal_detail', proposal_id=proposal.id)

    dept = proposal.department
    if not dept or not dept.hod:
        messages.error(request, f"Unable to route submission: Department '{dept.name}' has no assigned Head of Department.")
        return redirect('proposal_detail', proposal_id=proposal.id)

    new_status = 'RESUBMITTED' if proposal.status == 'REVISION_REQUESTED' else 'SUBMITTED'
    proposal.status = new_status
    proposal.assigned_hod = dept.hod
    proposal.submitted_at = timezone.now()
    proposal.save()

    Notification.objects.create(
        recipient=dept.hod,
        title=f"Proposal {new_status.title()} for Review 📋",
        message=f"Coordinator {request.user.full_name} submitted '{proposal.title}' for review.",
        notification_type='PROPOSAL_SUBMITTED',
        link_url=f"/hod/proposals/{proposal.id}/review/"
    )

    AuditLog.objects.create(
        actor=request.user,
        action=f"PROPOSAL_{new_status}",
        target_type='EventProposal',
        target_id=proposal.id,
        details=f"Routed to HOD {dept.hod.full_name}",
        ip_address=request.META.get('REMOTE_ADDR')
    )

    # Trigger fresh DEHV advisory verification snapshot on submission
    try:
        from dehv.services.verifier import DEHVVerifier
        verifier = DEHVVerifier()
        verifier.verify_proposal(proposal=proposal, user=request.user, persist=True)
    except Exception:
        pass

    messages.success(request, f"Proposal submitted to HOD {dept.hod.full_name} for approval!")
    return redirect('proposal_detail', proposal_id=proposal.id)


@require_POST
@login_required(login_url='login')
def proposal_comment_add_view(request, proposal_id):
    proposal = get_object_or_404(EventProposal, id=proposal_id)
    is_owner = (proposal.coordinator == request.user)
    is_hod = (proposal.assigned_hod == request.user or (proposal.department and proposal.department.hod == request.user))

    if not is_owner and not is_hod and not request.user.is_admin_user:
        return HttpResponseForbidden("Unauthorized to comment on this proposal.")

    message_text = request.POST.get('message', '').strip()
    if message_text:
        comment = ProposalComment.objects.create(
            proposal=proposal,
            author=request.user,
            message=message_text
        )

        # Notify other party
        recipient = None
        if request.user == proposal.coordinator:
            recipient = proposal.assigned_hod or (proposal.department.hod if proposal.department else None)
        else:
            recipient = proposal.coordinator

        if recipient and recipient != request.user:
            Notification.objects.create(
                recipient=recipient,
                title="New Comment on Event Proposal 💬",
                message=f"{request.user.full_name} commented on '{proposal.title}': {message_text[:80]}",
                notification_type='HOD_REVIEW',
                link_url=f"/coordinator/proposals/{proposal.id}/" if recipient == proposal.coordinator else f"/hod/proposals/{proposal.id}/review/"
            )

        messages.success(request, "Comment posted.")
    else:
        messages.error(request, "Comment cannot be blank.")

    if is_hod and request.user != proposal.coordinator:
        return redirect('hod_review', proposal_id=proposal.id)
    return redirect('proposal_detail', proposal_id=proposal.id)


@login_required(login_url='login')
def proposal_docx_download_view(request, proposal_id):
    proposal = get_object_or_404(EventProposal, id=proposal_id)
    is_owner = (proposal.coordinator == request.user)
    is_hod = (proposal.assigned_hod == request.user or (proposal.department and proposal.department.hod == request.user))
    if not is_owner and not is_hod and not request.user.is_admin_user:
        return HttpResponseForbidden("Unauthorized to download this proposal report.")

    bio = ProposalDocxGenerator.generate(proposal)
    safe_title = slugify(proposal.title)[:30] or "event"
    filename = f"Proposal_{proposal.id}_{safe_title}.docx"

    response = HttpResponse(
        bio.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


# -------------------------------------------------------------------------
# STAGE 3 — HOD Views
# -------------------------------------------------------------------------

@hod_required
def hod_dashboard_view(request):
    if not request.user.is_authenticated:
        return redirect('login')
    if not (getattr(request.user, 'is_hod', False) or getattr(request.user, 'is_admin_user', False)):
        return HttpResponseForbidden("Access restricted to Heads of Department and Administrators.")

    headed_depts = Department.objects.filter(hod=request.user)
    
    if request.user.is_admin_user:
        proposals_qs = EventProposal.objects.all()
    else:
        proposals_qs = EventProposal.objects.filter(Q(assigned_hod=request.user) | Q(department__in=headed_depts))

    all_proposals = proposals_qs.select_related('department', 'category', 'coordinator', 'event').order_by('-updated_at')

    pending_review = all_proposals.filter(status__in=['SUBMITTED', 'UNDER_REVIEW', 'RESUBMITTED'])
    revision_requested = all_proposals.filter(status='REVISION_REQUESTED')
    approved = all_proposals.filter(status='APPROVED')
    rejected = all_proposals.filter(status='REJECTED')

    status_filter = request.GET.get('status', 'SUBMITTED').upper()
    if status_filter in ['SUBMITTED', 'PENDING']:
        display_proposals = pending_review
        status_filter = 'SUBMITTED'
    elif status_filter == 'APPROVED':
        display_proposals = approved
    elif status_filter == 'REVISION_REQUESTED':
        display_proposals = revision_requested
    elif status_filter == 'REJECTED':
        display_proposals = rejected
    else:
        display_proposals = all_proposals
        status_filter = 'ALL'

    return render(request, 'hod/dashboard.html', {
        'page_title': 'HOD Prior-Approval Portal',
        'departments': headed_depts,
        'headed_depts': headed_depts,
        'proposals': display_proposals,
        'pending_review': pending_review,
        'pending_count': pending_review.count(),
        'approved_count': approved.count(),
        'revision_count': revision_requested.count(),
        'rejected_count': rejected.count(),
        'status_filter': status_filter,
    })


@hod_required
def hod_review_view(request, proposal_id):
    if not request.user.is_authenticated:
        return redirect('login')
    proposal = get_object_or_404(
        EventProposal.objects.select_related('department', 'department__hod', 'category', 'coordinator', 'assigned_hod', 'event'),
        id=proposal_id
    )

    is_hod = (proposal.assigned_hod == request.user or (proposal.department and proposal.department.hod == request.user))
    if not is_hod and not request.user.is_admin_user:
        return HttpResponseForbidden("You are not authorized to review proposals for this department.")

    # Coordinator cannot approve their own submission
    if proposal.coordinator == request.user and not request.user.is_admin_user:
        messages.error(request, "Coordinators are strictly prohibited from approving their own event proposals.")
        return redirect('proposal_detail', proposal_id=proposal.id)

    comments = proposal.comments.select_related('author').order_by('created_at')

    can_decide = (
        (is_hod or request.user.is_admin_user) and
        proposal.status in ['SUBMITTED', 'UNDER_REVIEW', 'RESUBMITTED'] and
        (proposal.coordinator != request.user or request.user.is_admin_user)
    )

    if request.method == 'POST':
        action = request.POST.get('decision') or request.POST.get('action')

        if action == 'approve':
            if proposal.status == 'APPROVED':
                messages.warning(request, f"Proposal '{proposal.title}' has already been approved.")
                return redirect('hod_dashboard')

            if proposal.status not in ['SUBMITTED', 'UNDER_REVIEW', 'RESUBMITTED']:
                messages.error(request, f"Proposal cannot be approved in its current state ({proposal.get_status_display()}).")
                return redirect('hod_dashboard')

            proposal.status = 'APPROVED'
            proposal.reviewed_at = timezone.now()
            proposal.assigned_hod = request.user

            # Convert approved proposal into active Event
            if not proposal.event:
                event = Event.objects.create(
                    manager=proposal.coordinator,
                    category=proposal.category,
                    title=proposal.title,
                    summary=proposal.objectives[:320] if proposal.objectives else proposal.title,
                    description=proposal.description,
                    venue=proposal.venue,
                    start_time=proposal.start_time,
                    end_time=proposal.end_time,
                    registration_deadline=proposal.start_time - timedelta(hours=2),
                    capacity=proposal.expected_attendees,
                    eligibility=proposal.intended_audience,
                    status='PUBLISHED',
                    proposal=proposal
                )
                proposal.event = event
            else:
                proposal.event.status = 'PUBLISHED'
                proposal.event.save()

            proposal.save()

            Notification.objects.create(
                recipient=proposal.coordinator,
                title="Proposal Approved by HOD! 🎉",
                message=f"Your proposal '{proposal.title}' has been approved by HOD {request.user.full_name}. The event is now officially published on CampusPulse.",
                notification_type='PROPOSAL_APPROVED',
                link_url=f"/events/{proposal.event.slug}/"
            )

            AuditLog.objects.create(
                actor=request.user,
                action='PROPOSAL_APPROVED',
                target_type='EventProposal',
                target_id=proposal.id,
                details=f"Approved and published as Event #{proposal.event.id}",
                ip_address=request.META.get('REMOTE_ADDR')
            )

            messages.success(request, f"Event proposal '{proposal.title}' approved successfully! Active event created and published.")
            return redirect('hod_dashboard')

        elif action in ['reject', 'rejection']:
            if proposal.status == 'APPROVED':
                messages.error(request, "An approved proposal cannot be rejected.")
                return redirect('hod_dashboard')

            if proposal.status == 'REJECTED':
                messages.warning(request, "This proposal has already been rejected.")
                return redirect('hod_dashboard')

            reason = request.POST.get('rejection_reason', '').strip() or request.POST.get('reason', '').strip()
            if not reason:
                messages.error(request, "A mandatory rejection reason must be provided.")
            else:
                proposal.status = 'REJECTED'
                proposal.rejection_reason = reason
                proposal.reviewed_at = timezone.now()
                proposal.assigned_hod = request.user
                proposal.save()

                Notification.objects.create(
                    recipient=proposal.coordinator,
                    title="Event Proposal Rejected ⚠️",
                    message=f"HOD {request.user.full_name} rejected proposal '{proposal.title}'. Reason: {reason}",
                    notification_type='PROPOSAL_REJECTED',
                    link_url=f"/coordinator/proposals/{proposal.id}/"
                )

                AuditLog.objects.create(
                    actor=request.user,
                    action='PROPOSAL_REJECTED',
                    target_type='EventProposal',
                    target_id=proposal.id,
                    details=f"Rejected proposal: {reason[:80]}",
                    ip_address=request.META.get('REMOTE_ADDR')
                )

                messages.warning(request, f"Proposal '{proposal.title}' has been marked as Rejected.")
                return redirect('hod_dashboard')

        elif action in ['revision', 'revision_requested', 'request_revision']:
            if proposal.status == 'APPROVED':
                messages.error(request, "An approved proposal cannot be returned for revision.")
                return redirect('hod_dashboard')

            notes = request.POST.get('revision_notes', '').strip() or request.POST.get('reason', '').strip()
            if not notes:
                messages.error(request, "Actionable revision notes must be provided for the coordinator.")
            else:
                proposal.status = 'REVISION_REQUESTED'
                proposal.revision_notes = notes
                proposal.rejection_reason = notes
                proposal.reviewed_at = timezone.now()
                proposal.assigned_hod = request.user
                proposal.save()

                Notification.objects.create(
                    recipient=proposal.coordinator,
                    title="Revisions Requested on Proposal ✏️",
                    message=f"HOD {request.user.full_name} requested revisions on '{proposal.title}': {notes}",
                    notification_type='REVISION_REQUESTED',
                    link_url=f"/coordinator/proposals/{proposal.id}/edit/"
                )

                AuditLog.objects.create(
                    actor=request.user,
                    action='PROPOSAL_REVISION_REQUESTED',
                    target_type='EventProposal',
                    target_id=proposal.id,
                    details=f"Requested revisions: {notes[:80]}",
                    ip_address=request.META.get('REMOTE_ADDR')
                )

                messages.info(request, f"Revisions requested from coordinator {proposal.coordinator.full_name}.")
                return redirect('hod_dashboard')

    latest_run = proposal.dehv_verification_runs.filter(is_current=True).prefetch_related('results').first() if hasattr(proposal, 'dehv_verification_runs') else None
    if not latest_run:
        try:
            from dehv.services.verifier import DEHVVerifier
            verifier = DEHVVerifier()
            latest_run, _ = verifier.verify_proposal(proposal=proposal, user=request.user, persist=True)
        except Exception:
            latest_run = None

    dehv_results = list(latest_run.results.all().order_by('requirement_id')) if latest_run else []
    advisory_summary = None
    if latest_run and dehv_results:
        from dehv.services.reporting import HODReportGenerator
        advisory_summary = HODReportGenerator.generate_advisory_summary(dehv_results)

    evidence_records = proposal.dehv_evidence_records.all() if hasattr(proposal, 'dehv_evidence_records') else []

    return render(request, 'hod/review.html', {
        'page_title': f"Review Proposal: {proposal.title}",
        'proposal': proposal,
        'comments': comments,
        'can_decide': can_decide,
        'latest_run': latest_run,
        'dehv_results': dehv_results,
        'advisory_summary': advisory_summary,
        'evidence_records': evidence_records,
    })


# -------------------------------------------------------------------------
# STAGE 4 — Event Group Chat & Announcements Views
# -------------------------------------------------------------------------

@login_required(login_url='login')
def event_chat_view(request, slug):
    if str(slug).isdigit():
        event = Event.objects.select_related('manager', 'category').filter(Q(id=int(slug)) | Q(slug=slug)).first()
    else:
        event = Event.objects.select_related('manager', 'category').filter(slug=slug).first()

    if not event:
        raise Http404(f"Event '{slug}' not found.")

    user = request.user
    is_manager = (
        event.manager == user or
        user.is_admin_user or
        getattr(user, 'is_coordinator', False) or
        getattr(user, 'is_event_coordinator', False)
    )
    has_rsvp = EventRSVP.objects.filter(event=event, student=user, status='REGISTERED').exists()
    has_attended = AttendanceRecord.objects.filter(event=event, student=user).exists()
    is_eligible = is_manager or has_rsvp or has_attended

    if not is_eligible:
        return HttpResponseForbidden("Access restricted: You must register (RSVP) for this event to access the group chat.")

    if request.method == 'POST':
        content = request.POST.get('content', '').strip()
        is_announcement = bool(request.POST.get('is_announcement'))

        if is_announcement and not is_manager:
            return HttpResponseForbidden("Only authorized event organizers can broadcast announcements.")

        if content:
            msg = EventMessage.objects.create(
                event=event,
                sender=user,
                message=content,
                is_announcement=is_announcement
            )

            if is_announcement:
                for r in event.rsvps.filter(status='REGISTERED').exclude(student=user):
                    Notification.objects.create(
                        recipient=r.student,
                        title=f"📢 Organizer Announcement: {event.title}",
                        message=f"{user.full_name}: {content[:120]}",
                        notification_type='EVENT_ANNOUNCEMENT',
                        link_url=f"/events/{event.id}/chat/"
                    )

            messages.success(request, "Message posted to group chat.")
        return redirect(f"/events/{event.id}/chat/")

    messages_qs = event.chat_messages.select_related('sender').order_by('created_at')[:100]

    return render(request, 'events/chat.html', {
        'page_title': f"Event Chat — {event.title}",
        'event': event,
        'messages': messages_qs,
        'can_announce': is_manager,
        'can_post': is_eligible,
        'is_manager': is_manager,
        'is_eligible': is_eligible,
        'has_rsvp': has_rsvp,
    })


@require_POST
@login_required(login_url='login')
def api_event_chat_send(request, slug):
    if str(slug).isdigit():
        event = Event.objects.filter(Q(id=int(slug)) | Q(slug=slug)).first()
    else:
        event = Event.objects.filter(slug=slug).first()

    if not event:
        return JsonResponse({'success': False, 'error': 'Event not found.'}, status=404)

    user = request.user
    is_manager = (
        event.manager == user or
        user.is_admin_user or
        getattr(user, 'is_coordinator', False) or
        getattr(user, 'is_event_coordinator', False)
    )
    has_rsvp = EventRSVP.objects.filter(event=event, student=user, status='REGISTERED').exists()

    if not is_manager and not has_rsvp:
        return JsonResponse({'success': False, 'error': 'You must RSVP to this event before joining the group conversation.'}, status=403)

    data = _parse_json_request(request)
    message_text = data.get('message', '').strip() or data.get('content', '').strip()
    is_announcement = bool(data.get('is_announcement', False))

    if not message_text:
        return JsonResponse({'success': False, 'error': 'Message cannot be empty.'}, status=400)

    if is_announcement and not is_manager:
        return JsonResponse({'success': False, 'error': 'Only authorized event organizers can broadcast announcements.'}, status=403)

    msg = EventMessage.objects.create(
        event=event,
        sender=user,
        message=message_text,
        is_announcement=is_announcement
    )

    if is_announcement:
        for r in event.rsvps.filter(status='REGISTERED').exclude(student=user):
            Notification.objects.create(
                recipient=r.student,
                title=f"📢 Organizer Announcement: {event.title}",
                message=f"{user.full_name}: {message_text[:120]}",
                notification_type='EVENT_ANNOUNCEMENT',
                link_url=f"/events/{event.id}/chat/"
            )

    return JsonResponse({
        'status': 'success',
        'success': True,
        'message_id': msg.id,
        'sender_name': user.full_name,
        'sender_avatar': user.avatar_url or (user.full_name[:1].upper() if user.full_name else '?'),
        'content': msg.message,
        'message': msg.message,
        'is_announcement': msg.is_announcement,
        'created_at': msg.created_at.strftime('%I:%M %p, %b %d')
    })


@login_required(login_url='login')
def api_event_chat_messages(request, slug):
    if str(slug).isdigit():
        event = Event.objects.filter(Q(id=int(slug)) | Q(slug=slug)).first()
    else:
        event = Event.objects.filter(slug=slug).first()

    if not event:
        return JsonResponse({'success': False, 'error': 'Event not found.'}, status=404)

    user = request.user
    is_manager = (
        event.manager == user or
        user.is_admin_user or
        getattr(user, 'is_coordinator', False) or
        getattr(user, 'is_event_coordinator', False)
    )
    has_rsvp = EventRSVP.objects.filter(event=event, student=user, status='REGISTERED').exists()
    has_attended = AttendanceRecord.objects.filter(event=event, student=user).exists()

    if not is_manager and not has_rsvp and not has_attended:
        return JsonResponse({'success': False, 'error': 'Access denied.'}, status=403)

    since_id = request.GET.get('since_id') or request.GET.get('after_id')
    qs = event.chat_messages.select_related('sender').order_by('created_at')
    if since_id and since_id.isdigit():
        qs = qs.filter(id__gt=int(since_id))

    messages_data = [
        {
            'id': m.id,
            'sender_id': m.sender_id,
            'sender_name': m.sender.full_name,
            'sender_avatar': m.sender.avatar_url or (m.sender.full_name[:1].upper() if m.sender.full_name else '?'),
            'content': m.message,
            'message': m.message,
            'is_announcement': m.is_announcement,
            'is_me': (m.sender_id == request.user.id),
            'created_at': m.created_at.strftime('%I:%M %p')
        }
        for m in qs[:100]
    ]

    return JsonResponse({'status': 'success', 'success': True, 'messages': messages_data})


# -------------------------------------------------------------------------
# STAGE 5 — Event Completion & Certificates Views
# -------------------------------------------------------------------------

@require_POST
@login_required(login_url='login')
def manager_event_end_view(request, event_id):
    event = get_object_or_404(Event, id=event_id)
    if event.manager != request.user and not request.user.is_admin_user:
        return HttpResponseForbidden("You are not authorized to complete this event.")

    if event.status in ['CANCELLED', 'DRAFT']:
        messages.error(request, f"Events in '{event.status}' state cannot be marked completed.")
        return redirect('manager_dashboard')

    # Stop active attendance sessions
    event.attendance_sessions.filter(status='ACTIVE').update(
        status='STOPPED',
        stopped_at=timezone.now()
    )

    event.status = 'COMPLETED'
    event.completed_at = timezone.now()
    event.completed_by = request.user
    event.save()

    # Automatically issue certificates for verified attendees
    issued_count = CertificateService.issue_certificates_for_event(event, request.user)

    AuditLog.objects.create(
        actor=request.user,
        action='EVENT_COMPLETED',
        target_type='Event',
        target_id=event.id,
        details=f"Event marked completed. Issued {issued_count} attendance certificates.",
        ip_address=request.META.get('REMOTE_ADDR')
    )

    messages.success(
        request,
        f"Event '{event.title}' successfully marked as Completed! Live attendance sessions terminated, and {issued_count} attendance certificates were issued to verified attendees."
    )
    return redirect('event_detail', slug=event.slug)


@student_required
def student_certificates_view(request):
    certificates = AttendanceCertificate.objects.filter(
        student=request.user
    ).select_related('event', 'event__category', 'event__manager').order_by('-issue_date')

    return render(request, 'student/certificates.html', {
        'page_title': 'My Attendance Certificates',
        'certificates': certificates,
    })


@login_required(login_url='login')
def certificate_detail_view(request, cert_id):
    cert = get_object_or_404(
        AttendanceCertificate.objects.select_related('event', 'student', 'event__manager', 'event__proposal__department'),
        id=cert_id
    )

    # Server-side ownership check
    if cert.student != request.user and cert.event.manager != request.user and not request.user.is_admin_user:
        return HttpResponseForbidden("You are not authorized to view this certificate.")

    return render(request, 'certificates/certificate_view.html', {
        'page_title': f"Certificate — {cert.event.title}",
        'cert': cert,
    })


@login_required(login_url='login')
def certificate_pdf_download_view(request, cert_id):
    cert = get_object_or_404(
        AttendanceCertificate.objects.select_related('event', 'student', 'event__manager', 'event__proposal__department'),
        id=cert_id
    )

    if cert.student != request.user and cert.event.manager != request.user and not request.user.is_admin_user:
        return HttpResponseForbidden("You are not authorized to download this certificate.")

    pdf_buffer = CertificateService.generate_pdf(cert)
    response = HttpResponse(pdf_buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{cert.certificate_code}.pdf"'
    return response


# -------------------------------------------------------------------------
# STAGE 7 — Post-Event Completion DOCX Report Views
# -------------------------------------------------------------------------

@login_required(login_url='login')
def event_report_docx_download_view(request, event_id):
    event = get_object_or_404(
        Event.objects.select_related('manager', 'category', 'proposal__department'),
        id=event_id
    )

    if event.status != 'COMPLETED':
        messages.error(request, "The post-event completion report is only available after the event is formally concluded.")
        return redirect('event_detail', slug=event.slug)

    is_manager = (event.manager == request.user)
    is_coord = (event.proposal and event.proposal.coordinator == request.user)
    is_hod = (event.proposal and event.proposal.department.hod == request.user)
    if not is_manager and not is_coord and not is_hod and not request.user.is_admin_user:
        return HttpResponseForbidden("You are not authorized to download reports for this event.")

    bio = EventReportDocxGenerator.generate(event)

    # Track report record
    report, created = EventReport.objects.get_or_create(
        event=event,
        defaults={
            'generated_by': request.user,
            'report_file': f"Event_Report_{event.id}.docx",
            'version': 1
        }
    )
    if not created:
        report.version += 1
        report.generated_by = request.user
        report.report_file = f"Event_Report_{event.id}_v{report.version}.docx"
    
    rsvps_count = event.rsvps.filter(status='REGISTERED').count()
    attended_count = event.attendance_records.count()
    report.total_rsvps = rsvps_count
    report.total_attended = attended_count
    report.attendance_rate = round((attended_count / rsvps_count * 100), 1) if rsvps_count > 0 else 0.0
    report.certificates_issued = event.certificates.count()
    report.save()

    safe_title = slugify(event.title)[:30] or "event"
    filename = f"CompletionReport_{event.id}_v{report.version}_{safe_title}.docx"

    response = HttpResponse(
        bio.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


# -------------------------------------------------------------------------
# STAGE 6 — In-App Notifications Center
# -------------------------------------------------------------------------

@login_required(login_url='login')
def notifications_list_view(request):
    notifications = Notification.objects.filter(recipient=request.user).order_by('-created_at')[:60]
    return render(request, 'notifications/index.html', {
        'page_title': 'Notification Center',
        'notifications': notifications,
    })


@require_POST
@login_required(login_url='login')
def api_notification_mark_read(request, notif_id):
    notif = get_object_or_404(Notification, id=notif_id, recipient=request.user)
    notif.is_read = True
    notif.save()
    return JsonResponse({'success': True})


@require_POST
@login_required(login_url='login')
def api_notifications_mark_all_read(request):
    Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    return JsonResponse({'success': True})


@require_POST
@login_required(login_url='login')
def notifications_mark_read_view(request):
    notif_id = request.POST.get('notification_id')
    if notif_id:
        notif = get_object_or_404(Notification, id=notif_id, recipient=request.user)
        notif.is_read = True
        notif.save()
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or '/notifications/'
    return redirect(next_url)


# -------------------------------------------------------------------------
# STAGE 1 / ADMIN — Admin Portal Views
# -------------------------------------------------------------------------

@admin_required
def admin_portal_view(request):
    total_users = User.objects.count()
    students_count = User.objects.filter(role='STUDENT').count()
    managers_count = User.objects.filter(role='EVENT_MANAGER').count()
    coordinators_count = User.objects.filter(role='EVENT_COORDINATOR').count()
    hods_count = User.objects.filter(role='HOD').count()
    admins_count = User.objects.filter(role='ADMIN').count()

    departments = Department.objects.select_related('hod').all()
    proposals_count = EventProposal.objects.count()
    events_count = Event.objects.count()
    recent_audits = AuditLog.objects.select_related('actor').order_by('-created_at')[:15]

    return render(request, 'admin/portal.html', {
        'page_title': 'CampusPulse Administration Portal',
        'total_users': total_users,
        'students_count': students_count,
        'managers_count': managers_count,
        'coordinators_count': coordinators_count,
        'hods_count': hods_count,
        'admins_count': admins_count,
        'departments': departments,
        'proposals_count': proposals_count,
        'events_count': events_count,
        'recent_audits': recent_audits,
    })


@admin_required
def admin_users_view(request):
    departments = Department.objects.all().order_by('name')

    if request.method == 'POST':
        action = request.POST.get('action')
        target_user_id = request.POST.get('user_id')
        target_user = get_object_or_404(User, id=target_user_id)

        if action == 'update_role' or 'role' in request.POST:
            new_role = request.POST.get('role')
            dept_id = request.POST.get('department_id')
            if new_role in dict(User.ROLE_CHOICES):
                old_role = target_user.role
                target_user.role = new_role
                if dept_id:
                    target_user.department_ref = Department.objects.filter(id=dept_id).first()
                    if target_user.department_ref:
                        target_user.department = target_user.department_ref.name
                target_user.save()

                AuditLog.objects.create(
                    actor=request.user,
                    action='ROLE_CHANGED',
                    target_type='User',
                    target_id=target_user.id,
                    details=f"Changed role from {old_role} to {new_role}",
                    ip_address=request.META.get('REMOTE_ADDR')
                )

                Notification.objects.create(
                    recipient=target_user,
                    title="Account Role Updated 🛡️",
                    message=f"An administrator updated your account role to '{target_user.get_role_display()}'.",
                    notification_type='ROLE_ASSIGNMENT'
                )
                messages.success(request, f"Updated role for {target_user.full_name} to {new_role}.")

        elif action == 'toggle_active':
            target_user.is_active = not target_user.is_active
            target_user.save()
            status_str = "activated" if target_user.is_active else "deactivated"
            AuditLog.objects.create(
                actor=request.user,
                action='USER_STATUS_TOGGLED',
                target_type='User',
                target_id=target_user.id,
                details=f"User {status_str}",
                ip_address=request.META.get('REMOTE_ADDR')
            )
            messages.info(request, f"User {target_user.full_name} {status_str}.")

        return redirect('admin_users')

    role_filter = request.GET.get('role')
    query = request.GET.get('q', '').strip()
    users_qs = User.objects.select_related('department_ref').all().order_by('full_name')

    if role_filter:
        users_qs = users_qs.filter(role=role_filter)
    if query:
        users_qs = users_qs.filter(Q(full_name__icontains=query) | Q(email__icontains=query))

    return render(request, 'admin/users.html', {
        'page_title': 'User Management & Roles',
        'users': users_qs,
        'users_list': users_qs,
        'departments': departments,
        'roles': User.ROLE_CHOICES,
        'role_choices': User.ROLE_CHOICES,
        'role_filter': role_filter,
        'search_query': query,
    })


@admin_required
def admin_departments_view(request):
    hod_candidates = User.objects.filter(role__in=['HOD', 'EVENT_COORDINATOR', 'ADMIN', 'EVENT_MANAGER']).order_by('full_name')

    if request.method == 'POST':
        action = request.POST.get('action')
        # Infer action if missing from legacy forms
        if not action:
            if request.POST.get('department_id'):
                action = 'assign_hod'
            elif request.POST.get('name') and request.POST.get('code'):
                action = 'create'

        if action == 'create':
            name = request.POST.get('name', '').strip()
            code = request.POST.get('code', '').strip().upper()
            description = request.POST.get('description', '').strip()
            hod_id = request.POST.get('hod_id', '').strip()

            if not name or not code:
                messages.error(request, "Department name and code are mandatory fields.")
                return redirect('admin_departments')

            if Department.objects.filter(name__iexact=name).exists():
                messages.error(request, f"A department named '{name}' already exists.")
                return redirect('admin_departments')

            if Department.objects.filter(code__iexact=code).exists():
                messages.error(request, f"A department with code '{code}' already exists.")
                return redirect('admin_departments')

            hod_user = User.objects.filter(id=hod_id).first() if hod_id else None
            if hod_id and not hod_user:
                messages.error(request, "Selected HOD candidate user does not exist.")
                return redirect('admin_departments')

            with transaction.atomic():
                dept = Department.objects.create(
                    name=name,
                    code=code,
                    description=description,
                    hod=hod_user
                )
                if hod_user:
                    hod_user.role = 'HOD'
                    hod_user.department_ref = dept
                    hod_user.department = name
                    hod_user.save()

                    Notification.objects.create(
                        recipient=hod_user,
                        title="Assigned as Head of Department 🎓",
                        message=f"You have been assigned as Head of Department for {dept.name}.",
                        notification_type='ROLE_ASSIGNMENT',
                        link_url="/hod/dashboard/"
                    )

                AuditLog.objects.create(
                    actor=request.user,
                    action='DEPARTMENT_CREATED',
                    target_type='Department',
                    target_id=dept.id,
                    details=f"Created department {name} ({code}) with HOD {hod_user.full_name if hod_user else 'None'}",
                    ip_address=request.META.get('REMOTE_ADDR')
                )
                messages.success(request, f"Department '{name}' ({code}) registered successfully.")

        elif action == 'assign_hod':
            dept_id = request.POST.get('department_id')
            hod_id = request.POST.get('hod_id', '').strip()

            dept = Department.objects.filter(id=dept_id).first()
            if not dept:
                messages.error(request, "Specified department does not exist.")
                return redirect('admin_departments')

            old_hod = dept.hod

            with transaction.atomic():
                if hod_id:
                    new_hod = User.objects.filter(id=hod_id).first()
                    if not new_hod:
                        messages.error(request, "Selected candidate user does not exist.")
                        return redirect('admin_departments')

                    if old_hod == new_hod:
                        messages.info(request, f"{new_hod.full_name} is already the active Head of Department for {dept.name}.")
                        return redirect('admin_departments')

                    dept.hod = new_hod
                    dept.save()

                    new_hod.role = 'HOD'
                    new_hod.department_ref = dept
                    new_hod.department = dept.name
                    new_hod.save()

                    # Handle previous HOD replacement
                    if old_hod and old_hod != new_hod:
                        other_headed = Department.objects.filter(hod=old_hod).exclude(id=dept.id).exists()
                        if not other_headed and old_hod.role == 'HOD':
                            old_hod.role = 'EVENT_COORDINATOR'
                            old_hod.save()

                        Notification.objects.create(
                            recipient=old_hod,
                            title="Department Leadership Update ℹ️",
                            message=f"Department leadership for {dept.name} has been transferred to {new_hod.full_name}.",
                            notification_type='ROLE_ASSIGNMENT'
                        )

                    Notification.objects.create(
                        recipient=new_hod,
                        title="Assigned as Head of Department 🎓",
                        message=f"You have been assigned as Head of Department for {dept.name}.",
                        notification_type='ROLE_ASSIGNMENT',
                        link_url="/hod/dashboard/"
                    )

                    AuditLog.objects.create(
                        actor=request.user,
                        action='HOD_ASSIGNED',
                        target_type='Department',
                        target_id=dept.id,
                        details=f"Assigned HOD {new_hod.full_name} (replaced {old_hod.full_name if old_hod else 'None'})",
                        ip_address=request.META.get('REMOTE_ADDR')
                    )

                    if old_hod:
                        messages.success(request, f"The Head of Department for {dept.name} has been updated to {new_hod.full_name}.")
                    else:
                        messages.success(request, f"HOD assigned successfully. {new_hod.full_name} is now Head of Department for {dept.name}.")

                else:
                    # Remove HOD assignment
                    if old_hod:
                        dept.hod = None
                        dept.save()

                        other_headed = Department.objects.filter(hod=old_hod).exclude(id=dept.id).exists()
                        if not other_headed and old_hod.role == 'HOD':
                            old_hod.role = 'EVENT_COORDINATOR'
                            old_hod.save()

                        Notification.objects.create(
                            recipient=old_hod,
                            title="Department Leadership Relinquished ℹ️",
                            message=f"You are no longer assigned as Head of Department for {dept.name}.",
                            notification_type='ROLE_ASSIGNMENT'
                        )

                        AuditLog.objects.create(
                            actor=request.user,
                            action='HOD_REMOVED',
                            target_type='Department',
                            target_id=dept.id,
                            details=f"Removed HOD assignment for {dept.name} (was {old_hod.full_name})",
                            ip_address=request.META.get('REMOTE_ADDR')
                        )
                        messages.success(request, f"HOD assignment removed for {dept.name}.")
                    else:
                        messages.info(request, f"Department '{dept.name}' does not currently have an assigned HOD.")

        return redirect('admin_departments')

    departments = Department.objects.select_related('hod').all().order_by('name')
    return render(request, 'admin/departments.html', {
        'page_title': 'Department Management',
        'departments': departments,
        'hod_candidates': hod_candidates,
    })


@admin_required
def admin_audit_logs_view(request):
    logs = AuditLog.objects.select_related('actor').order_by('-created_at')[:100]
    return render(request, 'admin/audit_logs.html', {
        'page_title': 'System Audit Logs',
        'logs': logs,
    })


# -------------------------------------------------------------------------
# STAGE 8 — Interactive Event Calendar Views
# -------------------------------------------------------------------------

def _get_calendar_events_qs(user):
    """
    Returns an Event queryset filtered by user role permissions:
    - Admin: all events
    - HOD: department events (via proposal or manager) + published/approved campus events
    - Manager: managed events + published/approved campus events
    - Coordinator: coordinator's proposed events + published/approved campus events
    - Student / Anonymous: published and completed campus events
    Pending proposals do NOT appear as confirmed campus events.
    """
    if not getattr(user, 'is_authenticated', False):
        return Event.objects.filter(status__in=['PUBLISHED', 'COMPLETED'])

    if getattr(user, 'is_admin_user', False):
        return Event.objects.all()

    # Base public events
    q_cond = Q(status__in=['PUBLISHED', 'COMPLETED'])

    if getattr(user, 'is_event_manager', False):
        q_cond |= Q(manager=user)

    if getattr(user, 'is_event_coordinator', False):
        q_cond |= Q(proposal__coordinator=user)

    if getattr(user, 'is_hod', False):
        headed_depts = Department.objects.filter(hod=user)
        q_cond |= Q(proposal__department__in=headed_depts)
        if getattr(user, 'department_ref', None):
            q_cond |= Q(proposal__department=user.department_ref)

    return Event.objects.filter(q_cond).distinct()


def calendar_view(request):
    categories = Category.objects.all().order_by('name')
    return render(request, 'calendar/index.html', {
        'page_title': 'Interactive Campus Events Calendar',
        'categories': categories,
    })


@require_http_methods(["GET"])
def api_calendar_events(request):
    category_slug = request.GET.get('category')
    status_filter = request.GET.get('status')

    qs = _get_calendar_events_qs(request.user).select_related('category', 'manager', 'proposal')

    if category_slug and category_slug != 'all':
        qs = qs.filter(category__slug=category_slug)

    if status_filter and status_filter != 'all':
        qs = qs.filter(status=status_filter.upper())

    start_date_str = request.GET.get('start')
    end_date_str = request.GET.get('end')
    if start_date_str and end_date_str:
        try:
            s_dt = datetime.strptime(start_date_str[:10], '%Y-%m-%d')
            e_dt = datetime.strptime(end_date_str[:10], '%Y-%m-%d') + timedelta(days=1)
            qs = qs.filter(start_time__lte=e_dt, end_time__gte=s_dt)
        except Exception:
            pass

    events_data = []
    for event in qs.order_by('start_time'):
        s_date = event.start_time.strftime('%Y-%m-%d') if event.start_time else ''
        e_date = event.end_time.strftime('%Y-%m-%d') if event.end_time else s_date
        s_time_fmt = event.start_time.strftime('%I:%M %p') if event.start_time else ''
        e_time_fmt = event.end_time.strftime('%I:%M %p') if event.end_time else ''

        events_data.append({
            'id': event.id,
            'title': event.title,
            'slug': event.slug or str(event.id),
            'url': f"/events/{event.slug}/" if event.slug else f"/events/{event.id}/",
            'category': event.category.name if event.category else 'General',
            'category_slug': event.category.slug if event.category else 'general',
            'status': event.status,
            'venue': event.venue or 'Campus Venue',
            'manager': event.manager.full_name if event.manager else 'Campus Life',
            'capacity': event.capacity or 100,
            'start_time': event.start_time.isoformat() if event.start_time else '',
            'end_time': event.end_time.isoformat() if event.end_time else '',
            'start_date': s_date,
            'end_date': e_date,
            'start_time_fmt': s_time_fmt,
            'end_time_fmt': e_time_fmt,
            'summary': event.summary or (event.description[:120] if event.description else ''),
        })

    return JsonResponse({'events': events_data, 'count': len(events_data)})

