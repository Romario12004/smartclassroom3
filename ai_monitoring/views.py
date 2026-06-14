from django.db import IntegrityError
from django.db.models import Count
from django.utils import timezone

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema

from .models import MonitoringSession, AIAttendanceRecord, AIBehaviorAlert
from .serializers import (
    MonitoringSessionSerializer,
    AIAttendanceRecordSerializer,
    AIBehaviorAlertSerializer,
    BulkAttendanceSerializer,
    BulkAlertSerializer,
    AIFilteredDataSerializer,
)

# ──────────────────────────────────────────
# Shared response schemas
# ──────────────────────────────────────────

_session_response = openapi.Response('Session object', MonitoringSessionSerializer)
_attendance_response = openapi.Response('Attendance record', AIAttendanceRecordSerializer)
_alert_response = openapi.Response('Behavior alert', AIBehaviorAlertSerializer)

_not_found = openapi.Response('Not found', schema=openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={'detail': openapi.Schema(type=openapi.TYPE_STRING)}
))

_bulk_result = openapi.Response('Bulk import result', schema=openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={
        'created': openapi.Schema(type=openapi.TYPE_INTEGER),
        'skipped': openapi.Schema(type=openapi.TYPE_INTEGER),
    }
))


# ──────────────────────────────────────────
# Session
# ──────────────────────────────────────────

