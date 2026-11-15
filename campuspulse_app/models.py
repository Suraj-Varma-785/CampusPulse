from datetime import timedelta
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from django.utils.text import slugify


class Department(models.Model):
    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=20, unique=True)
    description = models.CharField(max_length=255, blank=True, null=True)
    hod = models.ForeignKey('User', on_delete=models.SET_NULL, null=True, blank=True, related_name='headed_departments')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.code})"


class User(AbstractUser):
    ROLE_CHOICES = [
        ('STUDENT', 'Student'),
        ('EVENT_MANAGER', 'Event Manager'),
        ('EVENT_COORDINATOR', 'Event Coordinator'),
        ('HOD', 'Head of Department'),
        ('ADMIN', 'Admin'),
    ]

    role = models.CharField(max_length=30, choices=ROLE_CHOICES, default='STUDENT')
    full_name = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    student_id = models.CharField(max_length=50, blank=True, null=True, help_text="University Roll / ID Number")
    department = models.CharField(max_length=100, blank=True, null=True, help_text="Academic Department / Major")
    department_ref = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name='members')
    year_of_study = models.PositiveSmallIntegerField(blank=True, null=True, help_text="1 to 5")
    interests = models.JSONField(default=list, blank=True, help_text="List of category slugs")
    avatar_url = models.CharField(max_length=255, blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username', 'full_name']

    def __str__(self):
        return f"{self.full_name} ({self.email}) [{self.role}]"

    @property
    def is_event_manager(self):
        return self.role == 'EVENT_MANAGER'

    @property
    def is_student(self):
        return self.role == 'STUDENT'

    @property
    def is_event_coordinator(self):
        return self.role == 'EVENT_COORDINATOR'

    @property
    def is_coordinator(self):
        return self.role == 'EVENT_COORDINATOR'

    @property
    def is_hod(self):
        return self.role == 'HOD'

    @property
    def is_admin_user(self):
        return self.role == 'ADMIN' or self.is_superuser or self.is_staff

    def save(self, *args, **kwargs):
        if not self.username:
            self.username = self.email
        if not self.full_name and (self.first_name or self.last_name):
            self.full_name = f"{self.first_name} {self.last_name}".strip()
        super().save(*args, **kwargs)


class Category(models.Model):
    slug = models.SlugField(max_length=50, unique=True)
    name = models.CharField(max_length=100)
    icon = models.CharField(max_length=50, default='calendar')
    description = models.CharField(max_length=255, blank=True, null=True)
    color = models.CharField(max_length=20, default='#6366f1')
    display_order = models.IntegerField(default=0)

    class Meta:
        ordering = ['display_order', 'name']
        verbose_name_plural = 'Categories'

    def __str__(self):
        return self.name


class Event(models.Model):
    STATUS_CHOICES = [
        ('DRAFT', 'Draft'),
        ('PUBLISHED', 'Published'),
        ('CANCELLED', 'Cancelled'),
        ('COMPLETED', 'Completed'),
    ]

    manager = models.ForeignKey(User, on_delete=models.CASCADE, related_name='managed_events')
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='events')
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True)
    summary = models.CharField(max_length=350)
    description = models.TextField()
    cover_image = models.CharField(max_length=255, blank=True, null=True)
    venue = models.CharField(max_length=150)
    map_link = models.CharField(max_length=255, blank=True, null=True)
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    registration_deadline = models.DateTimeField()
    capacity = models.PositiveIntegerField(default=100)
    eligibility = models.CharField(max_length=255, default='Open to all students')
    required_materials = models.CharField(max_length=255, default='None')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT')
    tags = models.TextField(blank=True, null=True, help_text="Comma-separated tags")
    completed_at = models.DateTimeField(blank=True, null=True)
    completed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='completed_events')
    proposal = models.ForeignKey('EventProposal', on_delete=models.SET_NULL, null=True, blank=True, related_name='events')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['start_time']
        indexes = [
            models.Index(fields=['status', 'start_time']),
        ]

    def __str__(self):
        return f"{self.title} [{self.status}]"

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title) or 'event'
            candidate_slug = base_slug
            idx = 1
            while Event.objects.filter(slug=candidate_slug).exclude(pk=self.pk).exists():
                candidate_slug = f"{base_slug}-{idx}"
                idx += 1
            self.slug = candidate_slug
        if not self.registration_deadline and self.start_time:
            self.registration_deadline = self.start_time - timedelta(hours=2)
        super().save(*args, **kwargs)

    @property
    def rsvp_count(self):
        return self.rsvps.filter(status='REGISTERED').count()

    @property
    def spots_left(self):
        return max(0, self.capacity - self.rsvp_count)

    @property
    def is_full(self):
        return self.spots_left <= 0

    @property
    def tag_list(self):
        if not self.tags:
            return []
        return [t.strip() for t in self.tags.split(',') if t.strip()]


