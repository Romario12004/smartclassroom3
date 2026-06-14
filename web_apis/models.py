from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator

# ==================== COURSE & LECTURE ====================

class Course(models.Model):
    name = models.CharField(max_length=200, help_text="e.g., Mathematics, Computer Science")
    code = models.CharField(max_length=50, unique=True, help_text="Unique course identifier, e.g., CS101")
    description = models.TextField(blank=True, help_text="Brief summary of what the course covers")
    instructor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='web_courses')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Lecture(models.Model):
    DAYS = [
        ('Monday', 'Monday'),
        ('Tuesday', 'Tuesday'),
        ('Wednesday', 'Wednesday'),
        ('Thursday', 'Thursday'),
        ('Friday', 'Friday'),
        ('Saturday', 'Saturday'),
        ('Sunday', 'Sunday'),
    ]

    title = models.CharField(max_length=200)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='lectures')
    day = models.CharField(max_length=20, choices=DAYS)
    date = models.DateField(db_index=True)
    time_start = models.TimeField()
    time_end = models.TimeField()
    room = models.CharField(max_length=50)

    # Lecture Evaluation Metrics
    audio_clarity = models.FloatField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Score 0-100 based on audio quality"
    )
    body_language = models.FloatField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Score 0-100 based on instructor engagement"
    )

    # Live lecture status
    is_active = models.BooleanField(default=False, db_index=True)
    started_at = models.DateTimeField(null=True, blank=True)
    last_ai_update = models.DateTimeField(null=True, blank=True)
    ai_update_count = models.IntegerField(default=0)

    def __str__(self):
        return f"{self.title} - {self.date}"


# ==================== STUDENT ====================

class Student(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='web_student_profile'
    )
    student_id = models.CharField(max_length=50, unique=True)
    courses = models.ManyToManyField(Course, related_name='students')

    def __str__(self):
        return self.user.get_full_name() or self.user.username


# ==================== ATTENDANCE (Web Specific) ====================

class WebAttendance(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='attendances')
    student_name = models.CharField(max_length=255, blank=True, null=True)
    lecture = models.ForeignKey(Lecture, on_delete=models.CASCADE, related_name='attendances')
    is_present = models.BooleanField(default=False)
    week_number = models.IntegerField()
    attended_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        # FIX: check self.student_id (the FK id) not self.student (the object)
        # For new objects before first save, student may already be set as an object
        if not self.student_name:
            try:
                self.student_name = self.student.user.get_full_name() or self.student.user.username
            except Exception:
                pass
        super().save(*args, **kwargs)

    class Meta:
        unique_together = ['student', 'lecture']


# ==================== ATTENTION RECORD ====================

class AttentionRecord(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='attention_records')
    student_name = models.CharField(max_length=255, blank=True, null=True)
    lecture = models.ForeignKey(Lecture, on_delete=models.CASCADE, related_name='attention_records')
    attention_rate = models.FloatField(validators=[MinValueValidator(0), MaxValueValidator(100)])
    recorded_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        # FIX: check self.student (the related object), not self.student_id (PK int)
        if not self.student_name:
            try:
                self.student_name = self.student.user.get_full_name() or self.student.user.username
            except Exception:
                pass
        super().save(*args, **kwargs)

    class Meta:
        unique_together = ['student', 'lecture']


# ==================== STUDENT LECTURE STATUS (Attentive/Writing/Distracted) ====================

class StudentLectureStatus(models.Model):
    STATUS_CHOICES = [
        ('attentive', 'Attentive'),
        ('writing', 'Writing'),
        ('distracted', 'Distracted'),
        ('talking', 'Talking'),
        ('sleeping', 'Sleeping'),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='lecture_statuses')
    student_name = models.CharField(max_length=255, blank=True, null=True)
    lecture = models.ForeignKey(Lecture, on_delete=models.CASCADE, related_name='student_statuses')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='attentive')
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['student', 'lecture']

    def save(self, *args, **kwargs):
        # FIX: check self.student (the related object) not self.student_id (PK int)
        if not self.student_name:
            try:
                self.student_name = self.student.user.get_full_name() or self.student.user.username
            except Exception:
                pass
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student} - {self.lecture.title}: {self.status}"


# ==================== STUDENT QUESTIONS (During Lecture) ====================

class StudentQuestion(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='questions')
    student_name = models.CharField(max_length=255, blank=True, null=True)
    lecture = models.ForeignKey(Lecture, on_delete=models.CASCADE, related_name='questions')
    question_text = models.TextField()
    is_anonymous = models.BooleanField(default=True)
    asked_at = models.DateTimeField(auto_now_add=True)
    is_answered = models.BooleanField(default=False)
    answer = models.TextField(blank=True)

    def save(self, *args, **kwargs):
        # FIX: check self.student (the related object) not self.student_id (PK int)
        if not self.student_name:
            try:
                self.student_name = self.student.user.get_full_name() or self.student.user.username
            except Exception:
                pass
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Q: {self.question_text[:50]}..."


# ==================== CHATBOT SLIDES ====================

class ChatbotSlide(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('uploaded', 'Uploaded'),
        ('failed', 'Failed'),
    ]

    lecture = models.ForeignKey(Lecture, on_delete=models.CASCADE, related_name='slides')
    file_name = models.CharField(max_length=255)
    file = models.FileField(upload_to='slides/')
    uploaded_date = models.DateField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    upload_progress = models.IntegerField(default=0)
    error_message = models.TextField(blank=True)

    def __str__(self):
        return self.file_name


# ==================== CHATBOT QUESTIONS (Asked by students to chatbot) ====================

