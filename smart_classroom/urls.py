from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

schema_view = get_schema_view(
    openapi.Info(
        title="Smart Classroom API",
        default_version='v1',
        description="Comprehensive API for Smart Classroom Management",
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
)

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # Existing Mobile/General APIs
    path('api/', include('accounts.api_urls')),
    path('api/chatbot/', include('chatbot.urls')),
    
    # Web-Specific APIs
    path('api/web/', include('web_apis.urls')),

    # AI Monitoring (camera face-recognition + YOLO behavior)
    path('api/ai/', include('ai_monitoring.urls')),
    
    # Web views (if any)
    path('', include('accounts.urls')),
    
    # API Documentation (Swagger & ReDoc)
    path('api/docs/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('api/redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