class MonitoringSessionViewSet(viewsets.ModelViewSet):
    """
    Manage camera monitoring sessions.

    Each time the AI script starts, it opens a new session.
    When it stops, it ends the session.
    """
    queryset = MonitoringSession.objects.all()
    serializer_class = MonitoringSessionSerializer
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_summary="Start a new monitoring session",
        operation_description=(
            "Call this when the AI camera script starts.\n\n"
            "Returns the session object including its `id` — "
            "pass this `id` in every attendance and behavior-alert request."
        ),
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'camera_index': openapi.Schema(type=openapi.TYPE_INTEGER, default=0,
                                               description='Camera device index (default 0)'),
                'notes': openapi.Schema(type=openapi.TYPE_STRING, description='Optional notes'),
            }
        ),
        responses={201: _session_response},
        tags=['AI — Sessions'],
    )
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_summary="List all sessions",
        operation_description="Returns all monitoring sessions ordered by most recent first.",
        responses={200: MonitoringSessionSerializer(many=True)},
        tags=['AI — Sessions'],
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_summary="Get session by ID",
        responses={200: _session_response, 404: _not_found},
        tags=['AI — Sessions'],
    )
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_summary="End a session by ID",
        operation_description="Sets `ended_at` to now and marks `is_active = false`.",
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT),
        responses={200: _session_response, 400: openapi.Response('Already ended')},
        tags=['AI — Sessions'],
    )
    @action(detail=True, methods=['post'])
    def end(self, request, pk=None):
        session = self.get_object()
        if not session.is_active:
            return Response({'detail': 'Session already ended.'}, status=status.HTTP_400_BAD_REQUEST)
        session.ended_at = timezone.now()
        session.is_active = False
        session.save()
        return Response(MonitoringSessionSerializer(session).data)

    @swagger_auto_schema(
        operation_summary="End the active session (no ID needed)",
        operation_description=(
            "Ends whichever session is currently active.\n\n"
            "The AI script calls this on shutdown — no need to track the session ID."
        ),
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT),
        responses={200: _session_response, 404: _not_found},
        tags=['AI — Sessions'],
    )
    @action(detail=False, methods=['post'], url_path='end-active')
    def end_active(self, request):
        session = MonitoringSession.objects.filter(is_active=True).first()
        if not session:
            return Response({'detail': 'No active session to end.'}, status=status.HTTP_404_NOT_FOUND)
        session.ended_at = timezone.now()
        session.is_active = False
        session.save()
        return Response(MonitoringSessionSerializer(session).data)

    @swagger_auto_schema(
        operation_summary="Get the currently active session",
        operation_description="Returns the session that is currently running, or 404 if none.",
        responses={200: _session_response, 404: _not_found},
        tags=['AI — Sessions'],
    )
    @action(detail=False, methods=['get'])
    def active(self, request):
        session = MonitoringSession.objects.filter(is_active=True).first()
        if not session:
            return Response({'detail': 'No active session.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(MonitoringSessionSerializer(session).data)


# ──────────────────────────────────────────
# Attendance
# ──────────────────────────────────────────

class AIAttendanceViewSet(viewsets.ModelViewSet):
    """
    Attendance records logged by the AI face-recognition camera.

    The AI script calls `POST /attendance/` each time it recognises a student's face.
    Duplicate records for the same student on the same day are silently ignored.
    """
    queryset = AIAttendanceRecord.objects.select_related('session', 'student').all()
    serializer_class = AIAttendanceRecordSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        if date := params.get('date'):
            qs = qs.filter(date=date)
        if session_id := params.get('session'):
            qs = qs.filter(session_id=session_id)
        if student := params.get('student'):
            qs = qs.filter(student_name__icontains=student)
        return qs

    @swagger_auto_schema(
        operation_summary="Log student attendance",
        operation_description=(
            "Called by the AI script when it recognises a student's face.\n\n"
            "- If the same student is logged again on the same day in the same session, "
            "the existing record is returned (HTTP 200) instead of creating a duplicate.\n"
            "- `student_name` must match the name stored in `student_data.pickle`."
        ),
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['student_name'],
            properties={
                'student_name': openapi.Schema(type=openapi.TYPE_STRING,
                                               example='Ahmed Ali'),
                'session': openapi.Schema(type=openapi.TYPE_INTEGER,
                                          description='Session ID returned by POST /sessions/'),
            }
        ),
        responses={
            201: _attendance_response,
            200: openapi.Response('Already logged today — existing record returned', AIAttendanceRecordSerializer),
        },
        tags=['AI — Attendance'],
    )
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            instance = serializer.save()
            self._link_user(instance)
            return Response(self.get_serializer(instance).data, status=status.HTTP_201_CREATED)
        except IntegrityError:
            record = AIAttendanceRecord.objects.get(
                session_id=request.data.get('session'),
                student_name=request.data.get('student_name'),
                date=timezone.now().date(),
            )
            return Response(AIAttendanceRecordSerializer(record).data, status=status.HTTP_200_OK)

    def _link_user(self, record):
        """Try to link the attendance record to a User account by matching student_name."""
        if record.student or not record.student_name:
            return
        from django.contrib.auth import get_user_model
        User = get_user_model()
        name = record.student_name.strip()
        # Try full name, then username, then first name
        user = (
            User.objects.filter(first_name__iexact=name.split()[0], last_name__iexact=name.split()[-1]).first()
            if len(name.split()) >= 2 else None
        ) or User.objects.filter(username__iexact=name).first() \
          or User.objects.filter(first_name__iexact=name).first()
        if user:
            record.student = user
            record.save(update_fields=['student'])

    @swagger_auto_schema(
        operation_summary="List attendance records",
        operation_description="Supports filtering via query params.",
        manual_parameters=[
            openapi.Parameter('date', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                              description='Filter by date (YYYY-MM-DD)'),
            openapi.Parameter('session', openapi.IN_QUERY, type=openapi.TYPE_INTEGER,
                              description='Filter by session ID'),
            openapi.Parameter('student', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                              description='Filter by student name (partial match)'),
        ],
        responses={200: AIAttendanceRecordSerializer(many=True)},
        tags=['AI — Attendance'],
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_summary="Bulk import attendance from CSV rows",
        operation_description=(
            "Import multiple attendance records at once.\n\n"
            "Accepts the same row format as `attendance_log.csv`:\n"
            "```json\n"
            "{\n"
            '  "session": 1,\n'
            '  "records": [\n'
            '    {"Student": "Ahmed Ali", "Date": "2026-06-11"},\n'
            '    {"Student": "Sara Mohamed", "Date": "2026-06-11"}\n'
            "  ]\n"
            "}\n"
            "```"
        ),
        request_body=BulkAttendanceSerializer,
        responses={200: _bulk_result},
        tags=['AI — Attendance'],
    )
    @action(detail=False, methods=['post'])
    def bulk(self, request):
        serializer = BulkAttendanceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        session_id = serializer.validated_data.get('session')
        session = MonitoringSession.objects.filter(pk=session_id).first() if session_id else None

        created, skipped = 0, 0
        for row in serializer.validated_data['records']:
            student_name = row.get('Student') or row.get('student_name', '')
            date_str = row.get('Date') or row.get('date', '')
            if not student_name:
                skipped += 1
                continue
            try:
                AIAttendanceRecord.objects.get_or_create(
                    session=session,
                    student_name=student_name,
                    date=date_str or timezone.now().date(),
                )
                created += 1
            except Exception:
                skipped += 1

        return Response({'created': created, 'skipped': skipped})


# ──────────────────────────────────────────
# Behavior Alerts
# ──────────────────────────────────────────

class AIBehaviorAlertViewSet(viewsets.ModelViewSet):
    """
    Behavior alerts detected by the YOLO model.

    The AI script calls `POST /behavior-alerts/` each time it detects
    a behaviour (sleeping, using phone, etc.) for a student.
    """
    queryset = AIBehaviorAlert.objects.select_related('session', 'student').all()
    serializer_class = AIBehaviorAlertSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        if date := params.get('date'):
            qs = qs.filter(date=date)
        if session_id := params.get('session'):
            qs = qs.filter(session_id=session_id)
        if student := params.get('student'):
            qs = qs.filter(student_name__icontains=student)
        if behavior := params.get('behavior'):
            qs = qs.filter(behavior__icontains=behavior)
        return qs

    @swagger_auto_schema(
        operation_summary="Log a behavior alert",
        operation_description=(
            "Called by the AI script when YOLO detects a behaviour.\n\n"
            "Common `behavior` values: `sleep`, `phone`, `distracted`.\n\n"
            "Duplicate alerts for the same student + behaviour within the same minute are "
            "deduplicated on the AI script side before this endpoint is called."
        ),
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['student_name', 'behavior'],
            properties={
                'student_name': openapi.Schema(type=openapi.TYPE_STRING, example='Ahmed Ali'),
                'behavior': openapi.Schema(type=openapi.TYPE_STRING, example='sleep'),
                'session': openapi.Schema(type=openapi.TYPE_INTEGER,
                                          description='Session ID returned by POST /sessions/'),
            }
        ),
        responses={201: _alert_response},
        tags=['AI — Behavior Alerts'],
    )
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_summary="List behavior alerts",
        operation_description="Supports filtering via query params.",
        manual_parameters=[
            openapi.Parameter('date', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                              description='Filter by date (YYYY-MM-DD)'),
            openapi.Parameter('session', openapi.IN_QUERY, type=openapi.TYPE_INTEGER,
                              description='Filter by session ID'),
            openapi.Parameter('student', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                              description='Filter by student name (partial match)'),
            openapi.Parameter('behavior', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                              description='Filter by behavior type (partial match)'),
        ],
        responses={200: AIBehaviorAlertSerializer(many=True)},
        tags=['AI — Behavior Alerts'],
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_summary="Bulk import behavior alerts from CSV rows",
        operation_description=(
            "Import multiple behavior alert records at once.\n\n"
            "Accepts the same row format as `behavior_alerts_log.csv`:\n"
            "```json\n"
            "{\n"
            '  "session": 1,\n'
            '  "records": [\n'
            '    {"Student": "Ahmed Ali", "Behavior": "sleep", "Date": "2026-06-11"},\n'
            '    {"Student": "Sara Mohamed", "Behavior": "phone", "Date": "2026-06-11"}\n'
            "  ]\n"
            "}\n"
            "```"
        ),
        request_body=BulkAlertSerializer,
        responses={200: _bulk_result},
        tags=['AI — Behavior Alerts'],
    )
    @action(detail=False, methods=['post'])
    def bulk(self, request):
        serializer = BulkAlertSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        session_id = serializer.validated_data.get('session')
        session = MonitoringSession.objects.filter(pk=session_id).first() if session_id else None

        created, skipped = 0, 0
        for row in serializer.validated_data['records']:
            student_name = row.get('Student') or row.get('student_name', '')
            behavior = row.get('Behavior') or row.get('behavior', '')
            date_str = row.get('Date') or row.get('date', '')
            if not student_name or not behavior:
                skipped += 1
                continue
            try:
                AIBehaviorAlert.objects.create(
                    session=session,
                    student_name=student_name,
                    behavior=behavior,
                    date=date_str or timezone.now().date(),
                )
                created += 1
            except Exception:
                skipped += 1

        return Response({'created': created, 'skipped': skipped})


