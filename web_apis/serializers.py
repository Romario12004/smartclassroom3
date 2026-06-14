from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import (
    Course, Lecture, Student, WebAttendance, AttentionRecord,
    StudentLectureStatus, StudentQuestion, ChatbotSlide,
    ChatbotQuestion, ChatbotQuestionInteraction, ChatbotConversation,
    WebStudentPerformance, LectureEvaluationDetail,
    SensorReading, DistractionEvent, CommandLog, DoctorPerformanceRecord
)

User = get_user_model()

# ==================== USER ====================

class WebUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']


# ==================== COURSE & LECTURE ====================

class CourseSerializer(serializers.ModelSerializer):
    instructor_name = serializers.ReadOnlyField(source='instructor.username', help_text="Full name or username of the course instructor")
    
    class Meta:
        model = Course
        fields = '__all__'
        extra_kwargs = {
            'name': {'help_text': 'Example: Artificial Intelligence'},
            'code': {'help_text': 'Example: CS301'},
            'description': {'help_text': 'Brief overview of the course content'}
        }


class LectureSerializer(serializers.ModelSerializer):
    course_name = serializers.ReadOnlyField(source='course.name', help_text="Name of the course this lecture belongs to")
    
    class Meta:
        model = Lecture
        fields = '__all__'
        extra_kwargs = {
            'title': {'help_text': 'Example: Intro to Neural Networks'},
            'date': {'help_text': 'The scheduled date for the lecture'},
            'room': {'help_text': 'Location or virtual room ID'}
        }


# ==================== STUDENT ====================

class StudentSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField(help_text="Full name of the student")
    email = serializers.ReadOnlyField(source='user.email', help_text="Student's registered email address")
    
    class Meta:
        model = Student
        fields = ['id', 'student_id', 'name', 'email', 'courses']
        extra_kwargs = {
            'student_id': {'help_text': 'Unique university ID, e.g., 20230045'}
        }
    
    def get_name(self, obj):
        return obj.user.get_full_name() or obj.user.username


# ==================== ATTENDANCE ====================

class WebAttendanceSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    lecture_title = serializers.ReadOnlyField(source='lecture.title')
    
    class Meta:
        model = WebAttendance
        fields = '__all__'

    def get_student_name(self, obj):
        if obj.student_name:
            return obj.student_name
        return obj.student.user.get_full_name() or obj.student.user.username


# ==================== ATTENTION RECORD ====================

class AttentionRecordSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    lecture_title = serializers.ReadOnlyField(source='lecture.title')

    class Meta:
        model = AttentionRecord
        fields = '__all__'

    def get_student_name(self, obj):
        if obj.student_name:
            return obj.student_name
        return obj.student.user.get_full_name() or obj.student.user.username


# ==================== STUDENT LECTURE STATUS ====================

class StudentLectureStatusSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    lecture_title = serializers.ReadOnlyField(source='lecture.title')
    status_display = serializers.SerializerMethodField()
    
    class Meta:
        model = StudentLectureStatus
        fields = '__all__'
    
    def get_student_name(self, obj):
        if obj.student_name:
            return obj.student_name
        return obj.student.user.get_full_name() or obj.student.user.username

    def get_status_display(self, obj):
        return dict(StudentLectureStatus.STATUS_CHOICES).get(obj.status, obj.status)


# ==================== STUDENT QUESTIONS ====================

class StudentQuestionSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    lecture_title = serializers.ReadOnlyField(source='lecture.title')
    formatted_time = serializers.SerializerMethodField()
    
    class Meta:
        model = StudentQuestion
        fields = [
            'id', 'student_name', 'question_text', 'is_anonymous',
            'asked_at', 'formatted_time', 'is_answered', 'answer',
            'student', 'lecture', 'lecture_title'
        ]
        read_only_fields = ['asked_at']
    
    def get_student_name(self, obj):
        # Always show the real student name on the web dashboard
        return obj.student.user.get_full_name() or obj.student.user.username
    
    def get_formatted_time(self, obj):
        """Returns a clean HH:MM time string (e.g. '23:01') safe for display."""
        if obj.asked_at:
            return obj.asked_at.strftime('%H:%M')
        return 'N/A'


# ==================== CHATBOT SLIDES ====================

class ChatbotSlideSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatbotSlide
        fields = '__all__'


# ==================== CHATBOT QUESTIONS ====================

