from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import LoginAPIView, DocumentTypeViewSet, DocumentRequestViewSet, NotificationViewSet

router = DefaultRouter()
router.register(r'documents', DocumentTypeViewSet, basename='document-type')
router.register(r'requests', DocumentRequestViewSet, basename='document-request')
router.register(r'notifications', NotificationViewSet, basename='notification')

urlpatterns = [
    path('auth/login/', LoginAPIView.as_view(), name='api-login'),
    path('', include(router.urls)),
]