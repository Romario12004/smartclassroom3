from django.conf import settings
from django.apps import apps
from rest_framework import serializers
from .models import MonitoringSession, AIAttendanceRecord, AIBehaviorAlert


class MonitoringSessionSerializer(serializers.ModelSerializer):
    attendance_count = serializers.SerializerMethodField()
    alert_count = serializers.SerializerMethodField()
    duration_seconds = serializers.SerializerMethodField()

    class Meta:
        model = MonitoringSession
        fields = [
            'id', 'started_at', 'ended_at', 'is_active',
            'camera_index', 'notes',
            'attendance_count', 'alert_count', 'duration_seconds',
        ]
        read_only_fields = ['id', 'started_at']

    def get_attendance_count(self, obj):
        return obj.attendance_records.count()

    def get_alert_count(self, obj):
        return obj.behavior_alerts.count()

    def get_duration_seconds(self, obj):
        if obj.ended_at:
            return int((obj.ended_at - obj.started_at).total_seconds())
        return None


def _resolve_student(student_name):
    """Try to match student_name to a User record by first+last name or username."""
    User = apps.get_model(settings.AUTH_USER_MODEL)
    parts = student_name.strip().split(' ', 1)
    try:
        if len(parts) == 2:
            return User.objects.filter(
                first_name__iexact=parts[0],
                last_name__iexact=parts[1]
            ).first()
        return User.objects.filter(username__iexact=student_name).first()
    except Exception:
        return None


class AIAttendanceRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIAttendanceRecord
        fields = ['id', 'session', 'student_name', 'student', 'timestamp', 'date']
        read_only_fields = ['id', 'timestamp', 'date', 'student']

    def create(self, validated_data):
        validated_data['student'] = _resolve_student(
            validated_data.get('student_name', '')
        )
        return super().create(validated_data)


class AIBehaviorAlertSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIBehaviorAlert
        fields = ['id', 'session', 'student_name', 'student', 'behavior', 'timestamp', 'date']
        read_only_fields = ['id', 'timestamp', 'date', 'student']

    def create(self, validated_data):
        validated_data['student'] = _resolve_student(
            validated_data.get('student_name', '')
        )
        return super().create(validated_data)


class BulkAttendanceSerializer(serializers.Serializer):
    """Accept a list of attendance rows (e.g. imported from CSV)."""
    records = serializers.ListField(
        child=serializers.DictField()
    )
    session = serializers.IntegerField(required=False, allow_null=True)


class BulkAlertSerializer(serializers.Serializer):
    """Accept a list of behavior alert rows."""
    records = serializers.ListField(
        child=serializers.DictField()
    )
    session = serializers.IntegerField(required=False, allow_null=True)


# =============================================
# Serializer for AI Colleague Filtered Data API
# =============================================

class AIFilteredDataSerializer(serializers.Serializer):
    """
    Serializer for the filtered data response sent to AI colleague.
    This is a read-only serializer for API responses only.
    """
    attendance = AIAttendanceRecordSerializer(many=True, required=False)
    behavior_alerts = AIBehaviorAlertSerializer(many=True, required=False)
    metadata = serializers.DictField()