class ChatbotQuestion(models.Model):
    question_text = models.TextField(help_text="The exact question asked by the student")
    lecture = models.ForeignKey(Lecture, on_delete=models.CASCADE, related_name='chatbot_questions')
    answer = models.TextField(blank=True, help_text="AI or instructor-provided response")
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def student_count(self):
        return self.asked_by_students.count()

    def __str__(self):
        return self.question_text[:50]


class ChatbotQuestionInteraction(models.Model):
    """Records which students asked which chatbot questions"""
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='chatbot_interactions')
    student_name = models.CharField(max_length=255, blank=True, null=True)
    question = models.ForeignKey(ChatbotQuestion, on_delete=models.CASCADE, related_name='asked_by_students')
    is_correct = models.BooleanField(default=False)
    asked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['student', 'question']

    def save(self, *args, **kwargs):
        # FIX: check self.student (the related object) not self.student_id (PK int)
        if not self.student_name:
            try:
                self.student_name = self.student.user.get_full_name() or self.student.user.username
            except Exception:
                pass
        super().save(*args, **kwargs)


# ==================== CHATBOT CONVERSATION (General) ====================

class ChatbotConversation(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='chatbot_conversations')
    student_name = models.CharField(max_length=255, blank=True, null=True)
    lecture = models.ForeignKey(Lecture, on_delete=models.CASCADE, related_name='chatbot_conversations')
    question = models.TextField()
    answer = models.TextField()
    is_correct = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        # FIX: check self.student (the related object) not self.student_id (PK int)
        if not self.student_name:
            try:
                self.student_name = self.student.user.get_full_name() or self.student.user.username
            except Exception:
                pass
        super().save(*args, **kwargs)


# ==================== STUDENT PERFORMANCE (Web Specific) ====================

class WebStudentPerformance(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='performances')
    student_name = models.CharField(max_length=255, blank=True, null=True)
    lecture = models.ForeignKey(Lecture, on_delete=models.CASCADE, related_name='performances')
    comprehension_score = models.FloatField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    engagement_score = models.FloatField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )

    class Meta:
        unique_together = ['student', 'lecture']

    def save(self, *args, **kwargs):
        # FIX: check self.student (the related object) not self.student_id (PK int)
        if not self.student_name:
            try:
                self.student_name = self.student.user.get_full_name() or self.student.user.username
            except Exception:
                pass
        super().save(*args, **kwargs)


# ==================== LECTURE EVALUATION DETAILS ====================

class LectureEvaluationDetail(models.Model):
    lecture = models.ForeignKey(Lecture, on_delete=models.CASCADE, related_name='evaluation_details')
    evaluator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    audio_clarity = models.FloatField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    body_language = models.FloatField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    engagement_score = models.FloatField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    notes = models.TextField(blank=True)
    evaluated_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Evaluation for {self.lecture.title} - {self.evaluated_at.date()}"


# ==================== SENSOR DATA (ESP32) ====================

class SensorReading(models.Model):
    """Store sensor readings from ESP32"""
    temperature = models.FloatField(help_text="Temperature in Celsius")
    light = models.IntegerField(help_text="Light value (0-4095)")
    sound = models.IntegerField(help_text="Sound value (0-4095)")
    flame = models.IntegerField(help_text="Flame value (0-4095)")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.created_at} - {self.temperature}°C"


class DistractionEvent(models.Model):
    """Log distraction events"""
    start_time = models.DateTimeField(auto_now_add=True)
    end_time = models.DateTimeField(null=True, blank=True)
    duration_seconds = models.IntegerField(null=True, blank=True)

    def __str__(self):
        return f"Distraction at {self.start_time}"


class CommandLog(models.Model):
    """Log commands sent to ESP32"""
    COMMAND_CHOICES = [
        ('D', 'Activate Distraction Mode'),
        ('N', 'Deactivate Distraction Mode'),
    ]
    command = models.CharField(max_length=1, choices=COMMAND_CHOICES)
    sent_at = models.DateTimeField(auto_now_add=True)
    executed = models.BooleanField(default=False)

    def __str__(self):
        return f"Command {self.get_command_display()} at {self.sent_at}"


class SensorThreshold(models.Model):
    """Store sensor warning, critical, and boundary thresholds"""
    sensor_name = models.CharField(
        max_length=50,
        unique=True,
        help_text="e.g. temperature, light, sound, flame"
    )
    low_value = models.FloatField(null=True, blank=True, help_text="Lower boundary threshold")
    high_value = models.FloatField(null=True, blank=True, help_text="Upper boundary threshold")
    critical_value = models.FloatField(null=True, blank=True, help_text="Critical boundary threshold")

    def __str__(self):
        return f"{self.sensor_name.capitalize()} Thresholds"


# ==================== DOCTOR PERFORMANCE (AI Charisma Analyzer) ====================

class DoctorPerformanceRecord(models.Model):
    STATUS_CHOICES = [
        ('highly_active', 'Highly Active'),
        ('good_presence', 'Good Presence'),
        ('low_energy', 'Low Energy'),
    ]

    lecture = models.ForeignKey(
        Lecture, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='doctor_performance_records'
    )
    motion_score = models.FloatField(
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Body language motion score 0-100"
    )
    vocal_energy = models.FloatField(
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Vocal/audio energy score 0-100"
    )
    charisma_score = models.FloatField(
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Combined charisma score 0-100"
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='low_energy')
    recorded_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-recorded_at']

    def __str__(self):
        return f"Doctor Performance {self.charisma_score}% at {self.recorded_at}"