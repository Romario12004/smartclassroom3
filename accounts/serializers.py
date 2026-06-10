from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import User, Subject, Enrollment, Material, VerificationSession, Attendance, ChatMessage, StudentPerformance, QuizScore, Notification

class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Explicitly declare fields for both username and email to prevent key filtering
        self.fields['username'] = serializers.CharField(write_only=True, required=False)
        self.fields['email'] = serializers.CharField(write_only=True, required=False)

    def validate(self, attrs):
        email = attrs.get('email')
        username = attrs.get('username') or attrs.get(self.username_field)
        password = attrs.get('password')
        
        identifier = email or username
        if not identifier:
            raise serializers.ValidationError("An email or username is required to log in.")
            
        from django.db.models import Q
        try:
            user = User.objects.get(Q(email__iexact=identifier) | Q(username__iexact=identifier))
        except User.DoesNotExist:
            raise serializers.ValidationError("No active account found with the given credentials")
            
        if not user.check_password(password):
            raise serializers.ValidationError("Incorrect password")
            
        if not user.is_active:
            raise serializers.ValidationError("This account is inactive")
            
        self.user = user
        attrs[self.username_field] = user.email
        
        refresh = self.get_token(user)
        
        data = {
            'refresh': str(refresh),
            'access': str(refresh.access_token),
            'user_id': user.id,
            'email': user.email,
        }
        
        from django.contrib.auth.models import update_last_login
        update_last_login(None, user)
        
        return data


class UserSerializer(serializers.ModelSerializer):
    profile_image_url = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'full_name', 'is_verified', 'is_teacher', 'verification_date', 'student_id', 'profile_image', 'profile_image_url']

    def get_profile_image_url(self, obj):
        request = self.context.get('request')
        if obj.profile_image and request:
            return request.build_absolute_uri(obj.profile_image.url)
        return None

    def get_full_name(self, obj):
        return obj.get_full_name() or obj.username

class StudentPerformanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = StudentPerformance
        fields = ['attendance_percentage', 'focus_level_percentage', 'answer_accuracy_percentage', 'updated_at']

class MaterialSerializer(serializers.ModelSerializer):
    pdf_url = serializers.SerializerMethodField()
    subject = serializers.PrimaryKeyRelatedField(queryset=Subject.objects.all(), required=False)

    class Meta:
        model = Material
        fields = ['id', 'subject', 'title', 'description', 'pdf_file', 'pdf_url', 'uploaded_at', 'source_type', 'web_lecture_id']

    def get_pdf_url(self, obj):
        request = self.context.get('request')
        if obj.pdf_file and request:
            return request.build_absolute_uri(obj.pdf_file.url)
        return None

class SubjectSerializer(serializers.ModelSerializer):
    teacher = UserSerializer(read_only=True)
    teacher_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(is_teacher=True),
        source='teacher',
        write_only=True,
        required=False,
        allow_null=True
    )
    lecturer = serializers.SerializerMethodField()
    teacher_name = serializers.SerializerMethodField()
    teacher_image = serializers.SerializerMethodField()
    materials = MaterialSerializer(many=True, read_only=True)

    class Meta:
        model = Subject
        fields = [
            'id', 'name', 'code', 'icon', 'background_color', 'icon_color', 
            'teacher', 'teacher_id', 'teacher_name', 'teacher_image',
            'description', 'created_at', 'lecturer', 'materials'
        ]

    def get_lecturer(self, obj):
        if obj.teacher:
            return obj.teacher.username
        return "Unknown"

    def get_teacher_name(self, obj):
        if obj.teacher:
            return obj.teacher.get_full_name() or obj.teacher.username
        return "Unknown"

    def get_teacher_image(self, obj):
        request = self.context.get('request')
        if obj.teacher and obj.teacher.profile_image and request:
            return request.build_absolute_uri(obj.teacher.profile_image.url)
        return None

