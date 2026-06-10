from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)
from .api_views import (
    CustomUserViewSet, SubjectViewSet, EnrollmentViewSet,
    MaterialViewSet, VerificationSessionViewSet, AttendanceViewSet,
    RegisterAPIView, ChatbotView, DashboardAPIView, ProfileAPIView,
    ForgotPasswordAPIView, VerifyOTPAPIView, ResetPasswordAPIView,
    subjects_with_materials, materials_filter, fallback_latest_materials, smart_unified_api,
    UserProfileAPIView, AskQuestionAPIView, NotificationViewSet, CustomTokenObtainPairView
)

router = DefaultRouter()
router.register(r'users', CustomUserViewSet, basename='user')
router.register(r'subjects', SubjectViewSet, basename='subject')
router.register(r'enrollments', EnrollmentViewSet, basename='enrollment')
router.register(r'materials', MaterialViewSet, basename='material')
router.register(r'sessions', VerificationSessionViewSet, basename='verification')
router.register(r'attendance', AttendanceViewSet, basename='attendance')
router.register(r'notifications', NotificationViewSet, basename='notification')

urlpatterns = [
    # Auth
    path('auth/register/', RegisterAPIView.as_view(), name='api-register'),
    path('auth/login/', CustomTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('auth/forgot-password/', ForgotPasswordAPIView.as_view(), name='api-forgot-password'),
    path('auth/verify-otp/', VerifyOTPAPIView.as_view(), name='api-verify-otp'),
    path('auth/reset-password/', ResetPasswordAPIView.as_view(), name='api-reset-password'),
    
    # Custom Logic Endpoints
    path('subjects-with-materials/<int:pk>/', subjects_with_materials, name='subjects-with-materials'),
    path('materials-filter/', materials_filter, name='materials-filter'),
    path('fallback/', fallback_latest_materials, name='fallback-latest'),
    
    # Smart Unified Endpoints
    path('smart/subjects/<int:pk>/', smart_unified_api, name='smart-subject-detail'),
    path('smart/subjects/<int:pk>/materials/', smart_unified_api, {'materials_only': True}, name='smart-subject-materials'),
    path('smart/materials/', smart_unified_api, name='smart-materials-filter'),

    # Standard ViewSets
    path('chatbot/', ChatbotView.as_view(), name='chatbot'),
    path('dashboard/', DashboardAPIView.as_view(), name='dashboard'),
    path('profile/', ProfileAPIView.as_view(), name='profile'),
    path('user-profile/', UserProfileAPIView.as_view(), name='user-profile'),
    path('ask-question/', AskQuestionAPIView.as_view(), name='ask-question'),
    path('', include(router.urls)),
]