# ──────────────────────────────────────────
# Dashboard
# ──────────────────────────────────────────

_dashboard_schema = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={
        'active_session': openapi.Schema(type=openapi.TYPE_OBJECT, description='Current session or null'),
        'today': openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'date': openapi.Schema(type=openapi.TYPE_STRING, example='2026-06-11'),
                'students_present': openapi.Schema(type=openapi.TYPE_ARRAY,
                                                   items=openapi.Schema(type=openapi.TYPE_STRING)),
                'attendance_count': openapi.Schema(type=openapi.TYPE_INTEGER),
                'alert_count': openapi.Schema(type=openapi.TYPE_INTEGER),
                'behavior_breakdown': openapi.Schema(type=openapi.TYPE_ARRAY,
                                                     items=openapi.Schema(type=openapi.TYPE_OBJECT)),
                'top_offenders': openapi.Schema(type=openapi.TYPE_ARRAY,
                                                items=openapi.Schema(type=openapi.TYPE_OBJECT)),
            }
        ),
        'totals': openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'sessions': openapi.Schema(type=openapi.TYPE_INTEGER),
                'attendance_records': openapi.Schema(type=openapi.TYPE_INTEGER),
                'behavior_alerts': openapi.Schema(type=openapi.TYPE_INTEGER),
            }
        ),
    }
)


