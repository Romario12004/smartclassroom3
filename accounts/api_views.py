from rest_framework import viewsets, permissions, status
from rest_framework.response import Response
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from .models import Subject, Enrollment, Material, VerificationSession, Attendance, ChatMessage, StudentPerformance, QuizScore, Notification, QuizQuestion, QuizLock
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from .serializers import (
    UserSerializer, SubjectSerializer, EnrollmentSerializer,
    MaterialSerializer, VerificationSessionSerializer, AttendanceSerializer,
    ChatbotSerializer, StudentPerformanceSerializer, FullProfileSerializer,
    NotificationSerializer, CustomTokenObtainPairSerializer
)

class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer

from .ai_logic import get_ai_response
import json
import random
import logging
from datetime import timedelta
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from django.utils.html import strip_tags, escape
from django.db import models

logger = logging.getLogger(__name__)

User = get_user_model()


# ─────────────────────────────────────────────
# Shared helper — avoids duplicating 20 lines
# in DashboardAPIView and UserProfileAPIView
# ─────────────────────────────────────────────
def _sync_web_metrics_to_performance(user, performance):
    """
    Pull the latest attention/attendance stats from web_apis models
    and write them back into the mobile StudentPerformance record.
    All errors are swallowed so the calling view never breaks.
    """
    try:
        from web_apis.models import Student, AttentionRecord, WebAttendance
        from django.db.models import Avg

        student_profile = Student.objects.filter(user=user).first()
        if student_profile:
            # 1. Update Focus Level from Web Attention Records
            avg_attention = AttentionRecord.objects.filter(
                student=student_profile
            ).aggregate(Avg('attention_rate'))['attention_rate__avg']
            if avg_attention is not None:
                performance.focus_level_percentage = round(avg_attention, 2)

            # 2. Update Attendance Rate from Web Attendance
            total_lectures = WebAttendance.objects.filter(student=student_profile).count()
            if total_lectures > 0:
                present_count = WebAttendance.objects.filter(
                    student=student_profile, is_present=True
                ).count()
                performance.attendance_percentage = round(
                    (present_count / total_lectures) * 100, 2
                )

            performance.save()
    except Exception as e:
        logger.warning(f"Could not sync web metrics for user {user.id}: {e}")


# ─────────────────────────────────────────────
# ViewSets
# ─────────────────────────────────────────────

class SubjectViewSet(viewsets.ModelViewSet):
    serializer_class = SubjectSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.is_teacher:
            return Subject.objects.filter(teacher=user).select_related('teacher')
        # For students, return subjects they are enrolled in
        return Subject.objects.filter(
            enrolled_students__student=user
        ).select_related('teacher')

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response({"subjects": serializer.data})

    @action(detail=False, methods=['get'])
    def discover(self, request):
        """Returns subjects the user is NOT enrolled in."""
        user = request.user
        if user.is_teacher:
            queryset = Subject.objects.exclude(teacher=user).select_related('teacher')
        else:
            queryset = Subject.objects.exclude(
                enrolled_students__student=user
            ).select_related('teacher')

        serializer = self.get_serializer(queryset, many=True)
        return Response({"subjects": serializer.data})

    def perform_create(self, serializer):
        serializer.save(teacher=self.request.user)


class MaterialViewSet(viewsets.ModelViewSet):
    queryset = Material.objects.all().select_related('teacher', 'subject')
    serializer_class = MaterialSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        serializer.save(teacher=self.request.user)


