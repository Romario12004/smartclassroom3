"""Manual test + backfill: sync all existing ChatMessages to web ChatbotQuestions."""
import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart_classroom.settings')
django.setup()

from accounts.models import ChatMessage, User
from web_apis.models import Student as WebStudent, Lecture, ChatbotQuestion, ChatbotQuestionInteraction

# Find lecture
lecture = Lecture.objects.filter(is_active=True).first()
if not lecture:
    lecture = Lecture.objects.order_by('-date', '-time_start').first()
print(f"Using lecture: {lecture}")

if not lecture:
    print("ERROR: No lectures found in DB! Cannot sync.")
    exit()

# Sync ALL existing ChatMessages
messages = ChatMessage.objects.all().order_by('-created_at')
print(f"Total ChatMessages to sync: {messages.count()}")

for msg in messages:
    user = msg.user
    try:
        web_student, _ = WebStudent.objects.get_or_create(
            user=user,
            defaults={'student_id': user.student_id or f"STU_{user.id}"}
        )
        chatbot_q, q_created = ChatbotQuestion.objects.get_or_create(
            question_text=msg.message,
            lecture=lecture,
            defaults={'answer': msg.response}
        )
        interaction, i_created = ChatbotQuestionInteraction.objects.get_or_create(
            student=web_student,
            question=chatbot_q
        )
        status = "NEW" if q_created else f"EXISTS (student {'added' if i_created else 'already counted'})"
        print(f"  [{status}] {msg.message[:50]} | {user.email}")
    except Exception as e:
        print(f"  [ERROR] {msg.message[:50]} | {e}")

print(f"\nDone! ChatbotQuestions: {ChatbotQuestion.objects.count()}, Interactions: {ChatbotQuestionInteraction.objects.count()}")