class ChatbotQuestionSerializer(serializers.ModelSerializer):
    # Use SerializerMethodField so it works with both annotated querysets and plain instances
    student_count = serializers.SerializerMethodField(help_text="Number of unique students who asked this question")
    lecture_title = serializers.ReadOnlyField(source='lecture.title', help_text="Title of the lecture associated with this question")
    
    class Meta:
        model = ChatbotQuestion
        fields = ['id', 'question_text', 'answer', 'lecture', 'lecture_title', 'student_count', 'created_at']
        extra_kwargs = {
            'question_text': {'help_text': 'Example: What is the learning rate?'},
            'answer': {'help_text': 'AI-generated or instructor-verified answer'}
        }
    
    def get_student_count(self, obj):
        # Check for the renamed annotation (avoids conflict with the model @property)
        if hasattr(obj, 'student_count_annotated'):
            return obj.student_count_annotated
        # Fallback: use the model @property which counts via the related manager
        return obj.asked_by_students.count()


class ChatbotQuestionInteractionSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    question_text = serializers.ReadOnlyField(source='question.question_text')
    
    class Meta:
        model = ChatbotQuestionInteraction
        fields = '__all__'

    def get_student_name(self, obj):
        if obj.student_name:
            return obj.student_name
        return obj.student.user.get_full_name() or obj.student.user.username


# ==================== CHATBOT CONVERSATION ====================

class ChatbotConversationSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    
    class Meta:
        model = ChatbotConversation
        fields = '__all__'

    def get_student_name(self, obj):
        if obj.student_name:
            return obj.student_name
        return obj.student.user.get_full_name() or obj.student.user.username


# ==================== STUDENT PERFORMANCE ====================

class WebStudentPerformanceSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    lecture_title = serializers.ReadOnlyField(source='lecture.title')
    
    class Meta:
        model = WebStudentPerformance
        fields = '__all__'

    def get_student_name(self, obj):
        if obj.student_name:
            return obj.student_name
        return obj.student.user.get_full_name() or obj.student.user.username


# ==================== LECTURE EVALUATION DETAILS ====================

class LectureEvaluationDetailSerializer(serializers.ModelSerializer):
    lecture_title = serializers.ReadOnlyField(source='lecture.title')
    evaluator_name = serializers.ReadOnlyField(source='evaluator.username')
    
    class Meta:
        model = LectureEvaluationDetail
        fields = '__all__'


# ==================== DASHBOARD AGGREGATORS ====================

class StudentPerformanceSummarySerializer(serializers.Serializer):
    name = serializers.CharField()
    attendance_count = serializers.IntegerField()
    attention_score = serializers.FloatField()
    chatbot_correct_answers = serializers.FloatField()


class LecturePerformanceSerializer(serializers.Serializer):
    lecture_title = serializers.CharField()
    date = serializers.DateField()
    audio_clarity = serializers.FloatField()
    body_language = serializers.FloatField()


class WeeklyAttendanceSerializer(serializers.Serializer):
    week = serializers.IntegerField()
    present = serializers.BooleanField()


class WeeklyAttentionSerializer(serializers.Serializer):
    week = serializers.IntegerField()
    attention_rate = serializers.FloatField()


# ==================== SENSOR DATA SERIALIZERS ====================

class SensorReadingSerializer(serializers.ModelSerializer):
    flame_detected = serializers.SerializerMethodField()

    class Meta:
        model = SensorReading
        fields = ['id', 'temperature', 'light', 'sound', 'flame', 'flame_detected', 'created_at']

    def get_flame_detected(self, obj):
        # ESP32 LDR analog: low value means flame near sensor (threshold 1000)
        return obj.flame < 1000

class DistractionEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = DistractionEvent
        fields = ['id', 'start_time', 'end_time', 'duration_seconds']

class CommandLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommandLog
        fields = ['id', 'command', 'sent_at', 'executed']


# ==================== DOCTOR PERFORMANCE ====================

class DoctorPerformanceRecordSerializer(serializers.ModelSerializer):
    lecture_title = serializers.ReadOnlyField(source='lecture.title')
    status_display = serializers.ReadOnlyField(source='get_status_display')

    class Meta:
        model = DoctorPerformanceRecord
        fields = [
            'id', 'lecture', 'lecture_title',
            'motion_score', 'vocal_energy', 'charisma_score',
            'status', 'status_display', 'recorded_at',
        ]