class EventFAQ(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='faqs')
    question = models.CharField(max_length=255)
    answer = models.TextField()
    display_order = models.IntegerField(default=0)

    class Meta:
        ordering = ['display_order', 'id']

    def __str__(self):
        return f"Q: {self.question[:40]}..."


class EventRSVP(models.Model):
    STATUS_CHOICES = [
        ('REGISTERED', 'Registered'),
        ('CANCELLED', 'Cancelled'),
    ]

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='rsvps')
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='rsvps')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='REGISTERED')
    registered_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        unique_together = ('event', 'student')
        indexes = [
            models.Index(fields=['event', 'status']),
        ]

    def __str__(self):
        return f"{self.student.full_name} -> {self.event.title} [{self.status}]"


class EventBookmark(models.Model):
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bookmarks')
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='bookmarks')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('student', 'event')

    def __str__(self):
        return f"{self.student.full_name} bookmarked {self.event.title}"


class AttendanceSession(models.Model):
    STATUS_CHOICES = [
        ('ACTIVE', 'Active'),
        ('STOPPED', 'Stopped'),
    ]

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='attendance_sessions')
    manager = models.ForeignKey(User, on_delete=models.CASCADE, related_name='attendance_sessions')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ACTIVE')
    session_secret = models.CharField(max_length=64)
    started_at = models.DateTimeField(auto_now_add=True)
    stopped_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __init__(self, *args, **kwargs):
        if 'created_by' in kwargs and 'manager' not in kwargs:
            kwargs['manager'] = kwargs.pop('created_by')
        if 'secret_key' in kwargs and 'session_secret' not in kwargs:
            kwargs['session_secret'] = kwargs.pop('secret_key')
        super().__init__(*args, **kwargs)

    @property
    def created_by(self):
        return self.manager

    @created_by.setter
    def created_by(self, val):
        self.manager = val

    @property
    def secret_key(self):
        return self.session_secret

    @secret_key.setter
    def secret_key(self, val):
        self.session_secret = val

    class Meta:
        ordering = ['-id']

    def __str__(self):
        return f"Session #{self.id} for {self.event.title} [{self.status}]"


class AttendanceRecord(models.Model):
    METHOD_CHOICES = [
        ('QR_SCAN', 'QR Scan'),
        ('MANUAL_CODE', 'Manual Code'),
    ]

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='attendance_records')
    session = models.ForeignKey(AttendanceSession, on_delete=models.CASCADE, related_name='records')
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='attendance_records')
    method = models.CharField(max_length=20, choices=METHOD_CHOICES)
    verified_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.CharField(max_length=45, blank=True, null=True)

    class Meta:
        unique_together = ('event', 'student')

    def __str__(self):
        return f"{self.student.full_name} attended {self.event.title} ({self.method})"


class EventPhoto(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='photos')
    manager = models.ForeignKey(User, on_delete=models.CASCADE, related_name='uploaded_photos')
    file_path = models.CharField(max_length=255)
    original_name = models.CharField(max_length=255)
    caption = models.CharField(max_length=255, blank=True, null=True)
    latitude = models.DecimalField(max_digits=10, decimal_places=8, blank=True, null=True)
    longitude = models.DecimalField(max_digits=11, decimal_places=8, blank=True, null=True)
    location_name = models.CharField(max_length=150, blank=True, null=True)
    has_exif_gps = models.BooleanField(default=False)
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f"Photo for {self.event.title} ({self.original_name})"


class EventRetrospective(models.Model):
    event = models.OneToOneField(Event, on_delete=models.CASCADE, related_name='retrospective')
    manager = models.ForeignKey(User, on_delete=models.CASCADE, related_name='retrospectives')
    overview = models.TextField(blank=True, null=True)
    outcomes = models.TextField(blank=True, null=True)
    what_went_well = models.TextField(blank=True, null=True)
    challenges = models.TextField(blank=True, null=True)
    lessons_learned = models.TextField(blank=True, null=True)
    recommendations = models.TextField(blank=True, null=True)
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Retrospective for {self.event.title}"