class AIDashboardAPIView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_summary="AI monitoring live dashboard",
        operation_description=(
            "Returns a real-time summary for today:\n\n"
            "- Active session info\n"
            "- List of students detected present\n"
            "- Behavior alert count and breakdown by type\n"
            "- Top 5 students with the most alerts\n"
            "- All-time totals"
        ),
        responses={200: openapi.Response('Dashboard data', schema=_dashboard_schema)},
        tags=['AI — Dashboard & Reports'],
    )
    def get(self, request):
        today = timezone.now().date()

        active_session = MonitoringSession.objects.filter(is_active=True).first()

        today_attendance = AIAttendanceRecord.objects.filter(date=today)
        today_alerts = AIBehaviorAlert.objects.filter(date=today)

        behavior_breakdown = list(
            today_alerts.values('behavior')
            .annotate(count=Count('id'))
            .order_by('-count')
        )

        top_offenders = list(
            today_alerts.values('student_name')
            .annotate(alert_count=Count('id'))
            .order_by('-alert_count')[:5]
        )

        students_present = list(
            today_attendance.values_list('student_name', flat=True).distinct()
        )

        return Response({
            'active_session': MonitoringSessionSerializer(active_session).data if active_session else None,
            'today': {
                'date': today,
                'students_present': students_present,
                'attendance_count': len(students_present),
                'alert_count': today_alerts.count(),
                'behavior_breakdown': behavior_breakdown,
                'top_offenders': top_offenders,
            },
            'totals': {
                'sessions': MonitoringSession.objects.count(),
                'attendance_records': AIAttendanceRecord.objects.count(),
                'behavior_alerts': AIBehaviorAlert.objects.count(),
            },
        })


# ──────────────────────────────────────────
# Report
# ──────────────────────────────────────────

