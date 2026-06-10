import json
import os
from django.core.management.base import BaseCommand
from chatbot.models import ChatbotKnowledge

class Command(BaseCommand):
    help = 'Load chatbot knowledge from a JSON file'

    def add_arguments(self, parser):
        parser.add_argument('json_file', type=str, help='Path to the JSON file')

    def handle(self, *args, **options):
        file_path = options['json_file']
        if not os.path.exists(file_path):
            self.stdout.write(self.style.ERROR(f'File "{file_path}" does not exist'))
            return

        with open(file_path, 'r', encoding='utf-8') as f:
            try:
                data = json.load(f)
                for item in data:
                    question = item.get('question')
                    answer = item.get('answer')
                    if question and answer:
                        obj, created = ChatbotKnowledge.objects.update_or_create(
                            question=question.lower(),
                            defaults={'answer': answer}
                        )
                        if created:
                            self.stdout.write(self.style.SUCCESS(f'Created: {question}'))
                        else:
                            self.stdout.write(self.style.SUCCESS(f'Updated: {question}'))
                self.stdout.write(self.style.SUCCESS('Successfully loaded knowledge'))
            except json.JSONDecodeError:
                self.stdout.write(self.style.ERROR('Invalid JSON format'))