class OrganizerCredit(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='credits')
    name = models.CharField(max_length=120)
    role = models.CharField(max_length=100)
    contribution = models.CharField(max_length=255, blank=True, null=True)
    public_link = models.CharField(max_length=255, blank=True, null=True)
    display_order = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['display_order', 'id']

    def __str__(self):
        return f"{self.name} - {self.role} ({self.event.title})"


class Review(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='reviews')
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField()
    feedback = models.TextField()
    manager_response = models.TextField(blank=True, null=True)
    responded_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('event', 'student')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.rating}★ by {self.student.full_name} for {self.event.title}"


class RateLimit(models.Model):
    action_key = models.CharField(max_length=100)
    attempts = models.PositiveIntegerField(default=1)
    window_start = models.PositiveIntegerField()

    class Meta:
        unique_together = ('action_key', 'window_start')
        indexes = [
            models.Index(fields=['window_start']),
        ]

    def __str__(self):
        return f"{self.action_key} ({self.attempts} attempts at window {self.window_start})"


class AuditLog(models.Model):
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_actions')
    action = models.CharField(max_length=100)
    target_type = models.CharField(max_length=50)
    target_id = models.PositiveIntegerField(null=True, blank=True)
    details = models.TextField(blank=True, null=True)
    ip_address = models.CharField(max_length=45, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def target_user(self):
        if self.target_type == 'User' and self.target_id:
            return User.objects.filter(id=self.target_id).first()
        return None

    def __str__(self):
        return f"{self.actor} - {self.action} on {self.target_type}#{self.target_id} at {self.created_at}"


class EventProposal(models.Model):
    STATUS_CHOICES = [
        ('DRAFT', 'Draft'),
        ('SUBMITTED', 'Submitted'),
        ('UNDER_REVIEW', 'Under Review'),
        ('REVISION_REQUESTED', 'Revision Requested'),
        ('RESUBMITTED', 'Resubmitted'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('CANCELLED', 'Cancelled'),
    ]

    coordinator = models.ForeignKey(User, on_delete=models.CASCADE, related_name='proposals')
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name='proposals')
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='proposals')
    title = models.CharField(max_length=200)
    objectives = models.TextField(help_text="Objectives and educational/campus benefits")
    description = models.TextField()
    intended_audience = models.CharField(max_length=255, default='All Students')
    expected_attendees = models.PositiveIntegerField(default=100)
    proposed_date = models.DateField()
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    venue = models.CharField(max_length=150)
    schedule_agenda = models.TextField(help_text="Detailed schedule or agenda breakdown")
    speakers_guests = models.TextField(blank=True, null=True, help_text="Resource persons, speakers, or external guests")
    estimated_budget = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    budget_breakdown = models.TextField(blank=True, null=True, help_text="Breakdown of estimated costs")
    equipment_facilities = models.TextField(blank=True, null=True, help_text="AV equipment, labs, seating requirements")
    safety_logistics = models.TextField(blank=True, null=True, help_text="Safety, security, logistics and crowd control")
    additional_notes = models.TextField(blank=True, null=True)
    supporting_document = models.FileField(upload_to='proposals/', blank=True, null=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='DRAFT')
    assigned_hod = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_proposals')
    rejection_reason = models.TextField(blank=True, null=True)
    revision_notes = models.TextField(blank=True, null=True)
    submitted_at = models.DateTimeField(blank=True, null=True)
    reviewed_at = models.DateTimeField(blank=True, null=True)
    docx_file = models.CharField(max_length=255, blank=True, null=True)
    event = models.OneToOneField(Event, on_delete=models.SET_NULL, null=True, blank=True, related_name='proposal_source')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def approved_by(self):
        return self.assigned_hod if self.status == 'APPROVED' else None

    @property
    def target_audience(self):
        return self.intended_audience

    @property
    def agenda(self):
        return self.schedule_agenda

    @property
    def speakers(self):
        return self.speakers_guests

    @property
    def equipment_needed(self):
        return self.equipment_facilities

    @property
    def safety_measures(self):
        return self.safety_logistics

    @property
    def hod_reviewer(self):
        return self.assigned_hod or (self.department.hod if self.department else None)

    @property
    def organizing_club(self):
        return self.department.name if self.department else ''

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f"Proposal #{self.id}: {self.title} [{self.status}]"


