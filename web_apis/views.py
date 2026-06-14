from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Count, Avg, Prefetch, Q
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.utils.html import strip_tags
import logging
from .models import (
    Course, Lecture, Student, WebAttendance, AttentionRecord,
    StudentLectureStatus, StudentQuestion, ChatbotSlide,
    ChatbotQuestion, ChatbotQuestionInteraction, ChatbotConversation,
    WebStudentPerformance, LectureEvaluationDetail,
    SensorReading, DistractionEvent, CommandLog, SensorThreshold,
    DoctorPerformanceRecord
)
from .serializers import (
    CourseSerializer, LectureSerializer, StudentSerializer,
    WebAttendanceSerializer, AttentionRecordSerializer,
    StudentLectureStatusSerializer, StudentQuestionSerializer,
    ChatbotSlideSerializer, ChatbotQuestionSerializer,
    ChatbotConversationSerializer, WebStudentPerformanceSerializer,
    LectureEvaluationDetailSerializer, SensorReadingSerializer,
    DoctorPerformanceRecordSerializer
)
from rest_framework.decorators import api_view

logger = logging.getLogger(__name__)

User = get_user_model()

# ==================== COURSE VIEWSET ====================

class CourseViewSet(viewsets.ModelViewSet):
    queryset = Course.objects.all()
    serializer_class = CourseSerializer
    permission_classes = [permissions.AllowAny]
    
    @action(detail=True, methods=['get'])
    def lectures(self, request, pk=None):
        course = self.get_object()
        lectures = course.lectures.all()
        serializer = LectureSerializer(lectures, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def students(self, request, pk=None):
        course = self.get_object()
        students = course.students.all()
        serializer = StudentSerializer(students, many=True)
        return Response(serializer.data)


# ==================== LECTURE VIEWSET ====================

class LectureViewSet(viewsets.ModelViewSet):
    queryset = Lecture.objects.all()
    serializer_class = LectureSerializer
    permission_classes = [permissions.AllowAny]
    
    @action(detail=True, methods=['get'])
    def attendance(self, request, pk=None):
        lecture = self.get_object()
        attendance = lecture.attendances.all()
        serializer = WebAttendanceSerializer(attendance, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def questions(self, request, pk=None):
        lecture = self.get_object()
        questions = lecture.questions.all().order_by('-asked_at')
        serializer = StudentQuestionSerializer(questions, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def performance(self, request, pk=None):
        lecture = self.get_object()
        performances = lecture.performances.select_related('student').all()
        
        result = []
        for perf in performances:
            result.append({
                'name': perf.student.user.get_full_name() or perf.student.user.username,
                'comprehension_score': perf.comprehension_score,
                'engagement_score': perf.engagement_score
            })
        return Response(result)
    
    @action(detail=True, methods=['get'])
    def student_statuses(self, request, pk=None):
        lecture = self.get_object()
        statuses = lecture.student_statuses.select_related('student').all()
        serializer = StudentLectureStatusSerializer(statuses, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def chatbot_questions(self, request, pk=None):
        lecture = self.get_object()
        questions = lecture.chatbot_questions.all().order_by('-created_at')
        serializer = ChatbotQuestionSerializer(questions, many=True)
        return Response(serializer.data)


# ==================== STUDENT VIEWSET ====================

class StudentViewSet(viewsets.ModelViewSet):
    queryset = Student.objects.all()
    serializer_class = StudentSerializer
    permission_classes = [permissions.AllowAny]
    
    @action(detail=True, methods=['get'])
    def attendance_over_weeks(self, request, pk=None):
        student = self.get_object()
        attendances = student.attendances.select_related('lecture').all()
        
        weeks_data = []
        # Attempt to get week from date, handling variations
        for week in range(1, 13):
            week_attendance = attendances.filter(lecture__date__week=week).first()
            weeks_data.append({
                'week': week,
                'present': week_attendance.is_present if week_attendance else False
            })
        
        return Response({
            'student_name': student.user.get_full_name() or student.user.username,
            'total_attended': attendances.filter(is_present=True).count(),
            'total_lectures': 12,
            'weekly_attendance': weeks_data
        })
    
    @action(detail=True, methods=['get'])
    def attention_over_weeks(self, request, pk=None):
        student = self.get_object()
        attention_records = student.attention_records.select_related('lecture').all()
        
        weeks_data = []
        avg_attention = attention_records.aggregate(Avg('attention_rate'))['attention_rate__avg'] or 0
        
        for week in range(1, 13):
            week_record = attention_records.filter(lecture__date__week=week).first()
            weeks_data.append({
                'week': week,
                'attention_rate': week_record.attention_rate if week_record else 0
            })
        
        return Response({
            'student_name': student.user.get_full_name() or student.user.username,
            'average_attention': round(avg_attention, 1),
            'weekly_attention': weeks_data
        })
    
    @action(detail=True, methods=['get'])
    def performance_summary(self, request, pk=None):
        student = self.get_object()
        
        attendance_count = student.attendances.filter(is_present=True).count()
        avg_attention = student.attention_records.aggregate(Avg('attention_rate'))['attention_rate__avg'] or 0
        
        chatbot_correct = student.chatbot_conversations.filter(is_correct=True).count()
        chatbot_total = student.chatbot_conversations.count()
        chatbot_percentage = (chatbot_correct / chatbot_total * 100) if chatbot_total > 0 else 0
        
        return Response({
            'name': student.user.get_full_name() or student.user.username,
            'attendance_count': attendance_count,
            'attention_score': round(avg_attention, 1),
            'chatbot_correct_answers': round(chatbot_percentage, 1)
        })
    
    @action(detail=True, methods=['get'])
    def lecture_statuses(self, request, pk=None):
        student = self.get_object()
        statuses = student.lecture_statuses.select_related('lecture').all()
        serializer = StudentLectureStatusSerializer(statuses, many=True)
        return Response(serializer.data)


# ==================== STUDENT QUESTION VIEWSET ====================

class StudentQuestionViewSet(viewsets.ModelViewSet):
    # Order newest-first so freshly submitted questions always appear at the top
    queryset = StudentQuestion.objects.all().order_by('-id')
    serializer_class = StudentQuestionSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        """Support optional ?lecture_id=<id> filtering."""
        qs = super().get_queryset()
        lecture_id = self.request.query_params.get('lecture_id')
        if lecture_id:
            qs = qs.filter(lecture_id=lecture_id)
        return qs

    @action(detail=True, methods=['post'])
    def answer(self, request, pk=None):
        question = self.get_object()
        answer_text = strip_tags(request.data.get('answer', '')).strip()
        if not answer_text:
            return Response({'error': 'Answer text cannot be empty.'}, status=400)
        question.answer = answer_text
        question.is_answered = True
        question.save()
        serializer = self.get_serializer(question)
        return Response(serializer.data)


# ==================== STUDENT LECTURE STATUS VIEWSET ====================

class StudentLectureStatusViewSet(viewsets.ModelViewSet):
    queryset = StudentLectureStatus.objects.all()
    serializer_class = StudentLectureStatusSerializer
    permission_classes = [permissions.AllowAny]

    def list(self, request, *args, **kwargs):
        """
        Override list() to return all students enrolled in the active/latest lecture
        with their current statuses. This powers the Lecture Attendance page in Flutter.
        """
        lecture_id = request.query_params.get('lecture_id')

        # 1. Resolve the lecture to use
        if lecture_id:
            lecture = Lecture.objects.filter(id=lecture_id).first()
        else:
            # Auto-detect: prefer active, fall back to most recent
            lecture = Lecture.objects.filter(is_active=True).first()
            if not lecture:
                lecture = Lecture.objects.order_by('-date', '-time_start').first()

        if not lecture:
            return Response([])

        # 2. Get all students enrolled in this lecture's course
        enrolled_students = Student.objects.filter(courses=lecture.course).select_related('user')

        # 3. Build a lookup of existing statuses for quick access
        status_lookup = {
            s.student_id: s
            for s in StudentLectureStatus.objects.filter(
                lecture=lecture
            ).select_related('student')
        }

        result = []
        for student in enrolled_students:
            status_obj = status_lookup.get(student.id)
            raw_status = status_obj.status if status_obj else 'attentive'
            display_map = dict(StudentLectureStatus.STATUS_CHOICES)
            result.append({
                'student_name': student.user.get_full_name() or student.user.username,
                'student_id': student.student_id,
                'status': display_map.get(raw_status, raw_status).capitalize(),
                'status_display': display_map.get(raw_status, raw_status),
                'recorded_at': status_obj.recorded_at if status_obj else None,
                'lecture_title': lecture.title,
                'lecture_id': lecture.id,
            })
        return Response(result)

    @action(detail=False, methods=['post'])
    def update_status(self, request):
        student_id = request.data.get('student_id')
        lecture_id = request.data.get('lecture_id')
        status_value = request.data.get('status')
        
        if not all([student_id, lecture_id, status_value]):
            return Response({'error': 'student_id, lecture_id, and status are required'}, status=400)
        
        obj, created = StudentLectureStatus.objects.update_or_create(
            student_id=student_id,
            lecture_id=lecture_id,
            defaults={'status': status_value}
        )
        return Response(self.get_serializer(obj).data)

    @action(detail=False, methods=['get'])
    def by_lecture(self, request):
        lecture_id = request.query_params.get('lecture_id')
        if not lecture_id:
            return Response({'error': 'lecture_id is required'}, status=400)
        
        statuses = StudentLectureStatus.objects.filter(lecture_id=lecture_id).select_related('student')
        
        result = []
        for status in statuses:
            result.append({
                'student_name': status.student.user.get_full_name() or status.student.user.username,
                'student_id': status.student.student_id,
                'status': status.status,
                'status_display': dict(StudentLectureStatus.STATUS_CHOICES).get(status.status),
                'recorded_at': status.recorded_at
            })
        return Response(result)


# ==================== CHATBOT SLIDE VIEWSET ====================

class ChatbotSlideViewSet(viewsets.ModelViewSet):
    queryset = ChatbotSlide.objects.all()
    serializer_class = ChatbotSlideSerializer
    permission_classes = [permissions.AllowAny]
    
    @action(detail=False, methods=['post'])
    def upload(self, request):
        file = request.FILES.get('file')
        lecture_id = request.data.get('lecture_id')
        
        if not file or not lecture_id:
            return Response({'error': 'File and lecture_id required'}, status=400)
        
        slide = ChatbotSlide.objects.create(
            lecture_id=lecture_id,
            file_name=file.name,
            file=file,
            status='uploaded',
            upload_progress=100
        )
        
        serializer = self.get_serializer(slide)
        return Response(serializer.data, status=201)
    
    @action(detail=True, methods=['post'])
    def send_to_chatbot(self, request, pk=None):
        slide = self.get_object()
        slide.status = 'processing'
        slide.upload_progress = 60
        slide.save()
        
        # Simulate processing (In a real app, this would be an async task)
        slide.status = 'uploaded'
        slide.upload_progress = 100
        slide.save()
        
        return Response({'status': 'sent_to_chatbot', 'slide_id': slide.id})
    
    @action(detail=False, methods=['get'])
    def previously_uploaded(self, request):
        slides = ChatbotSlide.objects.all().order_by('-uploaded_date')
        serializer = self.get_serializer(slides, many=True)
        return Response(serializer.data)


# ==================== CHATBOT QUESTION VIEWSET ====================

class ChatbotQuestionViewSet(viewsets.ModelViewSet):
    queryset = ChatbotQuestion.objects.all()
    serializer_class = ChatbotQuestionSerializer
    permission_classes = [permissions.AllowAny]
    
    @action(detail=True, methods=['post'])
    def add_student(self, request, pk=None):
        question = self.get_object()
        student_id = request.data.get('student_id')
        
        if not student_id:
            return Response({'error': 'student_id required'}, status=400)
        
        try:
            student = Student.objects.get(id=student_id)
            interaction, created = ChatbotQuestionInteraction.objects.get_or_create(
                student=student,
                question=question
            )
            return Response({
                'student_count': question.student_count,
                'already_asked': not created
            })
        except Student.DoesNotExist:
            return Response({'error': 'Student not found'}, status=404)
    
    @action(detail=False, methods=['get'])
    def with_student_counts(self, request):
        questions = ChatbotQuestion.objects.all().annotate(
            student_count_annotated=Count('asked_by_students')
        ).order_by('-student_count_annotated')
        
        serializer = self.get_serializer(questions, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['post'])
    def ask_question(self, request):
        """Student asks a question to the chatbot"""
        student_id = request.data.get('student_id')
        lecture_id = request.data.get('lecture_id')
        question_text = request.data.get('question')
        
        # Sanitize for XSS
        if question_text:
            question_text = strip_tags(question_text)

        
        if not all([student_id, lecture_id, question_text]):
            return Response({'error': 'student_id, lecture_id, and question are required'}, status=400)
        
        try:
            student = Student.objects.get(id=student_id)
            lecture = Lecture.objects.get(id=lecture_id)
            
            # Check if this question already exists
            question_obj, created = ChatbotQuestion.objects.get_or_create(
                question_text=question_text,
                lecture=lecture,
                defaults={'answer': ''}
            )
            
            # Record that this student asked this question
            interaction, _ = ChatbotQuestionInteraction.objects.get_or_create(
                student=student,
                question=question_obj
            )
            
            # Also record in general conversation
            conversation = ChatbotConversation.objects.create(
                student=student,
                lecture=lecture,
                question=question_text,
                answer=f"This is an AI-generated answer for: {question_text}",
                is_correct=True
            )
            
            return Response({
                'status': 'success',
                'answer': conversation.answer,
                'question_id': question_obj.id,
                'student_count': question_obj.student_count
            })
            
        except Student.DoesNotExist:
            return Response({'error': 'Student not found'}, status=404)
        except Lecture.DoesNotExist:
            return Response({'error': 'Lecture not found'}, status=404)


# ==================== LECTURE EVALUATION DETAIL VIEWSET ====================

class LectureEvaluationDetailViewSet(viewsets.ModelViewSet):
    queryset = LectureEvaluationDetail.objects.all()
    serializer_class = LectureEvaluationDetailSerializer
    permission_classes = [permissions.AllowAny]
    
    @action(detail=False, methods=['get'])
    def by_lecture(self, request):
        lecture_id = request.query_params.get('lecture_id')
        if not lecture_id:
            return Response({'error': 'lecture_id is required'}, status=400)
        
        evaluations = LectureEvaluationDetail.objects.filter(lecture_id=lecture_id)
        serializer = self.get_serializer(evaluations, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['post'])
    def add_evaluation(self, request):
        lecture_id = request.data.get('lecture_id')
        audio_clarity = request.data.get('audio_clarity')
        body_language = request.data.get('body_language')
        
        if not all([lecture_id, audio_clarity, body_language]):
            return Response({'error': 'lecture_id, audio_clarity, and body_language required'}, status=400)
        
        try:
            lecture = Lecture.objects.get(id=lecture_id)
            
            # Update the main lecture metrics
            lecture.audio_clarity = audio_clarity
            lecture.body_language = body_language
            lecture.save()
            
            # Create detailed evaluation
            evaluation = LectureEvaluationDetail.objects.create(
                lecture=lecture,
                audio_clarity=audio_clarity,
                body_language=body_language,
                engagement_score=request.data.get('engagement_score', 0),
                notes=request.data.get('notes', '')
            )
            
            serializer = self.get_serializer(evaluation)
            return Response(serializer.data, status=201)
            
        except Lecture.DoesNotExist:
            return Response({'error': 'Lecture not found'}, status=404)


# ==================== CHATBOT CONVERSATION VIEWSET ====================

class ChatbotConversationViewSet(viewsets.ModelViewSet):
    queryset = ChatbotConversation.objects.all()
    serializer_class = ChatbotConversationSerializer
    permission_classes = [permissions.AllowAny]


# ==================== STUDENT PERFORMANCE VIEWSET ====================

class WebStudentPerformanceViewSet(viewsets.ModelViewSet):
    queryset = WebStudentPerformance.objects.all()
    serializer_class = WebStudentPerformanceSerializer
    permission_classes = [permissions.AllowAny]

    def list(self, request, *args, **kwargs):
        course_id = request.query_params.get('course_id')
        
        # Get the base queryset
        queryset = self.get_queryset()
        
        if course_id and course_id != 'all':
            queryset = queryset.filter(lecture__course_id=course_id)
        
        # We don't filter by instructor here to satisfy "all users appear to doctor"
        # unless you want to keep the instructor security. Assuming total visibility:
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'], url_path='lectures-list')
    def lectures_list(self, request):
        # FIX: This endpoint uses request.user — it needs authentication.
        # With AllowAny on the ViewSet, request.user can be anonymous.
        if not request.user or not request.user.is_authenticated:
            return Response({'error': 'Authentication required'}, status=401)

        # Teachers: list their courses as lectures
        if hasattr(request.user, 'web_courses'):
            courses = request.user.web_courses.all()
        else:
            courses = Course.objects.none()

        res = []
        for i, course in enumerate(courses, 1):
            res.append({
                'id': course.id,
                'title': f"Lecture {i}: {course.name}"
            })
        return Response(res)


# ==================== DASHBOARD API VIEWS ====================

from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page

class WebDashboardAPIView(APIView):
    permission_classes = [permissions.AllowAny]
    
    @method_decorator(cache_page(60 * 5))
    def get(self, request):
        courses = Course.objects.all()
        total_students = Student.objects.count()
        total_lectures = Lecture.objects.count()
        active_lectures = Lecture.objects.filter(is_active=True).count()
        
        recent_questions = StudentQuestion.objects.select_related(
            'student__user', 'lecture'
        ).order_by('-asked_at')[:10]
        
        # Get top chatbot questions
        top_questions = ChatbotQuestion.objects.select_related('lecture').annotate(
            student_count_annotated=Count('asked_by_students')
        ).order_by('-student_count_annotated')[:5]
        
        return Response({
            'total_courses': courses.count(),
            'total_students': total_students,
            'total_lectures': total_lectures,
            'active_lectures': active_lectures,
            'recent_questions': StudentQuestionSerializer(recent_questions, many=True).data,
            'top_chatbot_questions': ChatbotQuestionSerializer(top_questions, many=True).data
        })


class LectureEvaluationsAPIView(APIView):
    permission_classes = [permissions.AllowAny]
    def get(self, request):
        lectures = Lecture.objects.select_related('course').all().order_by('-date')

        # Build a per-lecture avg charisma lookup in one query
        from django.db.models import Avg as _Avg
        charisma_map = {
            r['lecture_id']: r
            for r in DoctorPerformanceRecord.objects.values('lecture_id').annotate(
                avg_charisma=_Avg('charisma_score'),
                avg_motion=_Avg('motion_score'),
                avg_vocal=_Avg('vocal_energy'),
            )
            if r['lecture_id'] is not None
        }

        result = []
        for lecture in lectures:
            perf = charisma_map.get(lecture.id, {})
            result.append({
                'id': lecture.id,
                'title': lecture.title,
                'course_name': lecture.course.name,
                'date': str(lecture.date),
                # Flutter expects integer keys 'audioClear' and 'bodyLanguage'
                'audioClear': int(lecture.audio_clarity),
                'bodyLanguage': int(lecture.body_language),
                # Also include raw float versions for completeness
                'audio_clarity': lecture.audio_clarity,
                'body_language': lecture.body_language,
                # Doctor charisma analyzer averages (null when no data yet)
                'avg_charisma_score': round(perf['avg_charisma'], 1) if perf.get('avg_charisma') is not None else None,
                'avg_motion_score': round(perf['avg_motion'], 1) if perf.get('avg_motion') is not None else None,
                'avg_vocal_energy': round(perf['avg_vocal'], 1) if perf.get('avg_vocal') is not None else None,
            })

        return Response(result)


class AverageClassPerformanceAPIView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        lecture_id = request.query_params.get('lecture_id')

        if lecture_id:
            try:
                lecture = Lecture.objects.select_related('course').get(id=lecture_id)
                course = lecture.course
                students = Student.objects.filter(
                    courses=course
                ).select_related('user').prefetch_related(
                    Prefetch('attendances', queryset=WebAttendance.objects.select_related('lecture')),
                    Prefetch('attention_records', queryset=AttentionRecord.objects.select_related('lecture')),
                    Prefetch('chatbot_conversations', queryset=ChatbotConversation.objects.all()),
                    'courses',
                )
            except Lecture.DoesNotExist:
                return Response({'error': 'Lecture not found'}, status=404)
        else:
            course = None
            students = Student.objects.select_related('user').prefetch_related(
                Prefetch('attendances', queryset=WebAttendance.objects.select_related('lecture')),
                Prefetch('attention_records', queryset=AttentionRecord.objects.select_related('lecture')),
                Prefetch('chatbot_conversations', queryset=ChatbotConversation.objects.all()),
                'courses',
            )

        # Pre-fetch all lectures needed for weekly breakdown in one query
        if course:
            base_lectures = list(
                Lecture.objects.filter(course=course).order_by('date')[:12]
            )
        else:
            base_lectures = []

        # Pre-fetch all lectures for students' courses when no specific course is filtered
        # This avoids per-student DB queries in the loop below
        if not course:
            all_course_ids = set(Student.objects.values_list('courses__id', flat=True))
            all_course_lectures = {}
            for lec in Lecture.objects.filter(course_id__in=all_course_ids).order_by('date'):
                all_course_lectures.setdefault(lec.course_id, []).append(lec)
        else:
            all_course_lectures = {}

        result = []
        for student in students:
            # Use pre-fetched in-memory data — no extra DB queries per student
            all_attendances = list(student.attendances.all())
            all_attention = list(student.attention_records.all())
            all_convos = list(student.chatbot_conversations.all())

            if course:
                course_lecture_ids = {l.id for l in base_lectures}
                att_list = [a for a in all_attendances if a.lecture_id in course_lecture_ids]
                attn_list = [r for r in all_attention if r.lecture_id in course_lecture_ids]
                convo_list = [c for c in all_convos if c.lecture_id in course_lecture_ids]
            else:
                att_list = all_attendances
                attn_list = all_attention
                convo_list = all_convos

            attendance_count = sum(1 for a in att_list if a.is_present)
            avg_attention = (
                sum(r.attention_rate for r in attn_list) / len(attn_list)
                if attn_list else 0
            )
            chatbot_correct = sum(1 for c in convo_list if c.is_correct)
            chatbot_total = len(convo_list)
            chatbot_percentage = (chatbot_correct / chatbot_total * 100) if chatbot_total > 0 else 0

            # Build weekly breakdown using pre-fetched data (no per-lecture DB queries)
            student_course_ids = {c.id for c in student.courses.all()}
            if not base_lectures and not course:
                # Use pre-fetched lectures instead of per-student DB query
                student_course_ids = {c.id for c in student.courses.all()}
                weekly_lectures = []
                for cid in student_course_ids:
                    weekly_lectures.extend(all_course_lectures.get(cid, []))
                weekly_lectures = sorted(weekly_lectures, key=lambda l: l.date)[:12]
            else:
                weekly_lectures = base_lectures

            att_by_lecture = {a.lecture_id: a for a in all_attendances}
            attn_by_lecture = {r.lecture_id: r for r in all_attention}

            weekly_attendance = []
            weekly_attention_list = []
            for lec in weekly_lectures:
                att = att_by_lecture.get(lec.id)
                weekly_attendance.append(1 if att and att.is_present else 0)
                attn_rec = attn_by_lecture.get(lec.id)
                weekly_attention_list.append(int(attn_rec.attention_rate) if attn_rec else 0)

            # Pad to 12 entries
            while len(weekly_attendance) < 12:
                weekly_attendance.append(0)
                weekly_attention_list.append(0)

            result.append({
                'name': student.user.get_full_name() or student.user.username,
                'attendance_count': attendance_count,
                'attention_score': round(avg_attention, 1),
                'chatbot_correct_answers': round(chatbot_percentage, 1),
                'weekly_attendance': weekly_attendance,
                'weekly_attention': weekly_attention_list,
            })

        return Response(result)


class StartLectureAPIView(APIView):
    permission_classes = [permissions.AllowAny]
    def post(self, request):
        lecture_id = request.data.get('lecture_id')
        
        if not lecture_id:
            return Response({'error': 'lecture_id required'}, status=400)
        
        try:
            lecture = Lecture.objects.get(id=lecture_id)
            lecture.is_active = True
            lecture.started_at = timezone.now()
            lecture.save()
            
            return Response({
                'status': 'started',
                'lecture_id': lecture.id,
                'lecture_title': lecture.title,
                'started_at': lecture.started_at.isoformat()
            })
        except Lecture.DoesNotExist:
            return Response({'error': 'Lecture not found'}, status=404)
    
    def delete(self, request, lecture_id):
        try:
            lecture = Lecture.objects.get(id=lecture_id)
            lecture.is_active = False
            lecture.save()
            return Response({'status': 'ended', 'lecture_id': lecture.id})
        except Lecture.DoesNotExist:
            return Response({'error': 'Lecture not found'}, status=404)


class ManageLectureScheduleAPIView(APIView):
    permission_classes = [permissions.AllowAny]
    def get(self, request):
        lectures = Lecture.objects.select_related('course').all().order_by('date')
        serializer = LectureSerializer(lectures, many=True)
        return Response(serializer.data)
    
    def _sync_lecture_to_material(self, lecture):
        """Sync a web lecture to accounts.Material so it appears in the mobile app."""
        try:
            from accounts.models import Subject, Material
            from django.db import models as db_models

            instructor = lecture.course.instructor

            # FIX: Guard — only assign teacher if the instructor is actually a teacher user
            if not instructor or not instructor.is_teacher:
                logger.warning(
                    f"Skipping material sync for lecture {lecture.id}: "
                    f"instructor {getattr(instructor, 'id', None)} is not a teacher."
                )
                return

            # Find matching Subject by course name or code
            subject = Subject.objects.filter(
                db_models.Q(name__iexact=lecture.course.name) |
                db_models.Q(code__iexact=lecture.course.code)
            ).first()

            # If no matching Subject exists, create one automatically
            if not subject:
                subject = Subject.objects.create(
                    name=lecture.course.name,
                    code=lecture.course.code,
                    teacher=instructor,
                    description=lecture.course.description,
                )

            description = (
                f"{lecture.day}, {lecture.date} | "
                f"{lecture.time_start.strftime('%H:%M')} - {lecture.time_end.strftime('%H:%M')} | "
                f"Room {lecture.room}"
            )

            # Create or update the corresponding Material
            Material.objects.update_or_create(
                web_lecture_id=lecture.id,
                defaults={
                    'subject': subject,
                    'teacher': instructor,
                    'title': lecture.title,
                    'description': description,
                    'source_type': 'lecture',
                }
            )
        except Exception as e:
            logger.error(f"Error syncing lecture {lecture.id} to material: {e}", exc_info=True)

    def post(self, request):
        serializer = LectureSerializer(data=request.data)
        if serializer.is_valid():
            lecture = serializer.save()

            # Send notification to all students enrolled in this course
            try:
                from accounts.models import Notification
                enrolled_students = lecture.course.students.select_related('user').all()
                notifications = []
                for student in enrolled_students:
                    notifications.append(Notification(
                        user=student.user,
                        title='New Lecture Added',
                        message=f'A new lecture "{lecture.title}" has been scheduled on {lecture.day}, {lecture.date} at {lecture.time_start.strftime("%H:%M")} in room {lecture.room}.',
                        type='lecture',
                        subject_name=lecture.course.name,
                    ))
                if notifications:
                    Notification.objects.bulk_create(notifications)
            except Exception as e:
                logger.error(f"Error sending lecture notifications: {e}", exc_info=True)

            # Sync lecture to accounts Material
            self._sync_lecture_to_material(lecture)

            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)
    
    def put(self, request, lecture_id):
        try:
            lecture = Lecture.objects.get(id=lecture_id)
            serializer = LectureSerializer(lecture, data=request.data, partial=True)
            if serializer.is_valid():
                lecture = serializer.save()

                # Sync updated lecture to accounts Material
                self._sync_lecture_to_material(lecture)

                return Response(serializer.data)
            return Response(serializer.errors, status=400)
        except Lecture.DoesNotExist:
            return Response({'error': 'Lecture not found'}, status=404)
    
    def delete(self, request, lecture_id):
        try:
            lecture = Lecture.objects.get(id=lecture_id)

            # Delete synced Material before deleting the lecture
            try:
                from accounts.models import Material
                Material.objects.filter(web_lecture_id=lecture.id).delete()
            except Exception as e:
                logger.error(f"Error deleting synced material: {e}", exc_info=True)

            lecture.delete()
            return Response({'status': 'deleted'})
        except Lecture.DoesNotExist:
            return Response({'error': 'Lecture not found'}, status=404)


class WebLoginAPIView(APIView):
    permission_classes = [permissions.AllowAny]
    def post(self, request):
        email = request.data.get('email')
        password = request.data.get('password')
        
        # Sanitize input

        email = strip_tags(email).strip() if email else ""
        
        # Check for SQL Injection patterns
        if any(bad in email.lower() for bad in ["' or '1'='1", '" or "1"="1', "or 1=1"]):
            return Response({'error': 'Invalid characters in input'}, status=400)

        try:
            user = User.objects.get(email=email)


            if user.check_password(password):
                # Only doctors (is_teacher=True) are allowed to login
                if not user.is_teacher:
                    return Response({
                        'error': 'You are not a doctor'
                    }, status=403)

                from rest_framework_simplejwt.tokens import RefreshToken
                refresh = RefreshToken.for_user(user)
                return Response({
                    'status': 'success',
                    'refresh': str(refresh),
                    'access': str(refresh.access_token),
                    'user': {
                        'id': user.id,
                        'username': user.username,
                        'email': user.email,
                        'full_name': user.get_full_name(),
                        'is_staff': user.is_staff,
                        'is_teacher': user.is_teacher
                    }
                })
            return Response({'error': 'Invalid credentials'}, status=401)
        except User.DoesNotExist:
            return Response({'error': 'User not found'}, status=404)


def _build_image_url(request, image_field):
    """Return an absolute URL for an ImageField, or None if empty."""
    if not image_field:
        return None
    try:
        base = request.build_absolute_uri('/')[:-1]
        return f"{base}{image_field.url}"
    except Exception:
        return None


class LectureAttendanceAPIView(APIView):
    """
    GET /api/web/lecture-attendance/?date=YYYY-MM-DD
    Merges TWO attendance sources for the given date (default = today):
      1. AIAttendanceRecord  – face-recognition AI camera
      2. accounts.Attendance – mobile face-verification (verify_step3)
    Returns every registered student with is_present=True if found in either source.
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        from ai_monitoring.models import MonitoringSession, AIAttendanceRecord
        from accounts.models import Attendance as MobileAttendance

        date_param = request.query_params.get('date')
        if date_param:
            try:
                from datetime import date as _date
                target_date = _date.fromisoformat(date_param)
            except ValueError:
                return Response({'error': 'Invalid date format. Use YYYY-MM-DD.'}, status=400)
        else:
            target_date = timezone.now().date()

        # Active AI monitoring session (or latest for the day)
        session = MonitoringSession.objects.filter(is_active=True).first()
        if not session:
            session = (
                MonitoringSession.objects
                .filter(started_at__date=target_date)
                .order_by('-started_at')
                .first()
            )

        # --- Source 1: AI camera records (matched by student_name string) ---
        ai_records = AIAttendanceRecord.objects.filter(date=target_date)
        ai_lookup = {rec.student_name.lower().strip(): rec for rec in ai_records}

        # --- Source 2: Mobile face-verification records (matched by user FK) ---
        mobile_records = MobileAttendance.objects.filter(
            timestamp__date=target_date,
            status='Present'
        ).select_related('user')
        mobile_user_ids = {rec.user_id: rec for rec in mobile_records}

        students = (
            User.objects
            .filter(is_teacher=False)
            .order_by('first_name', 'username')
        )

        students_data = []
        for user in students:
            full_name = user.get_full_name().strip()
            display_name = full_name or user.username

            # Check Source 1 (AI camera) by name variants
            name_variants = {
                v.lower()
                for v in [full_name, user.username, user.first_name]
                if v and v.strip()
            }
            ai_match = next((ai_lookup[v] for v in name_variants if v in ai_lookup), None)

            # Check Source 2 (mobile verification) by user FK
            mobile_match = mobile_user_ids.get(user.id)

            is_present = ai_match is not None or mobile_match is not None
            attended_at = None
            source = None
            if ai_match:
                attended_at = ai_match.timestamp
                source = 'ai_camera'
            elif mobile_match:
                attended_at = mobile_match.timestamp
                source = 'mobile_verification'

            students_data.append({
                'id': user.id,
                'student_id': user.student_id,
                'name': display_name,
                'profile_image': _build_image_url(request, user.profile_image),
                'is_present': is_present,
                'attended_at': attended_at,
                'source': source,
            })

        return Response({
            'date': str(target_date),
            'session_id': session.id if session else None,
            'session_active': session.is_active if session else False,
            'total_students': len(students_data),
            'present_count': sum(1 for s in students_data if s['is_present']),
            'students': students_data,
        })


# ==================== ACCOUNTS DATA FOR WEB DASHBOARD ====================

class AccountsStudentsAPIView(APIView):
    """
    GET /api/web/accounts/students/
    All registered students with profile image, verification status,
    and their latest performance snapshot from accounts.StudentPerformance.
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        from accounts.models import StudentPerformance, Enrollment

        students = (
            User.objects
            .filter(is_teacher=False)
            .prefetch_related('performance')
            .order_by('first_name', 'username')
        )

        result = []
        for user in students:
            perf = getattr(user, 'performance', None)
            enrolled_subjects = list(
                Enrollment.objects
                .filter(student=user)
                .values_list('subject__name', flat=True)
            )
            result.append({
                'id': user.id,
                'student_id': user.student_id,
                'name': user.get_full_name() or user.username,
                'email': user.email,
                'profile_image': _build_image_url(request, user.profile_image),
                'is_verified': user.is_verified,
                'verification_date': user.verification_date,
                'enrolled_subjects': enrolled_subjects,
                'performance': {
                    'attendance_percentage': perf.attendance_percentage if perf else 0,
                    'focus_level_percentage': perf.focus_level_percentage if perf else 0,
                    'answer_accuracy_percentage': perf.answer_accuracy_percentage if perf else 0,
                } if perf else None,
            })

        return Response({
            'total': len(result),
            'students': result,
        })


class AccountsMobileAttendanceAPIView(APIView):
    """
    GET /api/web/accounts/mobile-attendance/?date=YYYY-MM-DD
    Students who completed face-verification (verify_step3) on the given date.
    Default date = today.
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        from accounts.models import Attendance as MobileAttendance, VerificationSession

        date_param = request.query_params.get('date')
        if date_param:
            try:
                from datetime import date as _date
                target_date = _date.fromisoformat(date_param)
            except ValueError:
                return Response({'error': 'Invalid date format. Use YYYY-MM-DD.'}, status=400)
        else:
            target_date = timezone.now().date()

        records = (
            MobileAttendance.objects
            .filter(timestamp__date=target_date)
            .select_related('user', 'verification_session')
            .order_by('-timestamp')
        )

        result = []
        for rec in records:
            session = rec.verification_session
            result.append({
                'id': rec.id,
                'student_id': rec.user.student_id,
                'name': rec.user.get_full_name() or rec.user.username,
                'email': rec.user.email,
                'profile_image': _build_image_url(request, rec.user.profile_image),
                'status': rec.status,
                'timestamp': rec.timestamp,
                'verification_images': {
                    'front': _build_image_url(request, session.front_image) if session else None,
                    'right': _build_image_url(request, session.right_image) if session else None,
                    'left':  _build_image_url(request, session.left_image)  if session else None,
                },
            })

        return Response({
            'date': str(target_date),
            'count': len(result),
            'records': result,
        })


class AccountsStudentPerformanceAPIView(APIView):
    """
    GET /api/web/accounts/performance/
    All students with their performance stats: attendance %, focus %, quiz accuracy %.
    GET /api/web/accounts/performance/?student_id=<user_id> for a single student.
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        from accounts.models import StudentPerformance, QuizScore

        student_id = request.query_params.get('student_id')

        students_qs = User.objects.filter(is_teacher=False)
        if student_id:
            students_qs = students_qs.filter(id=student_id)

        result = []
        for user in students_qs.order_by('first_name', 'username'):
            perf = StudentPerformance.objects.filter(user=user).first()
            quiz_scores = list(
                QuizScore.objects
                .filter(student=user)
                .select_related('subject')
                .values('subject__name', 'lecture_number', 'score', 'taken_at')
                .order_by('subject__name', 'lecture_number')
            )
            result.append({
                'id': user.id,
                'student_id': user.student_id,
                'name': user.get_full_name() or user.username,
                'profile_image': _build_image_url(request, user.profile_image),
                'attendance_percentage': perf.attendance_percentage if perf else 0,
                'focus_level_percentage': perf.focus_level_percentage if perf else 0,
                'answer_accuracy_percentage': perf.answer_accuracy_percentage if perf else 0,
                'quiz_scores': quiz_scores,
            })

        if student_id and result:
            return Response(result[0])
        return Response({'total': len(result), 'students': result})


class AccountsVerificationSessionsAPIView(APIView):
    """
    GET /api/web/accounts/verification-sessions/
    Recent completed face-verification sessions with captured face images.
    Useful for reviewing which students registered their faces.
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        from accounts.models import VerificationSession

        sessions = (
            VerificationSession.objects
            .filter(is_completed=True)
            .select_related('user')
            .order_by('-completed_at')[:100]
        )

        result = []
        for s in sessions:
            result.append({
                'id': s.id,
                'student_id': s.user.student_id,
                'name': s.user.get_full_name() or s.user.username,
                'email': s.user.email,
                'profile_image': _build_image_url(request, s.user.profile_image),
                'completed_at': s.completed_at,
                'face_images': {
                    'front': _build_image_url(request, s.front_image),
                    'right': _build_image_url(request, s.right_image),
                    'left':  _build_image_url(request, s.left_image),
                },
            })

        return Response({'total': len(result), 'sessions': result})


class AccountsSubjectsAPIView(APIView):
    """
    GET /api/web/accounts/subjects/
    All subjects (from mobile app) with their enrolled student count and materials.
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        from accounts.models import Subject, Enrollment, Material

        subjects = Subject.objects.prefetch_related(
            'enrolled_students', 'materials', 'quiz_questions'
        ).select_related('teacher').order_by('name')

        result = []
        for subj in subjects:
            enrolled_count = subj.enrolled_students.count()
            materials = list(
                subj.materials.values('id', 'title', 'source_type', 'uploaded_at')
            )
            result.append({
                'id': subj.id,
                'name': subj.name,
                'code': subj.code,
                'description': subj.description,
                'teacher': subj.teacher.get_full_name() or subj.teacher.username if subj.teacher else None,
                'enrolled_count': enrolled_count,
                'materials_count': len(materials),
                'materials': materials,
                'quiz_questions_count': subj.quiz_questions.count(),
            })

        return Response({'total': len(result), 'subjects': result})


class ChatbotQuestionsSummaryAPIView(APIView):
    permission_classes = [permissions.AllowAny]
    """Get all chatbot questions with student counts (for the Chatbot Questions page)"""
    def get(self, request):
        questions = ChatbotQuestion.objects.select_related('lecture').annotate(
            student_count_annotated=Count('asked_by_students')
        ).order_by('-student_count_annotated')
        
        result = []
        for q in questions:
            result.append({
                'question': q.question_text,
                'student_count': q.student_count_annotated,
                'lecture_title': q.lecture.title,
                'created_at': q.created_at
            })
        
        return Response(result)


# ========== SENSOR DATA API VIEWS (ESP32) ==========

def get_sensor_thresholds(sensor_name, default_low, default_high, default_critical=None):
    """
    Get low, high, and critical threshold settings from SensorThreshold model database.
    If the threshold setting does not exist, it lazily creates it with defaults.
    """
    try:
        threshold, created = SensorThreshold.objects.get_or_create(
            sensor_name=sensor_name,
            defaults={
                'low_value': default_low,
                'high_value': default_high,
                'critical_value': default_critical
            }
        )
        low = threshold.low_value if threshold.low_value is not None else default_low
        high = threshold.high_value if threshold.high_value is not None else default_high
        critical = threshold.critical_value if threshold.critical_value is not None else default_critical
        return low, high, critical
    except Exception as e:
        logger.error(f"Error fetching sensor thresholds for {sensor_name}: {e}")
        return default_low, default_high, default_critical

@api_view(['POST'])
def receive_sensor_data(request):
    """
    Receives sensor readings from the ESP32 device.
    Expected payload:
    {
        "temperature": 26.5,
        "light": 1800,
        "sound": 1200,
        "flame": 4095
    }
    """
    try:
        data = request.data

        # FIX: Validate that all required fields are present and numeric
        required_fields = ['temperature', 'light', 'sound', 'flame']
        missing = [f for f in required_fields if data.get(f) is None]
        if missing:
            return Response({
                'status': 'error',
                'message': f'Missing required fields: {missing}'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            temperature = float(data['temperature'])
            light = int(data['light'])
            sound = int(data['sound'])
            flame = int(data['flame'])
        except (TypeError, ValueError) as ve:
            return Response({
                'status': 'error',
                'message': f'Invalid data type: {ve}'
            }, status=status.HTTP_400_BAD_REQUEST)

        reading = SensorReading.objects.create(
            temperature=temperature,
            light=light,
            sound=sound,
            flame=flame
        )

        # Fire alert if flame sensor indicates danger
        _, _, flame_critical = get_sensor_thresholds('flame', 0, 0, 1000)
        if flame < flame_critical:
            logger.warning(f"FIRE ALERT detected! Flame value: {flame} (reading id={reading.id})")

        return Response({
            'status': 'success',
            'message': 'Data received',
            'id': reading.id
        }, status=status.HTTP_201_CREATED)

    except Exception as e:
        logger.error(f"Error processing sensor data: {e}", exc_info=True)
        return Response({
            'status': 'error',
            'message': 'Could not process sensor data.'
        }, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET', 'POST'])
def send_command(request):
    """
    POST: المعلم أو النظام يرسل أمر أو تحديث حالة التنفيذ من ESP32
    {
        "command": "D"   # أو "N"
    }
    أو لتأكيد التنفيذ من ESP32:
    {
        "log_id": 12,
        "executed": true
    }
    
    GET: الحصول على أحدث أمر (يمكن تصفيتها باستخدام ?pending=true)
    """
    if request.method == 'GET':
        pending_only = request.query_params.get('pending', 'false').lower() == 'true'
        if pending_only:
            latest_cmd = CommandLog.objects.filter(executed=False).order_by('-sent_at').first()
        else:
            latest_cmd = CommandLog.objects.order_by('-sent_at').first()

        if latest_cmd:
            return Response({
                'command': latest_cmd.command,
                'log_id': latest_cmd.id,
                'sent_at': latest_cmd.sent_at.isoformat(),
                'executed': latest_cmd.executed
            })
        return Response({
            'command': 'N',
            'message': 'No commands found, returning default Normal'
        })

    # POST Method
    # Check if this is an execution acknowledgement from ESP32
    log_id = request.data.get('log_id')
    if log_id is not None:
        try:
            cmd_log = CommandLog.objects.get(id=log_id)
            cmd_log.executed = request.data.get('executed', True)
            cmd_log.save()
            return Response({
                'status': 'success',
                'message': f'Command log {log_id} updated',
                'executed': cmd_log.executed
            })
        except CommandLog.DoesNotExist:
            return Response({
                'status': 'error',
                'message': 'Command log not found'
            }, status=status.HTTP_404_NOT_FOUND)

    # Standard command sending logic
    command = request.data.get('command')
    if command not in ['D', 'N']:
        return Response({
            'error': 'يجب إرسال أمر D أو N فقط'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # تسجيل الأمر في قاعدة البيانات
    cmd_log = CommandLog.objects.create(command=command)
    
    # في حالة تفعيل التشتت
    if command == 'D':
        DistractionEvent.objects.create()  # بدء حدث تشتت جديد
    elif command == 'N':
        # إغلاق آخر حدث تشتت مفتوح
        last_event = DistractionEvent.objects.filter(end_time__isnull=True).last()
        if last_event:
            last_event.end_time = timezone.now()
            duration = (last_event.end_time - last_event.start_time).total_seconds()
            last_event.duration_seconds = int(duration)
            last_event.save()
    
    return Response({
        'status': 'Command sent',
        'command': command,
        'log_id': cmd_log.id
    })

@api_view(['GET'])
def get_latest_readings(request):
    """عرض أحدث 10 قراءات من قاعدة البيانات"""
    readings = SensorReading.objects.all()[:10]
    serializer = SensorReadingSerializer(readings, many=True)
    return Response(serializer.data)

@api_view(['GET'])
def get_statistics(request):
    """إحصائيات بسيطة للنظام"""
    total_readings = SensorReading.objects.count()
    avg_temp = SensorReading.objects.aggregate(
        avg=Avg('temperature')
    )['avg']
    
    distractions_count = DistractionEvent.objects.count()
    
    latest = SensorReading.objects.first()
    latest_data = None
    if latest:
        latest_data = {
            'temp': latest.temperature,
            'light': latest.light,
            'time': latest.created_at
        }
    
    return Response({
        'total_readings': total_readings,
        'average_temperature': round(avg_temp, 1) if avg_temp else 0,
        'distractions_count': distractions_count,
        'latest_data': latest_data
    })


# ========== EMBEDDED DASHBOARD API VIEW ==========

class EmbeddedDashboardAPIView(APIView):
    """
    Consolidated dashboard endpoint that serves **live** sensor data
    from the SensorReading table (populated by the ESP32 device).

    Nothing here is hard-coded — every value comes from the database.

    GET /api/web/embedded-dashboard/
    Optional query params:
        ?history=<N>   Number of recent readings to include (default 20, max 100)
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        from django.db.models import Min, Max

        # --- How many historical readings to return ---
        try:
            history_count = min(int(request.query_params.get('history', 20)), 100)
        except (TypeError, ValueError):
            history_count = 20

        # --- Fetch historical readings and identify the latest ---
        history_limit = max(history_count, 1)
        history = list(SensorReading.objects.all()[:history_limit])

        if not history:
            return Response({
                'status': 'no_data',
                'message': 'No sensor readings available yet. '
                           'Ensure the ESP32 is sending data to /api/web/sensor-data/.'
            })

        latest = history[0]

        # --- Aggregates over the last hour ---
        one_hour_ago = timezone.now() - timezone.timedelta(hours=1)
        recent_qs = SensorReading.objects.filter(created_at__gte=one_hour_ago)
        aggregates = recent_qs.aggregate(
            avg_temperature=Avg('temperature'),
            avg_light=Avg('light'),
            avg_sound=Avg('sound'),
            avg_flame=Avg('flame'),
            min_temperature=Min('temperature'),
            max_temperature=Max('temperature'),
            min_light=Min('light'),
            max_light=Max('light'),
        )

        # --- Determine environment status from real readings ---
        temp = latest.temperature
        light = latest.light
        sound = latest.sound
        flame = latest.flame

        # Fetch thresholds dynamically from the database
        temp_low, temp_high, temp_critical = get_sensor_thresholds('temperature', 18.0, 26.0, 32.0)
        light_low, light_high, _ = get_sensor_thresholds('light', 500, 2000)
        sound_low, sound_high, _ = get_sensor_thresholds('sound', 500, 2000)
        _, _, flame_critical = get_sensor_thresholds('flame', 0, 0, 1000)

        # Temperature status
        if temp < temp_low:
            temp_status = 'cold'
        elif temp <= temp_high:
            temp_status = 'comfortable'
        elif temp <= temp_critical:
            temp_status = 'warm'
        else:
            temp_status = 'hot'

        # Light status (ESP32 LDR: 0 = bright, 4095 = dark)
        if light < light_low:
            light_status = 'bright'
        elif light < light_high:
            light_status = 'moderate'
        else:
            light_status = 'dim'

        # Sound status
        if sound < sound_low:
            sound_status = 'quiet'
        elif sound < sound_high:
            sound_status = 'moderate'
        else:
            sound_status = 'loud'

        # Fire alert (flame sensor: low value = fire detected)
        fire_alert = flame < flame_critical

        # --- Distraction stats ---
        distraction_stats = DistractionEvent.objects.aggregate(
            total=Count('id'),
            active=Count('id', filter=Q(end_time__isnull=True))
        )
        total_distractions = distraction_stats['total'] or 0
        active_distraction = (distraction_stats['active'] or 0) > 0

        # --- Historical readings (most recent N) ---
        history_data = [
            {
                'id': r.id,
                'temperature': r.temperature,
                'light': r.light,
                'sound': r.sound,
                'flame': r.flame,
                'created_at': r.created_at.isoformat(),
            }
            for r in history[:history_count]
        ]

        # --- Total reading count ---
        total_readings = SensorReading.objects.count()

        return Response({
            'latest_reading': {
                'id': latest.id,
                'temperature': latest.temperature,
                'light': latest.light,
                'sound': latest.sound,
                'flame': latest.flame,
                'created_at': latest.created_at.isoformat(),
            },
            'environment_status': {
                'temperature': temp_status,
                'light': light_status,
                'sound': sound_status,
                'fire_alert': fire_alert,
            },
            'averages_last_hour': {
                'temperature': round(aggregates['avg_temperature'], 1) if aggregates['avg_temperature'] else None,
                'light': round(aggregates['avg_light'], 1) if aggregates['avg_light'] else None,
                'sound': round(aggregates['avg_sound'], 1) if aggregates['avg_sound'] else None,
                'flame': round(aggregates['avg_flame'], 1) if aggregates['avg_flame'] else None,
            },
            'ranges_last_hour': {
                'temperature_min': aggregates['min_temperature'],
                'temperature_max': aggregates['max_temperature'],
                'light_min': aggregates['min_light'],
                'light_max': aggregates['max_light'],
            },
            'distractions': {
                'total_events': total_distractions,
                'active_now': active_distraction,
            },
            'total_readings': total_readings,
            'reading_history': history_data,
        })


class LiveSensorDataAPIView(APIView):
    """
    Highly flexible, scalable, and efficient live sensor data endpoint.
    GET /api/web/live-sensor-data/
    Params:
      ?range=last_1_hour|last_6_hours|last_24_hours|last_7_days|last_30_days|all
      ?limit=N (max 500, default 100)
      ?sensors=temperature,light,sound,flame (comma separated list)
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        from django.db.models import Min, Max, Avg

        # 1. Parse time range
        range_param = request.query_params.get('range', 'last_1_hour')
        now = timezone.now()

        range_mapping = {
            'last_1_hour': now - timezone.timedelta(hours=1),
            'last_6_hours': now - timezone.timedelta(hours=6),
            'last_24_hours': now - timezone.timedelta(hours=24),
            'last_7_days': now - timezone.timedelta(days=7),
            'last_30_days': now - timezone.timedelta(days=30),
            'all': None
        }

        cutoff_time = range_mapping.get(range_param, range_mapping['last_1_hour'])

        # 2. Parse limit
        try:
            limit = min(int(request.query_params.get('limit', 100)), 500)
        except (TypeError, ValueError):
            limit = 100

        # 3. Parse sensor filter list
        sensors_param = request.query_params.get('sensors', '')
        allowed_sensors = {'temperature', 'light', 'sound', 'flame'}
        if sensors_param:
            requested_sensors = [s.strip().lower() for s in sensors_param.split(',')]
            selected_sensors = [s for s in requested_sensors if s in allowed_sensors]
        else:
            selected_sensors = list(allowed_sensors)
        if not selected_sensors:
            selected_sensors = list(allowed_sensors)

        # Query latest reading
        latest = SensorReading.objects.first()

        if latest is None:
            return Response({
                'status': 'no_data',
                'message': 'No sensor readings available yet.'
            })

        # Calculate time-range aggregates
        recent_qs = SensorReading.objects.all()
        if cutoff_time:
            recent_qs = recent_qs.filter(created_at__gte=cutoff_time)

        # Build aggregation dict dynamically based on selected sensors
        agg_kwargs = {}
        for sensor in selected_sensors:
            agg_kwargs[f'avg_{sensor}'] = Avg(sensor)
            if sensor == 'temperature':
                agg_kwargs[f'min_{sensor}'] = Min(sensor)
                agg_kwargs[f'max_{sensor}'] = Max(sensor)

        aggregates = recent_qs.aggregate(**agg_kwargs) if agg_kwargs else {}

        # Fetch thresholds dynamically from the database
        temp_low, temp_high, temp_critical = get_sensor_thresholds('temperature', 18.0, 26.0, 32.0)
        light_low, light_high, _ = get_sensor_thresholds('light', 500, 2000)
        sound_low, sound_high, _ = get_sensor_thresholds('sound', 500, 2000)
        _, _, flame_critical = get_sensor_thresholds('flame', 0, 0, 1000)

        # Temperature status
        temp = latest.temperature
        if temp < temp_low:
            temp_status = 'cold'
        elif temp <= temp_high:
            temp_status = 'comfortable'
        elif temp <= temp_critical:
            temp_status = 'warm'
        else:
            temp_status = 'hot'

        # Light status (ESP32 LDR: 0 = bright, 4095 = dark)
        light = latest.light
        if light < light_low:
            light_status = 'bright'
        elif light < light_high:
            light_status = 'moderate'
        else:
            light_status = 'dim'

        # Sound status
        sound = latest.sound
        if sound < sound_low:
            sound_status = 'quiet'
        elif sound < sound_high:
            sound_status = 'moderate'
        else:
            sound_status = 'loud'

        # Fire alert (flame sensor: low value = fire detected)
        flame = latest.flame
        fire_alert = flame < flame_critical

        # Environment status dict dynamically filtered by selected sensors
        env_status = {}
        if 'temperature' in selected_sensors:
            env_status['temperature'] = temp_status
        if 'light' in selected_sensors:
            env_status['light'] = light_status
        if 'sound' in selected_sensors:
            env_status['sound'] = sound_status
        if 'flame' in selected_sensors:
            env_status['fire_alert'] = fire_alert

        # Distraction stats
        distraction_stats = DistractionEvent.objects.aggregate(
            total=Count('id'),
            active=Count('id', filter=Q(end_time__isnull=True))
        )
        total_distractions = distraction_stats['total'] or 0
        active_distraction = (distraction_stats['active'] or 0) > 0

        # Retrieve history
        history = list(recent_qs[:limit])

        history_data = []
        for r in history:
            item = {'timestamp': r.created_at.isoformat()}
            for sensor in selected_sensors:
                item[sensor] = getattr(r, sensor)
            history_data.append(item)

        # Build clean Response dict according to approved plan
        current_data = {
            'timestamp': latest.created_at.isoformat()
        }
        for sensor in selected_sensors:
            current_data[sensor] = getattr(latest, sensor)

        summary_data = {
            'reading_count': recent_qs.count()
        }
        for sensor in selected_sensors:
            avg_val = aggregates.get(f'avg_{sensor}')
            summary_data[f'avg_{sensor}'] = round(avg_val, 1) if avg_val is not None else None
            if sensor == 'temperature':
                summary_data[f'min_{sensor}'] = aggregates.get(f'min_{sensor}')
                summary_data[f'max_{sensor}'] = aggregates.get(f'max_{sensor}')

        response_data = {
            'current': current_data,
            'status': env_status,
            'summary': summary_data,
            'history': history_data,
            'distractions': {
                'total': total_distractions,
                'active': active_distraction,
            },
            'meta': {
                'range': range_param,
                'from': cutoff_time.isoformat() if cutoff_time else None,
                'to': now.isoformat(),
                'total_readings_in_db': SensorReading.objects.count()
            }
        }

        return Response(response_data)


# ==================== DOCTOR PERFORMANCE (AI Charisma Analyzer) ====================

_STATUS_MAP = {
    'Highly Active': 'highly_active',
    'Good Presence': 'good_presence',
    'Low Energy': 'low_energy',
}


class DoctorPerformanceAPIView(APIView):
    """
    POST /api/web/doctor-performance/
        Receive a snapshot from the charisma analyzer script.
        Body: { motion_score, vocal_energy, charisma_score, status, lecture_id? }

    GET /api/web/doctor-performance/
        Return the 50 most recent records.
        Query params:
          ?lecture_id=<id>  – filter by lecture
          ?latest=1         – return only the single most recent record
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        latest_only = request.query_params.get('latest')
        lecture_id = request.query_params.get('lecture_id')

        qs = DoctorPerformanceRecord.objects.all()
        if lecture_id:
            qs = qs.filter(lecture_id=lecture_id)

        if latest_only:
            record = qs.first()
            if not record:
                return Response({'status': 'no_data', 'message': 'No records yet'})
            return Response(DoctorPerformanceRecordSerializer(record).data)

        records = qs[:50]
        return Response(DoctorPerformanceRecordSerializer(records, many=True).data)

    def post(self, request):
        motion_score = request.data.get('motion_score')
        vocal_energy = request.data.get('vocal_energy')
        charisma_score = request.data.get('charisma_score')
        status_text = request.data.get('status', 'Low Energy')
        lecture_id = request.data.get('lecture_id')

        if any(v is None for v in [motion_score, vocal_energy, charisma_score]):
            return Response(
                {'error': 'motion_score, vocal_energy, and charisma_score are required'},
                status=400
            )

        try:
            motion_score = float(motion_score)
            vocal_energy = float(vocal_energy)
            charisma_score = float(charisma_score)
        except (TypeError, ValueError) as e:
            return Response({'error': f'Invalid numeric values: {e}'}, status=400)

        status_key = _STATUS_MAP.get(status_text, 'low_energy')

        # Auto-detect active lecture when not provided
        lecture = None
        if lecture_id:
            lecture = Lecture.objects.filter(id=lecture_id).first()
        else:
            lecture = Lecture.objects.filter(is_active=True).first()

        record = DoctorPerformanceRecord.objects.create(
            lecture=lecture,
            motion_score=motion_score,
            vocal_energy=vocal_energy,
            charisma_score=charisma_score,
            status=status_key,
        )

        # Roll the lecture's aggregate metrics using the 10 most recent readings
        if lecture:
            recent = list(
                DoctorPerformanceRecord.objects.filter(lecture=lecture).order_by('-recorded_at')[:10]
            )
            if recent:
                lecture.body_language = round(sum(r.motion_score for r in recent) / len(recent), 1)
                lecture.audio_clarity = round(sum(r.vocal_energy for r in recent) / len(recent), 1)
                lecture.save(update_fields=['body_language', 'audio_clarity'])

        return Response({
            'status': 'success',
            'id': record.id,
            'charisma_score': record.charisma_score,
            'status_label': status_text,
        }, status=201)


class DoctorPerformanceSummaryAPIView(APIView):
    """
    GET /api/web/doctor-performance/summary/
        Overall summary of doctor charisma data.
        Optional ?lecture_id=<id> to scope to a single lecture.
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        lecture_id = request.query_params.get('lecture_id')

        qs = DoctorPerformanceRecord.objects.all()
        if lecture_id:
            qs = qs.filter(lecture_id=lecture_id)

        agg = qs.aggregate(
            avg_charisma=Avg('charisma_score'),
            avg_motion=Avg('motion_score'),
            avg_vocal=Avg('vocal_energy'),
            total_records=Count('id'),
        )

        latest = qs.first()

        status_distribution = {
            key: qs.filter(status=key).count()
            for key, _ in DoctorPerformanceRecord.STATUS_CHOICES
        }

        return Response({
            'summary': {
                'avg_charisma_score': round(agg['avg_charisma'], 1) if agg['avg_charisma'] else 0,
                'avg_motion_score': round(agg['avg_motion'], 1) if agg['avg_motion'] else 0,
                'avg_vocal_energy': round(agg['avg_vocal'], 1) if agg['avg_vocal'] else 0,
                'total_records': agg['total_records'],
            },
            'latest': DoctorPerformanceRecordSerializer(latest).data if latest else None,
            'status_distribution': status_distribution,
        })
    
# views.py - أضف في آخر الملف

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from .models import Lecture

class ReceiveAILectureMetricsView(APIView):
    """
    API endpoint for AI system to send lecture performance metrics.
    Updates audio_clarity and body_language for a specific lecture.
    
    Expected JSON:
    {
        "lecture_id": 1,
        "audio_clarity": 85,
        "body_language": 72
    }
    """
    
    def post(self, request):
        lecture_id = request.data.get('lecture_id')
        audio_clarity = request.data.get('audio_clarity')
        body_language = request.data.get('body_language')
        
        # Validation
        if not lecture_id:
            return Response(
                {'error': 'lecture_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if audio_clarity is None and body_language is None:
            return Response(
                {'error': 'At least one of audio_clarity or body_language is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            lecture = Lecture.objects.get(id=lecture_id)
        except Lecture.DoesNotExist:
            return Response(
                {'error': f'Lecture with id {lecture_id} not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Update metrics if provided
        if audio_clarity is not None:
            # Ensure value is between 0 and 100
            audio_clarity = max(0, min(100, audio_clarity))
            lecture.audio_clarity = audio_clarity
        
        if body_language is not None:
            body_language = max(0, min(100, body_language))
            lecture.body_language = body_language
        
        # Update tracking fields
        lecture.last_ai_update = timezone.now()
        lecture.ai_update_count += 1
        lecture.save()
        
        return Response({
            'success': True,
            'lecture_id': lecture.id,
            'title': lecture.title,
            'audio_clarity': lecture.audio_clarity,
            'body_language': lecture.body_language,
            'last_ai_update': lecture.last_ai_update,
            'ai_update_count': lecture.ai_update_count
        }, status=status.HTTP_200_OK)
    
    def get(self, request, lecture_id=None):
        """
        Optional: Get metrics for a specific lecture
        """
        if lecture_id:
            try:
                lecture = Lecture.objects.get(id=lecture_id)
                return Response({
                    'id': lecture.id,
                    'title': lecture.title,
                    'audio_clarity': lecture.audio_clarity,
                    'body_language': lecture.body_language,
                    'last_ai_update': lecture.last_ai_update,
                    'ai_update_count': lecture.ai_update_count
                })
            except Lecture.DoesNotExist:
                return Response({'error': 'Lecture not found'}, status=404)
        else:
            # Get all lectures with metrics
            lectures = Lecture.objects.all().values('id', 'title', 'audio_clarity', 'body_language', 'last_ai_update', 'ai_update_count')
            return Response(list(lectures))    