class AIReportAPIView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_summary="AI monitoring date-range report",
        operation_description=(
            "Returns aggregated statistics for a date range.\n\n"
            "All filters are optional — omit both `from` and `to` for all-time data."
        ),
        manual_parameters=[
            openapi.Parameter('from', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                              description='Start date (YYYY-MM-DD)', required=False),
            openapi.Parameter('to', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                              description='End date (YYYY-MM-DD)', required=False),
        ],
        responses={
            200: openapi.Response('Report data', schema=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'range': openapi.Schema(type=openapi.TYPE_OBJECT),
                    'attendance_by_date': openapi.Schema(type=openapi.TYPE_ARRAY,
                                                         items=openapi.Schema(type=openapi.TYPE_OBJECT),
                                                         description='[{date, count}]'),
                    'alerts_by_date': openapi.Schema(type=openapi.TYPE_ARRAY,
                                                     items=openapi.Schema(type=openapi.TYPE_OBJECT),
                                                     description='[{date, count}]'),
                    'behavior_totals': openapi.Schema(type=openapi.TYPE_ARRAY,
                                                      items=openapi.Schema(type=openapi.TYPE_OBJECT),
                                                      description='[{behavior, count}]'),
                    'per_student_alerts': openapi.Schema(type=openapi.TYPE_ARRAY,
                                                         items=openapi.Schema(type=openapi.TYPE_OBJECT),
                                                         description='[{student_name, alert_count}]'),
                    'per_student_attendance': openapi.Schema(type=openapi.TYPE_ARRAY,
                                                              items=openapi.Schema(type=openapi.TYPE_OBJECT),
                                                              description='[{student_name, days_present}]'),
                }
            ))
        },
        tags=['AI — Dashboard & Reports'],
    )
    def get(self, request):
        from_date = request.query_params.get('from')
        to_date = request.query_params.get('to')

        attendance_qs = AIAttendanceRecord.objects.all()
        alerts_qs = AIBehaviorAlert.objects.all()

        if from_date:
            attendance_qs = attendance_qs.filter(date__gte=from_date)
            alerts_qs = alerts_qs.filter(date__gte=from_date)
        if to_date:
            attendance_qs = attendance_qs.filter(date__lte=to_date)
            alerts_qs = alerts_qs.filter(date__lte=to_date)

        return Response({
            'range': {'from': from_date, 'to': to_date},
            'attendance_by_date': list(
                attendance_qs.values('date').annotate(count=Count('id')).order_by('date')
            ),
            'alerts_by_date': list(
                alerts_qs.values('date').annotate(count=Count('id')).order_by('date')
            ),
            'behavior_totals': list(
                alerts_qs.values('behavior').annotate(count=Count('id')).order_by('-count')
            ),
            'per_student_alerts': list(
                alerts_qs.values('student_name').annotate(alert_count=Count('id')).order_by('-alert_count')
            ),
            'per_student_attendance': list(
                attendance_qs.values('student_name')
                .annotate(days_present=Count('date', distinct=True))
                .order_by('student_name')
            ),
        })


# ──────────────────────────────────────────
# AI Colleague API - Filtered Data for AI teammate
# ──────────────────────────────────────────