class ProposalComment(models.Model):
    proposal = models.ForeignKey(EventProposal, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='proposal_comments')
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Comment by {self.author.full_name} on Proposal #{self.proposal_id}"


class EventMessage(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='chat_messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_event_messages')
    message = models.TextField()
    is_announcement = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def content(self):
        return self.message

    @content.setter
    def content(self, val):
        self.message = val

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        prefix = "[ANNOUNCEMENT] " if self.is_announcement else ""
        return f"{prefix}{self.sender.full_name}: {self.message[:30]}"


class AttendanceCertificate(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='certificates')
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='certificates')
    certificate_code = models.CharField(max_length=64, unique=True)
    issue_date = models.DateField(default=timezone.now)
    pdf_path = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def certificate_id(self):
        return self.certificate_code

    @certificate_id.setter
    def certificate_id(self, val):
        self.certificate_code = val

    @property
    def student_name(self):
        return self.student.full_name if self.student else "Student"

    @property
    def event_title(self):
        return self.event.title if self.event else "Campus Event"

    @property
    def event_date(self):
        return self.event.start_time if self.event else self.issue_date

    @property
    def organizer_name(self):
        if self.event and self.event.manager:
            return self.event.manager.full_name
        return "CampusPulse Authority"

    class Meta:
        unique_together = ('event', 'student')
        ordering = ['-created_at']

    def __str__(self):
        return f"Cert {self.certificate_code} for {self.student.full_name} ({self.event.title})"


class NotificationQuerySet(models.QuerySet):
    def filter(self, *args, **kwargs):
        if 'link' in kwargs:
            kwargs['link_url'] = kwargs.pop('link')
        return super().filter(*args, **kwargs)

    def exclude(self, *args, **kwargs):
        if 'link' in kwargs:
            kwargs['link_url'] = kwargs.pop('link')
        return super().exclude(*args, **kwargs)


class NotificationManager(models.Manager.from_queryset(NotificationQuerySet)):
    pass


class Notification(models.Model):
    objects = NotificationManager()
    TYPE_CHOICES = [
        ('CHAT_MESSAGE', 'Chat Message'),
        ('ANNOUNCEMENT', 'Announcement'),
        ('REMINDER', 'Event Reminder'),
        ('PROPOSAL_SUBMITTED', 'Proposal Submitted'),
        ('HOD_REVIEW', 'HOD Review'),
        ('REVISION_REQUESTED', 'Revision Requested'),
        ('PROPOSAL_APPROVED', 'Proposal Approved'),
        ('PROPOSAL_REJECTED', 'Proposal Rejected'),
        ('CERTIFICATE_ISSUED', 'Certificate Issued'),
        ('ROLE_ASSIGNMENT', 'Role Assignment'),
        ('EVENT_CHAT', 'Event Chat'),
        ('EVENT_ANNOUNCEMENT', 'Event Announcement'),
        ('EVENT_REMINDER', 'Event Reminder'),
    ]

    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=150)
    message = models.TextField()
    notification_type = models.CharField(max_length=50, choices=TYPE_CHOICES)
    link_url = models.CharField(max_length=255, blank=True, null=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __init__(self, *args, **kwargs):
        if 'link' in kwargs and 'link_url' not in kwargs:
            kwargs['link_url'] = kwargs.pop('link')
        super().__init__(*args, **kwargs)

    @property
    def link(self):
        return self.link_url

    @link.setter
    def link(self, val):
        self.link_url = val

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Notification to {self.recipient.email}: {self.title}"


class EventReport(models.Model):
    event = models.OneToOneField(Event, on_delete=models.CASCADE, related_name='completion_report')
    generated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    report_file = models.CharField(max_length=255)
    version = models.PositiveIntegerField(default=1)
    total_rsvps = models.PositiveIntegerField(default=0)
    total_attended = models.PositiveIntegerField(default=0)
    attendance_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0.00)
    certificates_issued = models.PositiveIntegerField(default=0)
    generated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Final Report v{self.version} for {self.event.title}"
