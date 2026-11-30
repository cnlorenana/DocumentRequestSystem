from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from requests_app.web_views import staff_login_view, staff_logout_view, staff_dashboard_view, update_request_web

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('requests_app.urls')),
    # OpenAPI / Swagger
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/schema/swagger-ui/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    # Records Office Web Portal
    path('portal/login/', staff_login_view, name='staff-login'),
    path('portal/logout/', staff_logout_view, name='staff-logout'),
    path('portal/dashboard/', staff_dashboard_view, name='staff-dashboard'),
    path('portal/request/<int:pk>/update/', update_request_web, name='update-request-web'),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)