class AIFilteredDataAPIView(APIView):
    """
    API مخصص لزميل الـ AI لجلب بيانات مفلترة:
    - حضور (attendance)
    - سلوكيات (behavior alerts)
    - حسب التاريخ، الطالب، الجلسة، أو عدد محدد
    """
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_summary="Get filtered attendance and behavior data for AI colleague",
        operation_description=(
            "This endpoint is designed for your AI colleague to request filtered data.\n\n"
            "Supports filtering by:\n"
            "- `date_from` and `date_to` (date range)\n"
            "- `student_name` (partial match)\n"
            "- `session_id`\n"
            "- `behavior_type` (e.g., sleep, phone)\n"
            "- `limit` (max records to return)\n"
            "- `include_attendance` (true/false)\n"
            "- `include_alerts` (true/false)"
        ),
        manual_parameters=[
            openapi.Parameter('date_from', openapi.IN_QUERY, type=openapi.TYPE_STRING, description='YYYY-MM-DD'),
            openapi.Parameter('date_to', openapi.IN_QUERY, type=openapi.TYPE_STRING, description='YYYY-MM-DD'),
            openapi.Parameter('student_name', openapi.IN_QUERY, type=openapi.TYPE_STRING, description='Full or partial name'),
            openapi.Parameter('session_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, description='Session ID'),
            openapi.Parameter('behavior_type', openapi.IN_QUERY, type=openapi.TYPE_STRING, description='sleep, phone, distracted'),
            openapi.Parameter('limit', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, description='Max records (default 50)'),
            openapi.Parameter('include_attendance', openapi.IN_QUERY, type=openapi.TYPE_BOOLEAN, description='Include attendance data? (default true)'),
            openapi.Parameter('include_alerts', openapi.IN_QUERY, type=openapi.TYPE_BOOLEAN, description='Include behavior alerts? (default true)'),
        ],
        responses={200: openapi.Response('Filtered data')},
        tags=['AI — Colleague API'],
    )
    def get(self, request):
        # 1. قراءة parameters
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')
        student_name = request.query_params.get('student_name')
        session_id = request.query_params.get('session_id')
        behavior_type = request.query_params.get('behavior_type')
        limit = int(request.query_params.get('limit', 50))
        include_attendance = request.query_params.get('include_attendance', 'true').lower() == 'true'
        include_alerts = request.query_params.get('include_alerts', 'true').lower() == 'true'

        response_data = {}

        # 2. جلب attendance records
        if include_attendance:
            attendance_qs = AIAttendanceRecord.objects.select_related('session', 'student').all()
            
            if date_from:
                attendance_qs = attendance_qs.filter(date__gte=date_from)
            if date_to:
                attendance_qs = attendance_qs.filter(date__lte=date_to)
            if student_name:
                attendance_qs = attendance_qs.filter(student_name__icontains=student_name)
            if session_id:
                attendance_qs = attendance_qs.filter(session_id=session_id)
            
            response_data['attendance'] = AIAttendanceRecordSerializer(
                attendance_qs[:limit], many=True
            ).data

        # 3. جلب behavior alerts
        if include_alerts:
            alerts_qs = AIBehaviorAlert.objects.select_related('session', 'student').all()
            
            if date_from:
                alerts_qs = alerts_qs.filter(date__gte=date_from)
            if date_to:
                alerts_qs = alerts_qs.filter(date__lte=date_to)
            if student_name:
                alerts_qs = alerts_qs.filter(student_name__icontains=student_name)
            if session_id:
                alerts_qs = alerts_qs.filter(session_id=session_id)
            if behavior_type:
                alerts_qs = alerts_qs.filter(behavior__icontains=behavior_type)
            
            response_data['behavior_alerts'] = AIBehaviorAlertSerializer(
                alerts_qs[:limit], many=True
            ).data

        # 4. إضافة metadata
        response_data['metadata'] = {
            'filters_applied': {
                'date_from': date_from,
                'date_to': date_to,
                'student_name': student_name,
                'session_id': session_id,
                'behavior_type': behavior_type,
                'limit': limit,
                'include_attendance': include_attendance,
                'include_alerts': include_alerts,
            },
            'attendance_count': len(response_data.get('attendance', [])),
            'alerts_count': len(response_data.get('behavior_alerts', [])),
        }

        # 5. استخدام serializer
        serializer = AIFilteredDataSerializer(response_data)
        return Response(serializer.data)


# ──────────────────────────────────────────
# Mobile API for Flutter App - Class Attendance with Behavior
# ──────────────────────────────────────────

