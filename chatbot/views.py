from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from .models import ChatbotKnowledge
from .serializers import ChatbotKnowledgeSerializer
from accounts.ai_logic import get_ai_response
from accounts.models import ChatMessage

class ChatbotView(APIView):
    permission_classes = [permissions.AllowAny] # Keep it open, but save if auth

    def post(self, request):
        question = request.data.get('question', '').strip()
        if not question:
            return Response({"error": "No question provided"}, status=status.HTTP_400_BAD_REQUEST)

        # 1. Search Knowledge Base
        knowledge = ChatbotKnowledge.objects.filter(question__icontains=question).first()
        
        if knowledge:
            answer = knowledge.answer
            source = "knowledge_base"
        else:
            # 2. Fallback to AI Service
            subject_context = request.data.get('subject', 'General')
            answer = get_ai_response(question, subject_context)
            source = "ai_service"

        # 3. Save to History if user is logged in
        if request.user.is_authenticated:
            ChatMessage.objects.create(
                user=request.user,
                message=question,
                response=answer,
                subject=request.data.get('subject', 'General')
            )

        return Response({
            "question": question,
            "answer": answer,
            "source": source
        }, status=status.HTTP_200_OK)
