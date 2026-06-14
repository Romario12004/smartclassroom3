from django.contrib import admin
from .models import MonitoringSession, AIAttendanceRecord, AIBehaviorAlert


@admin.register(MonitoringSession)
class MonitoringSessionAdmin(admin.ModelAdmin):
    list_display = ['id', 'started_at', 'ended_at', 'is_active', 'camera_index']
    list_filter = ['is_active']
    readonly_fields = ['started_at']


@admin.register(AIAttendanceRecord)
class AIAttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ['id', 'student_name', 'student', 'session', 'date', 'timestamp']
    list_filter = ['date', 'session']
    search_fields = ['student_name']
    readonly_fields = ['timestamp', 'date', 'student']


@admin.register(AIBehaviorAlert)
class AIBehaviorAlertAdmin(admin.ModelAdmin):
    list_display = ['id', 'student_name', 'behavior', 'student', 'session', 'date', 'timestamp']
    list_filter = ['date', 'behavior', 'session']
    search_fields = ['student_name', 'behavior']
    readonly_fields = ['timestamp', 'date', 'student']
