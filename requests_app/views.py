from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from django.contrib.auth import authenticate
from django.utils import timezone
from django.db import transaction

from .models import User, DocumentType, DocumentRequest, RequestHistory, Notification
from .serializers import (
    UserSerializer, DocumentTypeSerializer, DocumentRequestSerializer,
    RequestTransitionSerializer, NotificationSerializer
)
from .permissions import IsStaffOrAdmin, IsOwnerOrStaff

class LoginAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        user = authenticate(username=username, password=password)
        if not user:
            return Response({"detail": "Invalid credentials."}, status=status.HTTP_401_UNAUTHORIZED)
        token, _ = Token.objects.get_or_create(user=user)
        return Response({
            "token": token.key,
            "user": UserSerializer(user).data
        })

class DocumentTypeViewSet(viewsets.ModelViewSet):
    queryset = DocumentType.objects.filter(is_active=True)
    serializer_class = DocumentTypeSerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [IsAuthenticated()]
        return [IsStaffOrAdmin()]

class DocumentRequestViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentRequestSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['request_number', 'document_type__name', 'student__last_name']
    ordering_fields = ['created_at', 'status']
    ordering = ['-created_at']

    def get_queryset(self):
        user = self.request.user
        qs = DocumentRequest.objects.select_related('student', 'document_type', 'assigned_staff').prefetch_related('history')
        status_param = self.request.query_params.get('status')
        if status_param:
            qs = qs.filter(status=status_param)
        if user.role in ['STAFF', 'ADMIN']:
            return qs
        return qs.filter(student=user)

    def get_permissions(self):
        if self.action in ['retrieve', 'list', 'create']:
            return [IsAuthenticated(), IsOwnerOrStaff()]
        return [IsStaffOrAdmin()]

    @transaction.atomic
    def perform_create(self, serializer):
        doc_request = serializer.save(student=self.request.user, status=DocumentRequest.Status.SUBMITTED)
        RequestHistory.objects.create(
            request=doc_request,
            status=DocumentRequest.Status.SUBMITTED,
            remarks="Request submitted by student.",
            updated_by=self.request.user
        )

    @action(detail=True, methods=['patch'], permission_classes=[IsStaffOrAdmin])
    @transaction.atomic
    def transition(self, request, pk=None):
        doc_request = self.get_object()
        serializer = RequestTransitionSerializer(
            data=request.data, context={'request_obj': doc_request}
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        new_status = data['status']
        doc_request.status = new_status

        if data.get('assigned_staff_id'):
            doc_request.assigned_staff_id = data['assigned_staff_id']
        if new_status == 'REJECTED':
            doc_request.rejection_reason = data.get('rejection_reason', '')
        if new_status == 'RELEASED':
            doc_request.released_at = timezone.now()
            doc_request.recipient_name = data['recipient_name']
            doc_request.delivery_method = data['delivery_method']

        doc_request.save()

        remarks = data.get('remarks') or f"Status updated to {doc_request.get_status_display()}"
        RequestHistory.objects.create(
            request=doc_request,
            status=new_status,
            remarks=remarks,
            updated_by=request.user
        )

        Notification.objects.create(
            user=doc_request.student,
            title=f"Request {doc_request.request_number} Updated",
            message=f"Your request for {doc_request.document_type.name} is now {doc_request.get_status_display()}. {remarks}"
        )

        return Response(DocumentRequestSerializer(doc_request).data)

class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user).order_by('-created_at')

    @action(detail=True, methods=['patch'])
    def mark_read(self, request, pk=None):
        notif = self.get_object()
        notif.is_read = True
        notif.save()
        return Response({"status": "read"})