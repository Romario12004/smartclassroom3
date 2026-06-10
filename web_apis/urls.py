from django.urls import path, include
from rest_framework import routers
from .views import (
    CourseViewSet, LectureViewSet, StudentViewSet, StudentQuestionViewSet,
    StudentLectureStatusViewSet, ChatbotSlideViewSet, ChatbotQuestionViewSet,
    ChatbotConversationViewSet, WebStudentPerformanceViewSet,
    LectureEvaluationDetailViewSet, WebDashboardAPIView,
    LectureEvaluationsAPIView, AverageClassPerformanceAPIView,
    StartLectureAPIView, ManageLectureScheduleAPIView,
    WebLoginAPIView, ChatbotQuestionsSummaryAPIView,
    receive_sensor_data, send_command, get_latest_readings, get_statistics,
    EmbeddedDashboardAPIView, LiveSensorDataAPIView
)

router = routers.DefaultRouter()
router.register(r'courses', CourseViewSet)
router.register(r'lectures', LectureViewSet)
router.register(r'students', StudentViewSet)
router.register(r'student-questions', StudentQuestionViewSet)
router.register(r'student-status', StudentLectureStatusViewSet)
router.register(r'chatbot-slides', ChatbotSlideViewSet)
router.register(r'chatbot-questions', ChatbotQuestionViewSet)
router.register(r'chatbot-conversations', ChatbotConversationViewSet)
router.register(r'student-performance', WebStudentPerformanceViewSet)
router.register(r'lecture-evaluation-details', LectureEvaluationDetailViewSet)

urlpatterns = [
    path('', include(router.urls)),
    
    # Custom API endpoints
    path('dashboard/', WebDashboardAPIView.as_view(), name='web-dashboard'),
    path('lecture-evaluations/', LectureEvaluationsAPIView.as_view(), name='web-lecture-evaluations'),
    path('average-class-performance/', AverageClassPerformanceAPIView.as_view(), name='web-avg-class-performance'),
    path('start-lecture/', StartLectureAPIView.as_view(), name='web-start-lecture'),
    path('start-lecture/<int:lecture_id>/', StartLectureAPIView.as_view(), name='web-end-lecture'),
    path('manage-schedule/', ManageLectureScheduleAPIView.as_view(), name='web-manage-schedule'),
    path('manage-schedule/<int:lecture_id>/', ManageLectureScheduleAPIView.as_view(), name='web-manage-schedule-detail'),
    path('login/', WebLoginAPIView.as_view(), name='web-login'),
    path('chatbot-questions-summary/', ChatbotQuestionsSummaryAPIView.as_view(), name='web-chatbot-questions-summary'),
    
    # Sensor Data APIs (ESP32)
    path('sensor-data/', receive_sensor_data, name='sensor-data'),
    path('send-command/', send_command, name='send-command'),
    path('latest-readings/', get_latest_readings, name='latest-readings'),
    path('statistics/', get_statistics, name='statistics'),

    # Embedded Dashboard (live sensor data)
    path('embedded-dashboard/', EmbeddedDashboardAPIView.as_view(), name='embedded-dashboard'),
    path('live-sensor-data/', LiveSensorDataAPIView.as_view(), name='live-sensor-data'),
]
