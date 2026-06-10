import requests

def get_ai_response(user_message, subject):
    
    AI_SERVICE_URL = "https://mortally-poncho-crimson.ngrok-free.dev/api/ai-predict"
    
    
    headers = {
        "ngrok-skip-browser-warning": "true",
        "Content-Type": "application/json"
    }

    payload = {
        "message": user_message,
        "subject_context": subject  
    }

    try:
        
        response = requests.post(AI_SERVICE_URL, json=payload, headers=headers, timeout=60)
        
        if response.status_code == 200:
            return response.json().get('response') or "Sorry, I couldn't generate a response."
        else:
            return f"AI Error: {response.status_code}"
            
    except Exception as e:
        return "Sorry, the AI service is currently unavailable. Please try again later."