from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone

class User(AbstractUser):
    email = models.EmailField(unique=True)
    is_verified = models.BooleanField(default=False)
    is_teacher = models.BooleanField(default=False)
    verification_date = models.DateTimeField(null=True, blank=True)
    reset_code = models.CharField(max_length=6, null=True, blank=True)
    reset_code_expires_at = models.DateTimeField(null=True, blank=True)
    student_id = models.CharField(max_length=20, unique=True, null=True, blank=True)
    profile_image = models.ImageField(upload_to='profile_images/', null=True, blank=True)
    
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    def __str__(self):
        return self.email

class Subject(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20, unique=True, null=True, blank=True)
    teacher = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'is_teacher': True}, related_name='taught_subjects', null=True, blank=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, default='calculate_outlined', blank=True)
    background_color = models.CharField(max_length=20, default='#F5F5F5', blank=True)
    icon_color = models.CharField(max_length=20, default='#1C2632', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.code})" if self.code else self.name

class Enrollment(models.Model):
    student = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'is_teacher': False}, related_name='enrollments')
    student_name = models.CharField(max_length=255, blank=True, null=True)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='enrolled_students')
    enrolled_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.student_name and self.student_id:
            try:
                self.student_name = self.student.get_full_name() or self.student.username
            except Exception:
                pass
        super().save(*args, **kwargs)

    class Meta:
        unique_together = ('student', 'subject')

    def __str__(self):
        return f"{self.student.email} enrolled in {self.subject.name}"

class Material(models.Model):
    SOURCE_TYPES = (
        ('upload', 'Upload'),
        ('lecture', 'Lecture'),
    )

    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='materials', null=True, blank=True)
    teacher = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'is_teacher': True})
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default='')
    pdf_file = models.FileField(upload_to='materials/pdfs/', blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    source_type = models.CharField(max_length=20, choices=SOURCE_TYPES, default='upload')
    web_lecture_id = models.IntegerField(null=True, blank=True, unique=True)

    def __str__(self):
        return self.title

class VerificationSession(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    student_name = models.CharField(max_length=255, blank=True, null=True)
    start_time = models.DateTimeField(auto_now_add=True)
    is_completed = models.BooleanField(default=False)
    
    step1_completed = models.BooleanField(default=False) # Front
    step2_completed = models.BooleanField(default=False) # Right
    step3_completed = models.BooleanField(default=False) # Left
    
    # Store captured images
    front_image = models.ImageField(upload_to='verification_images/front/', null=True, blank=True)
    right_image = models.ImageField(upload_to='verification_images/right/', null=True, blank=True)
    left_image = models.ImageField(upload_to='verification_images/left/', null=True, blank=True)
    
    completed_at = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.student_name and self.user_id:
            try:
                self.student_name = self.user.get_full_name() or self.user.username
            except Exception:
                pass
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Session for {self.user.email} at {self.start_time}"

class Attendance(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, db_index=True)
    student_name = models.CharField(max_length=255, blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    status = models.CharField(max_length=20, default='Present')
    verification_session = models.ForeignKey(VerificationSession, on_delete=models.SET_NULL, null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.student_name and self.user_id:
            try:
                self.student_name = self.user.get_full_name() or self.user.username
            except Exception:
                pass
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.email} - {self.timestamp}"

class ChatMessage(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, db_index=True)
    student_name = models.CharField(max_length=255, blank=True, null=True)
    message = models.TextField()
    response = models.TextField()
    subject = models.CharField(max_length=100, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def save(self, *args, **kwargs):
        if not self.student_name and self.user_id:
            try:
                self.student_name = self.user.get_full_name() or self.user.username
            except Exception:
                pass
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.username}: {self.message[:20]}"

class StudentPerformance(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='performance')
    student_name = models.CharField(max_length=255, blank=True, null=True)
    attendance_percentage = models.FloatField(default=0.0)
    focus_level_percentage = models.FloatField(default=0.0)
    answer_accuracy_percentage = models.FloatField(default=0.0)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.student_name and self.user_id:
            try:
                self.student_name = self.user.get_full_name() or self.user.username
            except Exception:
                pass
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Performance for {self.user.email} stats: {self.attendance_percentage}% attn, {self.focus_level_percentage}% focus, {self.answer_accuracy_percentage}% accuracy"

class QuizScore(models.Model):
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='quiz_scores')
    student_name = models.CharField(max_length=255, blank=True, null=True)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='quiz_scores', null=True, blank=True)
    lecture_number = models.IntegerField() # 1, 2, 3, 4, 5
    score = models.FloatField() # e.g. 85.0 (0-100 scale)
    taken_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.student_name and self.student_id:
            try:
                self.student_name = self.student.get_full_name() or self.student.username
            except Exception:
                pass
        super().save(*args, **kwargs)

    class Meta:
        unique_together = ('student', 'subject', 'lecture_number')
        ordering = ['lecture_number']

    def __str__(self):
        return f"{self.student.email} - {self.subject.name} - L{self.lecture_number}: {self.score}"

class QuizQuestion(models.Model):
    ANSWER_CHOICES = [('A', 'A'), ('B', 'B'), ('C', 'C'), ('D', 'D')]

    subject = models.ForeignKey(
        'Subject', on_delete=models.CASCADE,
        related_name='quiz_questions', null=True, blank=True
    )
    lecture_number = models.IntegerField(default=1)
    question_text = models.TextField()
    option_a = models.CharField(max_length=500)
    option_b = models.CharField(max_length=500)
    option_c = models.CharField(max_length=500)
    option_d = models.CharField(max_length=500)
    correct_answer = models.CharField(max_length=1, choices=ANSWER_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return self.question_text[:60]


class QuizLock(models.Model):
    subject = models.ForeignKey(
        'Subject', on_delete=models.CASCADE,
        related_name='quiz_locks', null=True, blank=True
    )
    lecture_number = models.IntegerField(default=1)
    is_locked = models.BooleanField(default=False)
    locked_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('subject', 'lecture_number')

    def __str__(self):
        status = 'Locked' if self.is_locked else 'Unlocked'
        return f"{self.subject} L{self.lecture_number} [{status}]"


class Notification(models.Model):
    NOTIFICATION_TYPES = (
        ('quiz', 'Quiz'),
        ('quizResult', 'Quiz Result'),
        ('lecture', 'Lecture'),
        ('general', 'General'),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications', db_index=True)
    student_name = models.CharField(max_length=255, blank=True, null=True)
    title = models.CharField(max_length=255)
    message = models.TextField()
    type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES, default='general')
    is_read = models.BooleanField(default=False, db_index=True)
    subject_name = models.CharField(max_length=100, null=True, blank=True)
    lecture_number = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.student_name and self.user_id:
            try:
                self.student_name = self.user.get_full_name() or self.user.username
            except Exception:
                pass
        super().save(*args, **kwargs)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            # Compound index for the most common query: unread notifications per user
            models.Index(fields=['user', 'is_read'], name='notif_user_read_idx'),
        ]

    def __str__(self):
        return f"{self.user.email} - {self.title}"
