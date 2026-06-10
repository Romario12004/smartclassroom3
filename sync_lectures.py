"""One-time script to sync existing web lectures to accounts materials."""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart_classroom.settings')
django.setup()

from web_apis.models import Lecture
from accounts.models import Subject, Material
from django.db import models as db_models

lectures = Lecture.objects.select_related('course').all()
print(f"Found {lectures.count()} existing lectures to sync")

for lecture in lectures:
    subject = Subject.objects.filter(
        db_models.Q(name__iexact=lecture.course.name) |
        db_models.Q(code__iexact=lecture.course.code)
    ).first()

    if not subject:
        subject = Subject.objects.create(
            name=lecture.course.name,
            code=lecture.course.code,
            teacher=lecture.course.instructor,
            description=lecture.course.description,
        )
        print(f"  Created Subject: {subject.name}")

    description = (
        f"{lecture.day}, {lecture.date} | "
        f"{lecture.time_start.strftime('%H:%M')} - {lecture.time_end.strftime('%H:%M')} | "
        f"Room {lecture.room}"
    )

    mat, created = Material.objects.update_or_create(
        web_lecture_id=lecture.id,
        defaults={
            'subject': subject,
            'teacher': lecture.course.instructor,
            'title': lecture.title,
            'description': description,
            'source_type': 'lecture',
        }
    )
    action = "Created" if created else "Updated"
    print(f"  {action} Material: {mat.title} -> Subject: {subject.name}")

print("Sync complete!")
