from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, DocumentType, DocumentRequest, RequestHistory, Notification

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'role', 'student_id')
    fieldsets = UserAdmin.fieldsets + (
        ('Capstone Role Info', {'fields': ('role', 'student_id', 'program')}),
    )

@admin.register(DocumentType)
class DocumentTypeAdmin(admin.ModelAdmin):
    list_display = ('name', 'processing_days', 'is_active')

@admin.register(DocumentRequest)
class DocumentRequestAdmin(admin.ModelAdmin):
    list_display = ('request_number', 'student', 'document_type', 'status', 'assigned_staff', 'created_at')
    list_filter = ('status', 'document_type')
    search_fields = ('request_number', 'student__username', 'student__last_name')

admin.site.register(RequestHistory)
admin.site.register(Notification)