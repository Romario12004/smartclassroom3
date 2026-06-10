from django.contrib import admin
from .models import (
    Course, Lecture, Student, WebAttendance, AttentionRecord,
    StudentLectureStatus, StudentQuestion, ChatbotSlide,
    ChatbotQuestion, ChatbotQuestionInteraction, ChatbotConversation,
    WebStudentPerformance, LectureEvaluationDetail,
    SensorThreshold, SensorReading, DistractionEvent, CommandLog
)

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'instructor', 'created_at']
    search_fields = ['name', 'code']

@admin.register(Lecture)
class LectureAdmin(admin.ModelAdmin):
    list_display = ['title', 'course', 'date', 'day', 'room', 'is_active']
    list_filter = ['course', 'day', 'date', 'is_active']
    search_fields = ['title']

@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ['student_id', 'user']
    search_fields = ['student_id', 'user__username']

@admin.register(WebAttendance)
class WebAttendanceAdmin(admin.ModelAdmin):
    list_display = ['student', 'lecture', 'is_present', 'week_number']
    list_filter = ['is_present', 'week_number']

@admin.register(AttentionRecord)
class AttentionRecordAdmin(admin.ModelAdmin):
    list_display = ['student', 'lecture', 'attention_rate']

@admin.register(StudentLectureStatus)
class StudentLectureStatusAdmin(admin.ModelAdmin):
    list_display = ['student', 'lecture', 'status', 'recorded_at']
    list_filter = ['status']

@admin.register(StudentQuestion)
class StudentQuestionAdmin(admin.ModelAdmin):
    list_display = ['student', 'lecture', 'question_text', 'is_anonymous', 'is_answered']
    list_filter = ['is_anonymous', 'is_answered']

@admin.register(ChatbotSlide)
class ChatbotSlideAdmin(admin.ModelAdmin):
    list_display = ['file_name', 'lecture', 'uploaded_date', 'status']
    list_filter = ['status']

@admin.register(ChatbotQuestion)
class ChatbotQuestionAdmin(admin.ModelAdmin):
    list_display = ['question_text', 'lecture', 'student_count', 'created_at']

@admin.register(ChatbotQuestionInteraction)
class ChatbotQuestionInteractionAdmin(admin.ModelAdmin):
    list_display = ['student', 'question', 'asked_at']

@admin.register(ChatbotConversation)
class ChatbotConversationAdmin(admin.ModelAdmin):
    list_display = ['student', 'lecture', 'question', 'is_correct']

@admin.register(WebStudentPerformance)
class WebStudentPerformanceAdmin(admin.ModelAdmin):
    list_display = ['student', 'lecture', 'comprehension_score', 'engagement_score']

@admin.register(LectureEvaluationDetail)
class LectureEvaluationDetailAdmin(admin.ModelAdmin):
    list_display = ['lecture', 'audio_clarity', 'body_language', 'evaluated_at']


@admin.register(SensorThreshold)
class SensorThresholdAdmin(admin.ModelAdmin):
    list_display = ['sensor_name', 'low_value', 'high_value', 'critical_value']
    search_fields = ['sensor_name']

@admin.register(SensorReading)
class SensorReadingAdmin(admin.ModelAdmin):
    list_display = ['created_at', 'temperature', 'light', 'sound', 'flame']
    list_filter = ['created_at']

@admin.register(DistractionEvent)
class DistractionEventAdmin(admin.ModelAdmin):
    list_display = ['start_time', 'end_time', 'duration_seconds']
    list_filter = ['start_time', 'end_time']

@admin.register(CommandLog)
class CommandLogAdmin(admin.ModelAdmin):
    list_display = ['command', 'sent_at', 'executed']
    list_filter = ['command', 'executed', 'sent_at']

