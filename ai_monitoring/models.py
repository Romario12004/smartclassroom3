from django.db import models
from django.conf import settings


class MonitoringSession(models.Model):
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    camera_index = models.IntegerField(default=0)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-started_at']

    def __str__(self):
        status = 'Active' if self.is_active else 'Ended'
        return f"Session {self.pk} [{status}] {self.started_at:%Y-%m-%d %H:%M}"


class AIAttendanceRecord(models.Model):
    session = models.ForeignKey(
        MonitoringSession,
        on_delete=models.CASCADE,
        related_name='attendance_records',
        null=True, blank=True
    )
    student_name = models.CharField(max_length=255)
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='ai_attendance_records'
    )
    timestamp = models.DateTimeField(auto_now_add=True)
    date = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']
        unique_together = [('session', 'student_name', 'date')]

    def __str__(self):
        return f"{self.student_name} — {self.date}"


class AIBehaviorAlert(models.Model):
    session = models.ForeignKey(
        MonitoringSession,
        on_delete=models.CASCADE,
        related_name='behavior_alerts',
        null=True, blank=True
    )
    student_name = models.CharField(max_length=255)
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='ai_behavior_alerts'
    )
    behavior = models.CharField(max_length=100)
    timestamp = models.DateTimeField(auto_now_add=True)
    date = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.student_name} — {self.behavior} @ {self.timestamp:%H:%M:%S}"