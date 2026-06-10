import os
import django
import sys

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart_classroom.settings')
django.setup()

from accounts.models import User

def setup_profiles():
    # Update all existing students with a unique student_id if they don't have one
    students = User.objects.filter(is_teacher=False).order_by('id')
    for i, student in enumerate(students):
        if not student.student_id:
            # Try to find a unique ID
            new_id = f"2021{i+1:04d}"
            while User.objects.filter(student_id=new_id).exclude(id=student.id).exists():
                i += 1
                new_id = f"2021{i+1:04d}"
            student.student_id = new_id
            student.save()
            print(f"Updated {student.email} with ID {student.student_id}")
        else:
            print(f"Skipping {student.email}, already has ID {student.student_id}")

    # Ensure a test student exists for demonstration
    test_email = "student@example.com"
    if not User.objects.filter(email=test_email).exists():
        # Find next available ID
        last_id_user = User.objects.all().order_by('-student_id').first()
        if last_id_user and last_id_user.student_id and last_id_user.student_id.isdigit():
            next_id = str(int(last_id_user.student_id) + 1)
        else:
            next_id = "20219999"
        
        User.objects.create_user(
            email=test_email,
            username="Student Name",
            password="password123",
            is_teacher=False,
            student_id=next_id
        )
        print(f"Created {test_email} with ID {next_id}")
    else:
        print(f"{test_email} already exists")

if __name__ == "__main__":
    setup_profiles()