class MobileClassAttendanceAPIView(APIView):
    """
    عرض حضور الطلاب مع behavior لكل طالب
    زي ما موجود في الصورة:
    - اسم الطالب
    - ID الطالب
    - الحالة (Attentive, Writing, Distracted, etc.)
    """
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_summary="Get class attendance with student behaviors",
        operation_description=(
            "Returns attendance records for a specific lecture/session\n"
            "with each student's name, ID, and current behavior."
        ),
        manual_parameters=[
            openapi.Parameter('session_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, 
                            description='Session ID (optional, defaults to active session)'),
            openapi.Parameter('date', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                            description='Date (YYYY-MM-DD, optional)'),
        ],
        tags=['Mobile API'],
    )
    def get(self, request):
        # 1. تحديد session
        session_id = request.query_params.get('session_id')
        date_param = request.query_params.get('date')
        
        if session_id:
            session = MonitoringSession.objects.filter(id=session_id).first()
        else:
            # جلب active session أو آخر session
            session = MonitoringSession.objects.filter(is_active=True).first()
            if not session:
                session = MonitoringSession.objects.order_by('-started_at').first()
        
        if not session:
            return Response({
                'status': 'error',
                'message': 'No session found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # 2. جلب attendance records الخاصة بهذه الجلسة
        attendance_qs = AIAttendanceRecord.objects.filter(session=session)
        
        if date_param:
            attendance_qs = attendance_qs.filter(date=date_param)
        
        # 3. جلب أحدث behavior لكل طالب في هذه الجلسة
        result = []
        for attendance in attendance_qs:
            # جلب آخر alert لهذا الطالب في هذه الجلسة
            latest_alert = AIBehaviorAlert.objects.filter(
                session=session,
                student_name=attendance.student_name
            ).order_by('-timestamp').first()
            
            # تحديد behavior (لو مفيش alert يبقى Attentive)
            behavior = latest_alert.behavior if latest_alert else "Attentive"
            
            # تنسيق الـ ID
            student_id = self._get_student_id(attendance.student_name, attendance)
            
            result.append({
                'name': attendance.student_name,
                'id': student_id,
                'behavior': behavior,
                'behavior_status': self._get_behavior_status(behavior),
            })
        
        # 4. إحصائيات عامة
        total_students = len(result)
        behavior_summary = self._get_behavior_summary(result)
        
        # 5. معلومات المحاضرة
        lecture_info = self._get_lecture_info(session)
        
        return Response({
            'status': 'success',
            'data': {
                'lecture': lecture_info,
                'total_students': total_students,
                'behavior_summary': behavior_summary,
                'students': result,
            }
        })
    
    def _get_student_id(self, student_name, attendance):
        """جلب ID الطالب"""
        if attendance.student:
            return attendance.student.username
        
        # توليد ID من الاسم (للتجربة)
        import hashlib
        hash_id = hashlib.md5(student_name.encode()).hexdigest()[:8]
        return f"STU-{hash_id.upper()}"
    
    def _get_behavior_status(self, behavior):
        """تحديد حالة الـ behavior للـ UI"""
        behavior_lower = behavior.lower()
        if behavior_lower == 'attentive':
            return 'good'
        elif behavior_lower in ['writing', 'reading', 'studying']:
            return 'neutral'
        elif behavior_lower in ['sleep', 'sleeping']:
            return 'bad'
        elif behavior_lower in ['phone', 'mobile', 'distracted']:
            return 'warning'
        return 'unknown'
    
    def _get_behavior_summary(self, students):
        """إحصائيات السلوكيات"""
        summary = {}
        for student in students:
            behavior = student['behavior']
            summary[behavior] = summary.get(behavior, 0) + 1
        return summary
    
    def _get_lecture_info(self, session):
        """معلومات المحاضرة"""
        return {
            'name': 'Introduction to Computer Science',
            'date': session.started_at.strftime('%B %d, %Y') if session.started_at else timezone.now().strftime('%B %d, %Y'),
            'session_id': session.id,
            'started_at': session.started_at.strftime('%I:%M %p') if session.started_at else None,
        }


# ──────────────────────────────────────────
# Mobile API - Dashboard
# ──────────────────────────────────────────

class MobileDashboardAPIView(APIView):
    """Dashboard for mobile app (Flutter)"""
    permission_classes = [AllowAny]

    def get(self, request):
        today = timezone.now().date()
        date_param = request.query_params.get('date', today)
        student_name = request.query_params.get('student_name')

        attendance_qs = AIAttendanceRecord.objects.filter(date=date_param)
        if student_name:
            attendance_qs = attendance_qs.filter(student_name__icontains=student_name)

        alerts_qs = AIBehaviorAlert.objects.filter(date=date_param)
        if student_name:
            alerts_qs = alerts_qs.filter(student_name__icontains=student_name)

        top_offenders = list(
            AIBehaviorAlert.objects.filter(date=date_param)
            .values('student_name')
            .annotate(alert_count=Count('id'))
            .order_by('-alert_count')[:5]
        )

        return Response({
            'status': 'success',
            'data': {
                'summary': {
                    'total_students_today': attendance_qs.values('student_name').distinct().count(),
                    'total_alerts_today': alerts_qs.count(),
                    'active_session': MonitoringSession.objects.filter(is_active=True).exists(),
                },
                'attendance': AIAttendanceRecordSerializer(attendance_qs[:50], many=True).data,
                'alerts': AIBehaviorAlertSerializer(alerts_qs[:50], many=True).data,
                'top_offenders': top_offenders,
            }
        })


class MobileStudentReportAPIView(APIView):
    """Student performance report for mobile app"""
    permission_classes = [AllowAny]

    def get(self, request):
        student_name = request.query_params.get('student_name')
        days = int(request.query_params.get('days', 7))

        if not student_name:
            return Response({'status': 'error', 'message': 'student_name is required'}, 
                          status=status.HTTP_400_BAD_REQUEST)

        end_date = timezone.now().date()
        start_date = end_date - timezone.timedelta(days=days)

        attendance_qs = AIAttendanceRecord.objects.filter(
            student_name__icontains=student_name,
            date__gte=start_date,
            date__lte=end_date
        )

        alerts_qs = AIBehaviorAlert.objects.filter(
            student_name__icontains=student_name,
            date__gte=start_date,
            date__lte=end_date
        )

        behavior_breakdown = {}
        for alert in alerts_qs:
            behavior_breakdown[alert.behavior] = behavior_breakdown.get(alert.behavior, 0) + 1

        daily_summary = []
        for n in range(days):
            single_date = start_date + timezone.timedelta(days=n)
            present = attendance_qs.filter(date=single_date).exists()
            alerts_count = alerts_qs.filter(date=single_date).count()
            daily_summary.append({
                'date': single_date,
                'status': 'present' if present else 'absent',
                'alerts': alerts_count
            })

        return Response({
            'status': 'success',
            'student': {
                'name': student_name,
                'attendance_days': attendance_qs.values('date').distinct().count(),
                'total_alerts': alerts_qs.count(),
                'behaviors': behavior_breakdown,
                'daily_summary': daily_summary,
            }
        })


class MobileStatsAPIView(APIView):
    """Quick statistics for mobile app"""
    permission_classes = [AllowAny]

    def get(self, request):
        today = timezone.now().date()

        today_alerts = AIBehaviorAlert.objects.filter(date=today)
        
        most_common = today_alerts.values('behavior').annotate(
            count=Count('id')
        ).order_by('-count').first()

        return Response({
            'status': 'success',
            'stats': {
                'total_sessions': MonitoringSession.objects.count(),
                'total_attendance_records': AIAttendanceRecord.objects.count(),
                'total_alerts': AIBehaviorAlert.objects.count(),
                'students_today': AIAttendanceRecord.objects.filter(date=today)
                                    .values('student_name').distinct().count(),
                'alerts_today': today_alerts.count(),
                'most_common_behavior': most_common['behavior'] if most_common else 'None',
            }
        })


class MobileSearchStudentAPIView(APIView):
    """Search students by name"""
    permission_classes = [AllowAny]

    def get(self, request):
        query = request.query_params.get('q', '')
        if len(query) < 2:
            return Response({'status': 'success', 'students': []})

        students = AIAttendanceRecord.objects.filter(
            student_name__icontains=query
        ).values('student_name').distinct()[:20]

        result = []
        for student in students:
            name = student['student_name']
            last_attendance = AIAttendanceRecord.objects.filter(
                student_name=name
            ).order_by('-date').first()
            total_alerts = AIBehaviorAlert.objects.filter(
                student_name=name
            ).count()

            result.append({
                'name': name,
                'last_attendance': str(last_attendance.date) if last_attendance else 'Never',
                'total_alerts': total_alerts,
            })

        return Response({
            'status': 'success',
            'students': result
        })


class MobileLiveAlertsAPIView(APIView):
    """Get recent alerts (for live feed)"""
    permission_classes = [AllowAny]

    def get(self, request):
        limit = int(request.query_params.get('limit', 20))
        today = timezone.now().date()

        alerts = AIBehaviorAlert.objects.filter(date=today).order_by('-timestamp')[:limit]

        return Response({
            'status': 'success',
            'alerts': AIBehaviorAlertSerializer(alerts, many=True).data
        })