import os
import django
import sys

# Add the project directory to the sys.path
sys.path.append(os.getcwd())

# Set the settings module
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart_classroom.settings')

# Initialize Django
django.setup()

from accounts.models import User, Notification

def populate_notifications():
    users = User.objects.all()
    if not users.exists():
        print("No users found. Please create a user first.")
        return

    user = users.first()
    print(f"Adding notifications for user: {user.email}")

    notifications_data = [
        {
            "title": "New Quiz Available!",
            "message": "Take the quiz for Literature - Lecture 1",
            "type": "quiz",
            "subject_name": "Literature",
            "lecture_number": 1
        },
        {
            "title": "New Quiz Available!",
            "message": "Take the quiz for History - Lecture 1",
            "type": "quiz",
            "subject_name": "History",
            "lecture_number": 1
        },
        {
            "title": "New Quiz Available!",
            "message": "Take the quiz for Programming - Lecture 1",
            "type": "quiz",
            "subject_name": "Programming",
            "lecture_number": 1
        },
        {
            "title": "Great job!",
            "message": "You scored 9.0/10 in Science - Lecture 2",
            "type": "quizResult",
            "subject_name": "Science",
            "lecture_number": 2
        }
    ]

    for data in notifications_data:
        Notification.objects.create(
            user=user,
            title=data['title'],
            message=data['message'],
            type=data['type'],
            subject_name=data.get('subject_name'),
            lecture_number=data.get('lecture_number')
        )
    
    print(f"Successfully added {len(notifications_data)} notifications.")

if __name__ == "__main__":
    populate_notifications()
