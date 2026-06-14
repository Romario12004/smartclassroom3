from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    MonitoringSessionViewSet,
    AIAttendanceViewSet,
    AIBehaviorAlertViewSet,
    AIDashboardAPIView,
    AIReportAPIView,
    AIFilteredDataAPIView,
    MobileClassAttendanceAPIView,
    MobileDashboardAPIView,
    MobileStudentReportAPIView,
    MobileStatsAPIView,
    MobileSearchStudentAPIView,
    MobileLiveAlertsAPIView,
)
from web_apis.views import ReceiveAILectureMetricsView

router = DefaultRouter()
router.register('sessions', MonitoringSessionViewSet, basename='ai-sessions')
router.register('attendance', AIAttendanceViewSet, basename='ai-attendance')
router.register('behavior-alerts', AIBehaviorAlertViewSet, basename='ai-behavior-alerts')

urlpatterns = [
    path('', include(router.urls)),
    path('dashboard/', AIDashboardAPIView.as_view(), name='ai-dashboard'),
    path('report/', AIReportAPIView.as_view(), name='ai-report'),
    
    # API لزميلك الـ AI - جلب بيانات مفلترة
    path('colleague/filtered-data/', AIFilteredDataAPIView.as_view(), name='ai-colleague-filtered'),
    
    # Mobile APIs for Flutter
    path('mobile/class-attendance/', MobileClassAttendanceAPIView.as_view(), name='mobile-class-attendance'),
    path('mobile/dashboard/', MobileDashboardAPIView.as_view(), name='mobile-dashboard'),
    path('mobile/student-report/', MobileStudentReportAPIView.as_view(), name='mobile-student-report'),
    path('mobile/stats/', MobileStatsAPIView.as_view(), name='mobile-stats'),
    path('mobile/search-student/', MobileSearchStudentAPIView.as_view(), name='mobile-search'),
    path('mobile/live-alerts/', MobileLiveAlertsAPIView.as_view(), name='mobile-live-alerts'),

    # Receive AI lecture metrics from external AI script
    path('lecture-metrics/', ReceiveAILectureMetricsView.as_view(), name='ai-lecture-metrics'),
    path('lecture-metrics/<int:lecture_id>/', ReceiveAILectureMetricsView.as_view(), name='ai-lecture-metrics-detail'),
]