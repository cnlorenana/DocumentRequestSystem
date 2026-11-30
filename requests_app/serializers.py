from rest_framework import serializers
from django.utils import timezone
from .models import User, DocumentType, DocumentRequest, RequestHistory, Notification

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name', 'email', 'role', 'student_id', 'program']

class DocumentTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentType
        fields = ['id', 'name', 'description', 'requirements_guide', 'processing_days', 'is_active']

class RequestHistorySerializer(serializers.ModelSerializer):
    updated_by_name = serializers.CharField(source='updated_by.get_full_name', read_only=True)

    class Meta:
        model = RequestHistory
        fields = ['id', 'status', 'remarks', 'updated_by_name', 'timestamp']

class DocumentRequestSerializer(serializers.ModelSerializer):
    document_type_name = serializers.CharField(source='document_type.name', read_only=True)
    student_name = serializers.CharField(source='student.get_full_name', read_only=True)
    student_id_number = serializers.CharField(source='student.student_id', read_only=True)
    assigned_staff_name = serializers.CharField(source='assigned_staff.get_full_name', read_only=True)
    history = RequestHistorySerializer(many=True, read_only=True)
    turnaround_hours = serializers.ReadOnlyField()

    class Meta:
        model = DocumentRequest
        fields = [
            'id', 'request_number', 'student', 'student_name', 'student_id_number',
            'document_type', 'document_type_name', 'copies', 'purpose', 'attachment',
            'status', 'assigned_staff', 'assigned_staff_name', 'rejection_reason',
            'released_at', 'recipient_name', 'delivery_method', 'turnaround_hours',
            'created_at', 'updated_at', 'history'
        ]
        read_only_fields = [
            'request_number', 'student', 'status', 'assigned_staff',
            'rejection_reason', 'released_at', 'recipient_name', 'delivery_method'
        ]

    def validate_attachment(self, value):
        if value:
            max_size = 5 * 1024 * 1024  # 5 MB limit
            if value.size > max_size:
                raise serializers.ValidationError("Attachment size must not exceed 5MB.")
            allowed_ext = ['.pdf', '.jpg', '.jpeg', '.png']
            if not any(value.name.lower().endswith(ext) for ext in allowed_ext):
                raise serializers.ValidationError("Only PDF, JPG, and PNG files are allowed.")
        return value

class RequestTransitionSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=DocumentRequest.Status.choices)
    remarks = serializers.CharField(required=False, allow_blank=True)
    assigned_staff_id = serializers.IntegerField(required=False, allow_null=True)
    rejection_reason = serializers.CharField(required=False, allow_blank=True)
    recipient_name = serializers.CharField(required=False, allow_blank=True)
    delivery_method = serializers.CharField(required=False, allow_blank=True)

    VALID_TRANSITIONS = {
        'SUBMITTED': ['UNDER_VERIFICATION', 'REJECTED'],
        'UNDER_VERIFICATION': ['FOR_PROCESSING', 'REJECTED'],
        'FOR_PROCESSING': ['READY_FOR_RELEASE', 'REJECTED'],
        'READY_FOR_RELEASE': ['RELEASED'],
        'RELEASED': [],
        'REJECTED': [],
    }

    def validate(self, attrs):
        instance = self.context['request_obj']
        new_status = attrs['status']
        allowed = self.VALID_TRANSITIONS.get(instance.status, [])

        if new_status not in allowed:
            raise serializers.ValidationError(
                f"Cannot transition from {instance.status} to {new_status}. Allowed: {allowed}"
            )
        if new_status == 'REJECTED' and not attrs.get('rejection_reason'):
            raise serializers.ValidationError({"rejection_reason": "Rejection reason is required."})
        if new_status == 'RELEASED':
            if not attrs.get('recipient_name') or not attrs.get('delivery_method'):
                raise serializers.ValidationError(
                    "Both recipient_name and delivery_method are required when releasing a document."
                )
        return attrs

class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'title', 'message', 'is_read', 'created_at']