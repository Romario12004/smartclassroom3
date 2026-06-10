import os
import django
import sys

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart_classroom.settings')
django.setup()

from accounts.models import Subject

data = {
  "subjects": [
    {
      "id": 1,
      "title": "Mathematics",
      "icon": "calculate_outlined",
      "background_color": "#F5F5F5",
      "icon_color": "#1C2632"
    },
    {
      "id": 2,
      "title": "Science",
      "icon": "science_outlined",
      "background_color": "#1C4A5A",
      "icon_color": "#00E5CC"
    },
    {
      "id": 3,
      "title": "Artificial Intelligence",
      "icon": "psychology_outlined",
      "background_color": "#1C4A5A",
      "icon_color": "#00E5CC"
    },
    {
      "id": 4,
      "title": "Programming",
      "icon": "computer_outlined",
      "background_color": "#1C4A5A",
      "icon_color": "#FFFFFF"
    },
    {
      "id": 5,
      "title": "History",
      "icon": "castle_outlined",
      "background_color": "#1C4A5A",
      "icon_color": "#00E5CC"
    },
    {
      "id": 6,
      "title": "Literature",
      "icon": "menu_book_outlined",
      "background_color": "#E8B89A",
      "icon_color": "#1C2632"
    }
  ]
}

for item in data['subjects']:
    Subject.objects.update_or_create(
        id=item['id'],
        defaults={
            'name': item['title'],
            'icon': item['icon'],
            'background_color': item['background_color'],
            'icon_color': item['icon_color'],
        }
    )
print("Subjects populated successfully")
