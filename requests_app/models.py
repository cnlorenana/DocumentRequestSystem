import uuid
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone

class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = 'STUDENT', 'Student'
        STAFF = 'STAFF', 'Records Personnel'
        ADMIN = 'ADMIN', 'Administrator'

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT)
    student_id = models.CharField(max_length=50, blank=True, null=True, unique=True)
    program = models.CharField(max_length=100, blank=True)

class DocumentType(models.Model):
    name = models.CharField(max_length=150)
    description = models.TextField()
    requirements_guide = models.TextField(help_text="Required attachments/IDs")
    processing_days = models.PositiveIntegerField(default=3)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

class DocumentRequest(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = 'SUBMITTED', 'Submitted'
        UNDER_VERIFICATION = 'UNDER_VERIFICATION', 'Under Verification'
        FOR_PROCESSING = 'FOR_PROCESSING', 'For Processing'
        READY_FOR_RELEASE = 'READY_FOR_RELEASE', 'Ready for Release'
        RELEASED = 'RELEASED', 'Released'
        REJECTED = 'REJECTED', 'Rejected'

    request_number = models.CharField(max_length=30, unique=True, editable=False)
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='requests')
    document_type = models.ForeignKey(DocumentType, on_delete=models.PROTECT)
    copies = models.PositiveIntegerField(default=1)
    purpose = models.TextField()
    attachment = models.FileField(upload_to='request_attachments/', blank=True, null=True)
    
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.SUBMITTED)
    assigned_staff = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_requests'
    )
    rejection_reason = models.TextField(blank=True)

    released_at = models.DateTimeField(null=True, blank=True)
    recipient_name = models.CharField(max_length=150, blank=True)
    delivery_method = models.CharField(max_length=50, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.request_number:
            year = timezone.now().year
            short_id = uuid.uuid4().hex[:6].upper()
            self.request_number = f"REQ-{year}-{short_id}"
        super().save(*args, **kwargs)

    @property
    def turnaround_hours(self):
        if self.released_at:
            diff = self.released_at - self.created_at
            return round(diff.total_seconds() / 3600, 2)
        return None

class RequestHistory(models.Model):
    request = models.ForeignKey(DocumentRequest, on_delete=models.CASCADE, related_name='history')
    status = models.CharField(max_length=30)
    remarks = models.TextField(blank=True)
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)

class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=150)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)