class EnrollmentSerializer(serializers.ModelSerializer):
    student = UserSerializer(read_only=True)
    student_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(is_teacher=False),
        source='student',
        write_only=True
    )
    subject = SubjectSerializer(read_only=True)
    subject_id = serializers.PrimaryKeyRelatedField(
        queryset=Subject.objects.all(),
        source='subject',
        write_only=True
    )

    class Meta:
        model = Enrollment
        fields = ['id', 'student', 'student_id', 'subject', 'subject_id', 'enrolled_at']

class VerificationSessionSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()
    
    class Meta:
        model = VerificationSession
        fields = '__all__'

    def get_user_name(self, obj):
        return obj.user.get_full_name() or obj.user.username

class AttendanceSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    user_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        source='user',
        write_only=True
    )
    verification_session = VerificationSessionSerializer(read_only=True)

    class Meta:
        model = Attendance
        fields = ['id', 'user', 'user_id', 'timestamp', 'status', 'verification_session']

class ChatbotSerializer(serializers.ModelSerializer):
    sender = serializers.ReadOnlyField(default='bot')
    status = serializers.ReadOnlyField(default='success')
    suggestions = serializers.SerializerMethodField()
    user_name = serializers.SerializerMethodField()

    class Meta:
        model = ChatMessage
        fields = ['id', 'user', 'user_name', 'status', 'message', 'response', 'subject', 'sender', 'suggestions', 'created_at']
        extra_kwargs = {
            'response': {'read_only': True},
        }

    def get_suggestions(self, obj):
        return ["Explain more", "Give an example"]

    def get_user_name(self, obj):
        return obj.user.get_full_name() or obj.user.username

class QuizScoreSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuizScore
        fields = ['lecture_number', 'score']

class FullProfileSerializer(serializers.Serializer):
    attendance_rate = serializers.FloatField()
    focus_average = serializers.FloatField()
    quiz_scores = serializers.SerializerMethodField()

    def get_quiz_scores(self, obj):
        user = self.context.get('user')

        # FIX: Single query for all subjects + single query for all scores
        # instead of one DB hit per subject inside a loop (was N+1 problem)
        subjects = list(Subject.objects.filter(enrolled_students__student=user))
        if not subjects:
            return []

        # Fetch ALL quiz scores for this user across all their subjects in one query
        all_scores = QuizScore.objects.filter(
            student=user,
            subject__in=subjects
        ).select_related('subject')

        # Group scores by subject_id in Python — no extra DB calls
        scores_by_subject = {}
        for score in all_scores:
            scores_by_subject.setdefault(score.subject_id, {})[score.lecture_number] = score.score

        result = []
        for subject in subjects:
            score_map = scores_by_subject.get(subject.id, {})

            # Ensure a consistent map for lectures 1–5 as expected by Flutter
            formatted_scores = {}
            total_score = 0
            count = 0
            for i in range(1, 6):
                val = score_map.get(i)
                formatted_scores[str(i)] = val
                if val is not None:
                    total_score += val
                    count += 1

            avg = (total_score / count) if count > 0 else 0

            result.append({
                "subject": subject.name,
                "average": round(avg, 2),
                "scores": formatted_scores
            })
        return result

class NotificationSerializer(serializers.ModelSerializer):
    time_ago = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ['id', 'title', 'message', 'type', 'is_read', 'subject_name', 'lecture_number', 'created_at', 'time_ago']

    def get_time_ago(self, obj):
        from django.utils import timezone
        now = timezone.now()
        diff = now - obj.created_at
        
        if diff.days > 365:
            return f"{diff.days // 365}y ago"
        if diff.days > 30:
            return f"{diff.days // 30}mo ago"
        if diff.days > 0:
            return f"{diff.days}d ago"
        if diff.seconds > 3600:
            return f"{diff.seconds // 3600}h ago"
        if diff.seconds > 60:
            return f"{diff.seconds // 60}m ago"
        return "Just now"
