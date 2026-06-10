from rest_framework import serializers
from .models import ChatbotKnowledge

class ChatbotKnowledgeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatbotKnowledge
        fields = ['question', 'answer']
