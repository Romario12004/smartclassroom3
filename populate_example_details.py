import os
import django
import random
from datetime import datetime, timedelta

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart_classroom.settings')
django.setup()

from django.contrib.auth import get_user_model
from web_apis.models import Course, Lecture, Student, WebAttendance, AttentionRecord, ChatbotQuestion, ChatbotQuestionInteraction

User = get_user_model()

def populate_examples():
    # 1. Create Instructor
    instructor, _ = User.objects.get_or_create(
        username='instructor1',
        email='instructor1@example.com',
        defaults={'first_name': 'Dr. Alice', 'last_name': 'Johnson', 'is_staff': True}
    )
    instructor.set_password('12345678')
    instructor.save()

    # 2. Create Course
    course, _ = Course.objects.get_or_create(
        code='CS101',
        defaults={'name': 'Introduction to Computer Science', 'instructor': instructor, 'description': 'Learn the basics of CS.'}
    )

    # 3. Create Students
    student_data = [
        ('nada', 'Nada Mohamed', '2023001'),
        ('ahmed', 'Ahmed Ali', '2023002'),
        ('sara', 'Sara Smith', '2023003'),
    ]
    
    students = []
    for username, name, sid in student_data:
        user, _ = User.objects.get_or_create(
            username=username,
            email=f'{username}@example.com',
            defaults={'first_name': name.split()[0], 'last_name': name.split()[1]}
        )
        user.set_password('12345678')
        user.save()
        
        student, created = Student.objects.get_or_create(
            user=user,
            defaults={'student_id': sid}
        )
        if not created and student.student_id != sid:
            student.student_id = sid
            student.save()
        
        student.courses.add(course)
        students.append(student)

    # 4. Create Lectures
    for i in range(1, 6):
        lecture_date = datetime.now().date() - timedelta(days=(5-i)*7)
        lecture, _ = Lecture.objects.get_or_create(
            course=course,
            title=f'Lecture {i}: Topic {i}',
            defaults={
                'date': lecture_date,
                'day': lecture_date.strftime('%A'),
                'time_start': '10:00:00',
                'time_end': '12:00:00',
                'room': 'Hall A',
                'audio_clarity': random.randint(80, 95),
                'body_language': random.randint(75, 90)
            }
        )

        # 5. Create Attendance & Attention for each student
        for student in students:
            is_present = random.choice([True, True, False])
            WebAttendance.objects.get_or_create(
                student=student,
                lecture=lecture,
                defaults={'is_present': is_present, 'week_number': i}
            )
            
            if is_present:
                AttentionRecord.objects.get_or_create(
                    student=student,
                    lecture=lecture,
                    defaults={'attention_rate': random.randint(60, 100)}
                )

    # 6. Create Chatbot Questions
    questions = [
        "What is a variable?",
        "How do loops work?",
        "Explain recursion.",
        "What is an object-oriented language?"
    ]
    
    for q_text in questions:
        lecture = Lecture.objects.filter(course=course).first()
        q_obj, _ = ChatbotQuestion.objects.get_or_create(
            question_text=q_text,
            lecture=lecture,
            defaults={'answer': f'Example answer for {q_text}'}
        )
        
        # Add some interactions
        for student in random.sample(students, random.randint(1, 3)):
            ChatbotQuestionInteraction.objects.get_or_create(
                student=student,
                question=q_obj,
                defaults={'is_correct': random.choice([True, False])}
            )

    print("Successfully populated project with rich example details.")

if __name__ == '__main__':
    populate_examples()
