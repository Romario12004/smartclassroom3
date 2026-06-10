from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Subject, Enrollment, User

@receiver(post_save, sender=Subject)
def sync_subject_to_course(sender, instance, created, **kwargs):
    """Sync Subject in accounts to Course in web_apis."""
    from web_apis.models import Course
    
    # Try to find existing course by code or name
    course = Course.objects.filter(code=instance.code).first() if instance.code else None
    if not course:
        course = Course.objects.filter(name=instance.name).first()
        
    if not course:
        # Create new course if it doesn't exist
        if instance.teacher:
            Course.objects.create(
                name=instance.name,
                code=instance.code or f"SUB_{instance.id}",
                description=instance.description,
                instructor=instance.teacher
            )
    else:
        # Update existing course
        course.name = instance.name
        course.code = instance.code or course.code
        course.description = instance.description
        if instance.teacher:
            course.instructor = instance.teacher
        course.save()

@receiver(post_save, sender=Enrollment)
def sync_enrollment_to_web_student(sender, instance, created, **kwargs):
    """Sync Enrollment in accounts to Student courses in web_apis."""
    from web_apis.models import Student, Course
    
    student_user = instance.student
    subject = instance.subject
    
    # Ensure Web Student profile exists
    student_profile, _ = Student.objects.get_or_create(
        user=student_user,
        defaults={'student_id': student_user.student_id or f"STU_{student_user.id}"}
    )
    
    # Ensure Course exists
    course = Course.objects.filter(code=subject.code).first() if subject.code else None
    if not course:
        course = Course.objects.filter(name=subject.name).first()
        
    if course:
        # Add course to student
        student_profile.courses.add(course)

@receiver(post_save, sender=User)
def create_web_student_profile(sender, instance, created, **kwargs):
    """Create web_apis.Student profile when a student user is created."""
    if created and not instance.is_teacher and not instance.is_staff:
        from web_apis.models import Student
        Student.objects.get_or_create(
            user=instance,
            defaults={'student_id': instance.student_id or f"STU_{instance.id}"}
        )
