import os
import django
import random

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart_classroom.settings')
django.setup()

from accounts.models import User, Subject, QuizScore

def populate_quiz_data():
    # Get or create a test student
    student, _ = User.objects.get_or_create(
        email='student@example.com',
        defaults={'username': 'test_student', 'is_teacher': False}
    )
    student.set_password('12345678')
    student.save()

    subjects = Subject.objects.all()
    if not subjects.exists():
        print("No subjects found. Please create some subjects first.")
        return

    for subject in subjects:
        for i in range(1, 6):
            QuizScore.objects.update_or_create(
                student=student,
                subject=subject,
                lecture_number=i,
                defaults={'score': round(random.uniform(40, 100), 1)}
            )
    
    print(f"Successfully populated quiz data for {student.email}")

if __name__ == '__main__':
    populate_quiz_data()