# ─────────────────────────────────────────────
# Custom API Endpoints
# ─────────────────────────────────────────────

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def subjects_with_materials(request, pk):
    """GET /api/subjects-with-materials/<pk>/ → returns single subject with nested materials"""
    subject = get_object_or_404(Subject.objects.select_related('teacher'), pk=pk)
    serializer = SubjectSerializer(subject, context={'request': request})
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def materials_filter(request):
    """GET /api/materials-filter/?subject=<id> → returns materials filtered by subject_id"""
    subject_id = request.query_params.get('subject')
    if subject_id:
        subject_id = strip_tags(subject_id).strip()
        materials = Material.objects.filter(subject_id=subject_id).select_related('teacher', 'subject')

        if materials.exists():
            serializer = MaterialSerializer(materials, many=True, context={'request': request})
            return Response(serializer.data)

    # Fallback response if no materials found or no subject_id
    latest_materials = Material.objects.all().order_by('-uploaded_at')[:10].select_related('teacher', 'subject')
    serializer = MaterialSerializer(latest_materials, many=True, context={'request': request})
    return Response({
        "message": "No materials found" if subject_id else "No subject provided",
        "fallback": True,
        "materials": serializer.data
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def fallback_latest_materials(request):
    """GET /api/fallback/ → returns latest 10 materials"""
    materials = Material.objects.all().order_by('-uploaded_at')[:10].select_related('teacher', 'subject')
    serializer = MaterialSerializer(materials, many=True, context={'request': request})
    return Response({
        "message": "Fallback - latest materials",
        "count": len(materials),
        "materials": serializer.data
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def smart_unified_api(request, pk=None, materials_only=False):
    """
    ONE smart unified endpoint:
    - GET /api/smart/subjects/<pk>/ (returns subject+materials)
    - GET /api/smart/subjects/<pk>/materials/ (returns materials only)
    - GET /api/smart/materials/?subject=<id> (filters)
    """
    subject_id_param = request.query_params.get('subject')

    # Case 1: /api/smart/subjects/<pk>/
    if pk and not materials_only:
        subject = get_object_or_404(Subject.objects.select_related('teacher'), pk=pk)
        serializer = SubjectSerializer(subject, context={'request': request})
        return Response(serializer.data)

    # Case 2: /api/smart/subjects/<pk>/materials/
    if pk and materials_only:
        subject = get_object_or_404(Subject.objects.select_related('teacher'), pk=pk)
        materials = subject.materials.all().select_related('teacher', 'subject')
        serializer = MaterialSerializer(materials, many=True, context={'request': request})
        return Response(serializer.data)

    # Case 3: /api/smart/materials/?subject=<id>
    if subject_id_param:
        materials = Material.objects.filter(
            subject_id=subject_id_param
        ).select_related('teacher', 'subject')
        if materials.exists():
            serializer = MaterialSerializer(materials, many=True, context={'request': request})
            return Response(serializer.data)

    # Fallback if none match or materials don't exist
    latest_materials = Material.objects.all().order_by('-uploaded_at')[:10].select_related('teacher', 'subject')
    serializer = MaterialSerializer(latest_materials, many=True, context={'request': request})
    return Response({
        "message": "No specific match found, providing fallback",
        "fallback": True,
        "materials": serializer.data
    })


# ─────────────────────────────────────────────
# Auth Views
# ─────────────────────────────────────────────

class RegisterAPIView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = request.data.get('email')
        username = request.data.get('username')
        password = request.data.get('password')
        is_teacher = request.data.get('is_teacher', False)

        if not email or not password:
            return Response({'error': 'Email and password are required'}, status=status.HTTP_400_BAD_REQUEST)

        # Sanitize input (XSS prevention — SQL injection is handled by Django ORM parameterized queries)
        email = strip_tags(str(email)).strip()
        # Auto-derive username from email prefix if not provided
        if not username:
            base = email.split('@')[0]
            username = base
            suffix = 1
            while User.objects.filter(username=username).exists():
                username = f"{base}{suffix}"
                suffix += 1
        else:
            username = strip_tags(str(username)).strip()

        if User.objects.filter(email=email).exists():
            return Response({'error': 'User with this email already exists'}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.create_user(
            email=email, username=username, password=password, is_teacher=is_teacher
        )
        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserSerializer(user).data,
            'refresh': str(refresh),
            'access': str(refresh.access_token),
            'user_id': user.id,
            'email': user.email,
        }, status=status.HTTP_201_CREATED)


class CustomUserViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['get'])
    def me(self, request):
        serializer = self.get_serializer(request.user)
        return Response(serializer.data)


class ProfileAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data)

    def patch(self, request):
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class EnrollmentViewSet(viewsets.ModelViewSet):
    queryset = Enrollment.objects.all().select_related('student', 'subject__teacher')
    serializer_class = EnrollmentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.is_teacher:
            return Enrollment.objects.filter(
                subject__teacher=user
            ).select_related('student', 'subject__teacher')
        return Enrollment.objects.filter(
            student=user
        ).select_related('student', 'subject__teacher')

    def perform_create(self, serializer):
        enrollment = serializer.save(student=self.request.user)

        # Connect to Web API models
        try:
            from web_apis.models import Student, Course
            # 1. Ensure Web Student profile exists
            student_profile, created = Student.objects.get_or_create(
                user=self.request.user,
                defaults={'student_id': self.request.user.student_id or f"STU_{self.request.user.id}"}
            )

            # 2. Try to find a matching Web Course by name or code
            subject = enrollment.subject
            course = Course.objects.filter(
                models.Q(name__iexact=subject.name) | models.Q(code__iexact=subject.code)
            ).first()

            if course:
                student_profile.courses.add(course)
        except Exception as e:
            logger.warning(f"Error syncing enrollment to web dashboard for user {self.request.user.id}: {e}")


class AttendanceViewSet(viewsets.ModelViewSet):
    queryset = Attendance.objects.all().select_related('user', 'verification_session')
    serializer_class = AttendanceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.is_teacher:
            return Attendance.objects.filter(
                user__enrollments__subject__teacher=user
            ).select_related('user', 'verification_session').distinct()
        return Attendance.objects.filter(
            user=user
        ).select_related('user', 'verification_session')


class VerificationSessionViewSet(viewsets.ModelViewSet):
    queryset = VerificationSession.objects.all().select_related('user')
    serializer_class = VerificationSessionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if self.request.user.is_teacher:
            return VerificationSession.objects.all().select_related('user')
        return VerificationSession.objects.filter(
            user=self.request.user
        ).select_related('user')


# ─────────────────────────────────────────────
# Chatbot View
# ─────────────────────────────────────────────

class ChatbotView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        messages = ChatMessage.objects.filter(
            user=request.user
        ).order_by('-created_at')[:100]  # Limit to last 100 messages for performance
        serializer = ChatbotSerializer(list(reversed(messages)), many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        # FIX: check for None before calling strip_tags
        user_message = request.data.get('message')
        subject = request.data.get('subject_context')

        if not user_message:
            return Response({'error': 'Message cannot be empty'}, status=status.HTTP_400_BAD_REQUEST)

        # Sanitize message and subject for XSS
        user_message = strip_tags(str(user_message))
        subject = strip_tags(str(subject)) if subject else None

        bot_reply = get_ai_response(user_message, subject)
        chat_instance = ChatMessage.objects.create(
            user=request.user, message=user_message, response=bot_reply, subject=subject
        )

        # Sync question to web_apis so it appears on the web Chatbot Questions page
        try:
            from web_apis.models import Student as WebStudent, Lecture, ChatbotQuestion, ChatbotQuestionInteraction

            # 1. Ensure a web Student profile exists for this user
            web_student, _ = WebStudent.objects.get_or_create(
                user=request.user,
                defaults={'student_id': request.user.student_id or f"STU_{request.user.id}"}
            )

            # 2. Find the best matching lecture (active first, then latest)
            lecture = Lecture.objects.filter(is_active=True).first()
            if not lecture:
                lecture = Lecture.objects.order_by('-date', '-time_start').first()

            if lecture:
                # 3. Create or get the ChatbotQuestion (deduplicates identical questions per lecture)
                chatbot_q, _ = ChatbotQuestion.objects.get_or_create(
                    question_text=user_message.strip(),
                    lecture=lecture,
                    defaults={'answer': bot_reply}
                )
                # 4. Record that this student asked this question
                ChatbotQuestionInteraction.objects.get_or_create(
                    student=web_student,
                    question=chatbot_q
                )
        except Exception as e:
            # Never let the sync break the mobile chatbot flow
            logger.warning(f"Error syncing chatbot question to web dashboard for user {request.user.id}: {e}")

        serializer = ChatbotSerializer(chat_instance)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


# ─────────────────────────────────────────────
# Dashboard & Profile Views
# ─────────────────────────────────────────────

class DashboardAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        performance, _ = StudentPerformance.objects.get_or_create(user=user)
        _sync_web_metrics_to_performance(user, performance)
        serializer = StudentPerformanceSerializer(performance)
        return Response(serializer.data)


class UserProfileAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        performance, _ = StudentPerformance.objects.get_or_create(user=user)
        _sync_web_metrics_to_performance(user, performance)

        data = {
            "attendance_rate": performance.attendance_percentage,
            "focus_average": performance.focus_level_percentage,
        }
        serializer = FullProfileSerializer(data, context={'user': user})
        return Response(serializer.data)


# ─────────────────────────────────────────────
# Password Reset Views
# ─────────────────────────────────────────────

class ForgotPasswordAPIView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = request.data.get('email')
        if not email:
            return Response({'error': 'Email is required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            user = User.objects.get(email=email)
            otp = ''.join([str(random.randint(0, 9)) for _ in range(6)])
            user.reset_code = otp
            user.reset_code_expires_at = timezone.now() + timedelta(minutes=10)
            user.save()
            try:
                send_mail(
                    subject='Smart Classroom - OTP Verification',
                    message=f'Your OTP is: {otp}',
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[email],
                    fail_silently=False
                )
            except Exception as e:
                import traceback
                try:
                    with open(settings.BASE_DIR / 'email_error.txt', 'w') as f:
                        f.write(f"Error sending email to {email}:\n{str(e)}\n\nTraceback:\n{traceback.format_exc()}")
                except Exception:
                    pass

            # Write OTP to a local file in the project root if in DEBUG mode so the developer can easily see it in the editor
            if settings.DEBUG:
                try:
                    with open(settings.BASE_DIR / 'otp.txt', 'w') as f:
                        f.write(f"OTP for {email}: {otp}\nSent at: {timezone.now()}\n")
                except Exception as e:
                    logger.warning(f"Could not write OTP to otp.txt file: {e}")

            # Return the OTP in the response for developer testing if in DEBUG mode
            response_data = {'message': 'OTP sent to your email address'}
            if settings.DEBUG:
                response_data['otp'] = otp
            return Response(response_data, status=status.HTTP_200_OK)
        except User.DoesNotExist:
            return Response({'error': 'Not found'}, status=status.HTTP_404_NOT_FOUND)


class VerifyOTPAPIView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = request.data.get('email')
        otp = request.data.get('otp') or request.data.get('code')
        if not email or not otp:
            return Response({'error': 'Email and OTP/code are required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            user = User.objects.get(email=email)
            if (user.reset_code == otp
                    and user.reset_code_expires_at
                    and user.reset_code_expires_at > timezone.now()):
                return Response({'message': 'OTP Verified'}, status=status.HTTP_200_OK)
            return Response({'error': 'Invalid or expired OTP'}, status=status.HTTP_400_BAD_REQUEST)
        except User.DoesNotExist:
            return Response({'error': 'Not found'}, status=status.HTTP_404_NOT_FOUND)


class ResetPasswordAPIView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = request.data.get('email')
        otp = request.data.get('otp') or request.data.get('code')
        # FIX: Use snake_case field names — the old 'New Password' / 'Confirm Password'
        # keys with spaces break most HTTP clients
        pwd = request.data.get('new_password') or request.data.get('New Password')
        cpwd = request.data.get('confirm_password') or request.data.get('Confirm Password')

        if not pwd or not cpwd:
            return Response({'error': 'new_password and confirm_password are required'}, status=status.HTTP_400_BAD_REQUEST)
        if pwd != cpwd:
            return Response({'error': 'Passwords do not match'}, status=status.HTTP_400_BAD_REQUEST)
        if not email or not otp:
            return Response({'error': 'email and otp are required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            user = User.objects.get(email=email)
            if user.reset_code == otp:
                # FIX: Check OTP expiry — previously only verify-otp checked, reset-password didn't
                if not user.reset_code_expires_at or user.reset_code_expires_at <= timezone.now():
                    return Response({'error': 'OTP has expired. Please request a new one.'}, status=status.HTTP_400_BAD_REQUEST)
                user.set_password(pwd)
                user.reset_code = None
                user.reset_code_expires_at = None
                user.save()
                return Response({'message': 'Password reset successful'}, status=status.HTTP_200_OK)
            return Response({'error': 'Invalid OTP'}, status=status.HTTP_400_BAD_REQUEST)
        except User.DoesNotExist:
            return Response({'error': 'Not found'}, status=status.HTTP_404_NOT_FOUND)


# ─────────────────────────────────────────────
# Ask Question View
# ─────────────────────────────────────────────

class AskQuestionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        question_text = request.data.get('question')
        is_anonymous = request.data.get('is_anonymous', True)
        lecture_id = request.data.get('lecture_id')

        if not question_text:
            return Response({'error': 'Question text is required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            from web_apis.models import Student, Lecture, StudentQuestion

            # Find or create web student profile
            student, _ = Student.objects.get_or_create(
                user=user,
                defaults={'student_id': user.student_id or f"STU_{user.id}"}
            )

            # Find appropriate lecture
            if lecture_id:
                lecture = get_object_or_404(Lecture, id=lecture_id)
            else:
                lecture = Lecture.objects.filter(is_active=True).first()
                if not lecture:
                    lecture = Lecture.objects.order_by('-date', '-time_start').first()

            if not lecture:
                return Response(
                    {'error': 'No lecture found to submit questions to'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Sanitize question text for XSS
            question_text = strip_tags(str(question_text))

            question = StudentQuestion.objects.create(
                student=student,
                lecture=lecture,
                question_text=question_text,
                is_anonymous=is_anonymous
            )

            return Response({
                'status': 'success',
                'message': 'Question sent successfully!',
                'id': question.id,
                'lecture_title': lecture.title
            }, status=status.HTTP_201_CREATED)

        except Exception as e:
            # FIX: Log the error but return a generic message (don't leak internals)
            logger.error(f"Error in AskQuestionAPIView for user {user.id}: {e}", exc_info=True)
            return Response(
                {'error': 'Could not submit question. Please try again.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


# ─────────────────────────────────────────────
# Notifications
# ─────────────────────────────────────────────

class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)

    @action(detail=False, methods=['post'])
    def mark_all_as_read(self, request):
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return Response({'status': 'all marked as read'})

    @action(detail=True, methods=['post'])
    def mark_as_read(self, request, pk=None):
        notification = self.get_object()
        notification.is_read = True
        notification.save()
        return Response({'status': 'marked as read'})


# ─────────────────────────────────────────────
# Chatbot History (separate URL expected by mobile)
# ─────────────────────────────────────────────

class ChatbotHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        messages = ChatMessage.objects.filter(
            user=request.user
        ).order_by('-created_at')[:100]
        serializer = ChatbotSerializer(list(reversed(messages)), many=True)
        return Response(serializer.data)


# ─────────────────────────────────────────────
# Quiz Views
# ─────────────────────────────────────────────

class QuizView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        subject_id = request.query_params.get('subject_id')
        lecture_number = request.query_params.get('lecture_number')

        qs = QuizQuestion.objects.all()
        if subject_id:
            qs = qs.filter(subject_id=subject_id)
        if lecture_number:
            qs = qs.filter(lecture_number=lecture_number)

        questions = [
            {
                'id': q.id,
                'question': q.question_text,
                'options': {'A': q.option_a, 'B': q.option_b, 'C': q.option_c, 'D': q.option_d},
                'correct_answer': q.correct_answer,
            }
            for q in qs
        ]
        return Response({'questions': questions})


class QuizSubmitView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        subject_id = request.data.get('subject_id')
        lecture_number = request.data.get('lecture_number', 1)
        score = request.data.get('score', 0)

        try:
            subject = Subject.objects.get(id=subject_id) if subject_id else None
            quiz_score, created = QuizScore.objects.update_or_create(
                student=request.user,
                subject=subject,
                lecture_number=lecture_number,
                defaults={'score': score}
            )

            # Sync score into StudentPerformance.answer_accuracy_percentage
            try:
                performance, _ = StudentPerformance.objects.get_or_create(user=request.user)
                all_scores = QuizScore.objects.filter(student=request.user)
                if all_scores.exists():
                    from django.db.models import Avg
                    avg = all_scores.aggregate(Avg('score'))['score__avg']
                    performance.answer_accuracy_percentage = round(avg, 2)
                    performance.save()
            except Exception as e:
                logger.warning(f"Could not update performance for user {request.user.id}: {e}")

            # Send quiz result notification
            try:
                Notification.objects.create(
                    user=request.user,
                    title='Quiz Result',
                    message=f'You scored {score}% on the Lecture {lecture_number} quiz.',
                    type='quizResult',
                    lecture_number=lecture_number,
                    subject_name=subject.name if subject else '',
                )
            except Exception as e:
                logger.warning(f"Could not create quiz notification for user {request.user.id}: {e}")

            return Response(
                {'status': 'success', 'score': score, 'lecture_number': lecture_number},
                status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
            )
        except Exception as e:
            logger.error(f"Error submitting quiz for user {request.user.id}: {e}", exc_info=True)
            return Response({'error': 'Could not submit quiz.'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class QuizScoresView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        scores = QuizScore.objects.filter(student=request.user).select_related('subject')
        result = [
            {
                'id': s.id,
                'subject': s.subject.name if s.subject else None,
                'subject_id': s.subject.id if s.subject else None,
                'lecture_number': s.lecture_number,
                'score': s.score,
                'taken_at': s.taken_at,
            }
            for s in scores
        ]
        return Response(result)


class QuizLockStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        subject_id = request.query_params.get('subject_id')
        lecture_number = request.query_params.get('lecture_number', 1)
        lock = QuizLock.objects.filter(
            subject_id=subject_id, lecture_number=lecture_number
        ).first()
        return Response({'is_locked': lock.is_locked if lock else False})


class QuizToggleLockView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not request.user.is_teacher:
            return Response({'error': 'Only teachers can toggle quiz lock.'}, status=status.HTTP_403_FORBIDDEN)

        subject_id = request.data.get('subject_id')
        lecture_number = request.data.get('lecture_number', 1)
        is_locked = request.data.get('is_locked', True)

        try:
            subject = Subject.objects.get(id=subject_id) if subject_id else None
            lock, _ = QuizLock.objects.update_or_create(
                subject_id=subject_id,
                lecture_number=lecture_number,
                defaults={'is_locked': is_locked, 'locked_by': request.user}
            )

            # Notify all enrolled students
            if subject:
                try:
                    students = User.objects.filter(
                        enrollments__subject=subject, is_teacher=False
                    ).distinct()
                    verb = 'started' if is_locked else 'ended'
                    notif_type = 'quiz' if is_locked else 'general'
                    Notification.objects.bulk_create([
                        Notification(
                            user=u,
                            title='Quiz Available' if is_locked else 'Quiz Ended',
                            message=f'The quiz for {subject.name} Lecture {lecture_number} has {verb}.',
                            type=notif_type,
                            lecture_number=lecture_number,
                            subject_name=subject.name,
                        )
                        for u in students
                    ])
                except Exception as e:
                    logger.warning(f"Could not send quiz notifications: {e}")

            return Response({
                'is_locked': lock.is_locked,
                'lecture_number': lecture_number,
                'subject_id': subject_id,
            })
        except Exception as e:
            logger.error(f"Error toggling quiz lock: {e}", exc_info=True)
            return Response({'error': 'Could not toggle quiz lock.'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ─────────────────────────────────────────────
# AI Quiz Generation (called by the AI script)
# ─────────────────────────────────────────────

class GenerateQuizAPIView(APIView):
    """
    POST /api/quizzes/generate/

    Called by the AI script to push generated questions into the database.
    Flutter then reads them via GET /api/quizzes/?subject_id=...&lecture_number=...

    Expected payload:
    {
        "subject_id": 1,          # int (DB id) OR string (subject code)
        "lecture_number": 1,
        "questions": [
            {
                "question": "...",
                "options": ["A text", "B text", "C text", "D text"],
                "answer": "B text"   # must match one of the options exactly
            },
            ...
        ]
    }
    """
    permission_classes = [permissions.AllowAny]

    _LETTER = ['A', 'B', 'C', 'D']

    def post(self, request):
        raw_subject = request.data.get('subject_id')
        lecture_number = request.data.get('lecture_number', 1)
        questions_data = request.data.get('questions', [])

        if not raw_subject:
            return Response({'error': 'subject_id is required'}, status=status.HTTP_400_BAD_REQUEST)
        if not questions_data:
            return Response({'error': 'questions list is required and must not be empty'}, status=status.HTTP_400_BAD_REQUEST)

        # Resolve subject — accept int pk or string code
        subject = None
        try:
            subject = Subject.objects.get(pk=int(raw_subject))
        except (ValueError, TypeError, Subject.DoesNotExist):
            subject = Subject.objects.filter(code=str(raw_subject)).first()

        if subject is None:
            return Response(
                {'error': f'Subject not found: {raw_subject}'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Replace existing questions for this subject + lecture
        QuizQuestion.objects.filter(subject=subject, lecture_number=lecture_number).delete()

        created_count = 0
        errors = []

        for i, item in enumerate(questions_data):
            question_text = item.get('question', '').strip()
            options = item.get('options', [])
            answer_text = item.get('answer', '').strip()

            if not question_text or len(options) != 4 or not answer_text:
                errors.append(f'Question {i + 1}: invalid format (need question, 4 options, answer)')
                continue

            # Find which option letter matches the answer text
            correct_letter = None
            for idx, opt in enumerate(options):
                if str(opt).strip() == answer_text:
                    correct_letter = self._LETTER[idx]
                    break

            if correct_letter is None:
                errors.append(f'Question {i + 1}: answer "{answer_text}" does not match any option')
                continue

            QuizQuestion.objects.create(
                subject=subject,
                lecture_number=lecture_number,
                question_text=strip_tags(question_text),
                option_a=strip_tags(str(options[0])),
                option_b=strip_tags(str(options[1])),
                option_c=strip_tags(str(options[2])),
                option_d=strip_tags(str(options[3])),
                correct_answer=correct_letter,
            )
            created_count += 1

        response_data = {
            'quiz_id': subject.id,
            'subject': subject.name,
            'lecture_number': lecture_number,
            'questions_created': created_count,
        }
        if errors:
            response_data['errors'] = errors

        http_status = status.HTTP_201_CREATED if created_count > 0 else status.HTTP_400_BAD_REQUEST
        return Response(response_data, status=http_status)
