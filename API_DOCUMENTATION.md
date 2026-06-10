# 🚀 Smart Classroom - Unified API Documentation

Welcome to the comprehensive API documentation for the **Smart Classroom** platform. This system connects Mobile (Student/Teacher) and Web (Management) interfaces via a unified Django backend.

---

## 🛠️ General Information
- **Base URL**: `http://127.0.0.1:8000`
- **Auth Scheme**: JWT Authentication
- **Header**: `Authorization: Bearer <access_token>`
- **Docs**: [Swagger UI](/api/docs/) | [ReDoc](/api/redoc/)

---

## 🔐 1. Authentication & Security

### **Register Account**
- **Endpoint**: `POST /api/auth/register/`
- **Payload**:
```json
{
  "email": "user@example.com",
  "username": "johndoe",
  "password": "securepassword123",
  "is_teacher": false
}
```
- **Response**: `201 Created`
```json
{
  "id": 10,
  "username": "johndoe",
  "email": "user@example.com",
  "is_teacher": false,
  "full_name": "John Doe"
}
```


### **Login (Mobile/General)**
- **Endpoint**: `POST /api/auth/login/`
- **Payload**:
```json
{
  "email": "user@example.com",
  "password": "securepassword123"
}
```
- **Response**: 
```json
{
  "refresh": "eyJ0eXAi...",
  "access": "eyJ0eXAi..."
}
```

### **Login (Web Specific)**
- **Endpoint**: `POST /api/web/login/`
- **Payload**: Same as login.
- **Response**: 
```json
{
  "status": "success",
  "refresh": "...",
  "access": "...",
  "user": {
    "id": 1,
    "username": "admin",
    "email": "admin@example.com",
    "full_name": "Admin User",
    "is_staff": true
  }
}
```

### **Password Recovery**
- **Forgot Password**: `POST /api/auth/forgot-password/` (`{"email": "..."}`)
- **Verify OTP**: `POST /api/auth/verify-otp/` (`{"email": "...", "otp": "123456"}`)
- **Reset Password**: `POST /api/auth/reset-password/`
```json
{
  "email": "...",
  "otp": "...",
  "New Password": "...",
  "Confirm Password": "..."
}
```

---

## 👤 2. User & Profile Management

### **Detailed Profile (Flutter Optimized)**
- **Endpoint**: `GET /api/user-profile/`
- **Response**:
```json
{
  "attendance_rate": 87.5,
  "focus_average": 82.0,
  "quiz_scores": [
    {
      "subject": "Physics",
      "average": 85.0,
      "scores": {"1": 80, "2": 90, "3": null, "4": null, "5": null}
    }
  ]
}
```

### **Basic User Data**
- **Current User (Me)**: `GET /api/users/me/`
- **Manage Profile**: `PATCH /api/profile/`
```json
{
  "username": "new_name",
  "email": "new@email.com"
}
```

### **Student Dashboard Metrics**
- **Endpoint**: `GET /api/dashboard/`
- **Response**:
```json
{
  "attendance_percentage": 95.0,
  "focus_level_percentage": 80.0,
  "answer_accuracy_percentage": 75.0
}
```

---

## 📚 3. Academic Content (Subjects & Materials)

### **My Subjects**
- **Endpoint**: `GET /api/subjects/`
- **Response**:
```json
{
  "subjects": [
    {
      "id": 1,
      "name": "Mathematics",
      "code": "MATH101",
      "lecturer": "Dr. Alice",
      "teacher_name": "Alice Johnson",
      "teacher_image": "http://127.0.0.1:8000/media/profiles/alice.jpg",
      "materials": [
        {
          "id": 5,
          "title": "Introduction to Algebra",
          "pdf_url": "http://127.0.0.1:8000/media/materials/math_lec1.pdf"
        }
      ]
    }
  ]
}
```

### **Discover New Subjects**
- **Endpoint**: `GET /api/subjects/discover/`
- **Response**:
```json
[
  {
    "id": 2,
    "name": "Physics II",
    "code": "PHYS202",
    "instructor": "Dr. Smith",
    "description": "Advanced mechanics and thermodynamics"
  }
]
```


### **Materials Management**
- **List**: `GET /api/materials/`
- **Subject Filter**: `GET /api/materials-filter/?subject=1`
- **Response**:
```json
{
  "id": 5,
  "title": "Lecture 1 Slides",
  "pdf_url": "http://.../media/materials/lec1.pdf",
  "uploaded_at": "2026-04-27T10:00:00Z"
}
```

### **Smart Unified API**
- **Subject Detail + Materials**: `GET /api/smart/subjects/1/`
- **Materials Only**: `GET /api/smart/subjects/1/materials/`

---

## 📅 4. Student Engagement (Attendance & Notifications)

### **Attendance Logs**
- **Endpoint**: `GET /api/attendance/`
- **Response**:
```json
[
  {
    "id": 101,
    "lecture_title": "Math Lecture 1",
    "date": "2026-04-20",
    "status": "Present",
    "time": "10:00 AM"
  }
]
```


### **Smart Notifications**
- **List All**: `GET /api/notifications/`
- **Response**:
```json
[
  {
    "id": 1,
    "title": "New Material",
    "message": "Slides for Lecture 3 uploaded",
    "type": "material",
    "is_read": false,
    "time_ago": "2h ago"
  }
]
```

### **Enrollments**
- **Endpoint**: `POST /api/enrollments/`
- **Payload**: `{"subject_id": 1}`
- **Response**: `{"status": "success", "message": "Enrolled in Mathematics"}`


---

## 📸 5. Face Verification System

### **Step-by-Step Verification**
1. **Front View**: `POST /api/verify/step1/`
2. **Right View**: `POST /api/verify/step2/`
3. **Left View**: `POST /api/verify/step3/`
- **Payload**: `{"image": "data:image/jpeg;base64,..."}`
- **Response**: `{"status": "success", "message": "Face verified"}`

---

## 🤖 6. AI & Interactive Bot

### **Unified Chatbot (AI + Knowledge Base)**
- **Endpoint**: `POST /api/chatbot/ask/`
- **Payload**:
```json
{
  "question": "What is Newton's First Law?",
  "subject": "Physics"
}
```
- **Response**:
```json
{
  "answer": "An object at rest stays at rest...",
  "source": "knowledge_base",
  "suggestions": ["Explain Newton's Second Law", "Give an example"]
}
```

### **Ask Instructor (Live Lecture)**
- **Endpoint**: `POST /api/ask-question/`
- **Payload**:
```json
{
  "question": "Can you re-explain the last slide?",
  "is_anonymous": true,
  "lecture_id": 1
}
```

---

## 🌐 7. Web Management APIs (`/api/web/`)

### **Dashboard Overview**
- **Endpoint**: `GET /api/web/dashboard/`
- **Response**:
```json
{
  "total_courses": 5,
  "total_students": 150,
  "total_lectures": 45,
  "active_lectures": 2,
  "recent_questions": [
    {
      "id": 1,
      "student_name": "Nada Mohamed",
      "question_text": "What is the difference between supervised and unsupervised learning?",
      "asked_at": "10:15:00"
    }
  ],
  "top_chatbot_questions": [
    {
      "question_text": "How to calculate velocity?",
      "student_count": 15,
      "lecture_title": "Physics 101"
    }
  ]
}
```

### **Student Performance Details (Raw Records)**
- **List Performance**: `GET /api/web/student-performance/`
- **Response**:
```json
[
  {
    "id": 1,
    "student_name": "MohamedKhamis",
    "lecture_title": "Lecture 1: AI",
    "comprehension_score": 3.0,
    "engagement_score": 20.0,
    "student": 2,
    "lecture": 3
  }
]
```

### **Lectures Dropdown List**
- **Endpoint**: `GET /api/web/student-performance/lectures-list/`
- **Response**:
```json
[
  {"id": 1, "title": "Lecture 1: Artificial Intelligence"},
  {"id": 2, "title": "Lecture 2: Human Computer Interaction (HCI)"}
]
```

### **Average Performance**
- **Endpoint**: `GET /api/web/average-class-performance/?lecture_id=1`
- **Response**:
```json
[
  {
    "name": "John Doe",
    "attendance_count": 10,
    "attention_score": 85.5,
    "chatbot_correct_answers": 90.0
  }
]
```

---

## 📡 8. Sensor & Embedded System (ESP32 Integration)

### **Receive Sensor Data**
- **Endpoint**: `POST /api/web/sensor-data/`
- **Description**: Used by ESP32 to upload real-time sensor readings.
- **Payload**:
```json
{
  "temperature": 26.5,
  "light": 1800,
  "sound": 1200,
  "flame": 4095
}
```
- **Response**: `201 Created`
```json
{
  "status": "success",
  "message": "Data received",
  "id": 1
}
```

### **Send Command to ESP32**
- **Endpoint**: `POST /api/web/send-command/`
- **Description**: Send control commands to the embedded system.
- **Payload**:
```json
{
  "command": "D"
}
```
*`D` = Enable Distraction Mode, `N` = Normal Mode*
- **Response**:
```json
{
  "status": "Command sent",
  "command": "D",
  "log_id": 5
}
```

### **Latest Sensor Readings**
- **Endpoint**: `GET /api/web/latest-readings/`
- **Description**: Fetch the last 10 readings from the database.
- **Response**:
```json
[
  {
    "id": 1,
    "temperature": 26.5,
    "light": 1800,
    "sound": 1200,
    "flame": 4095,
    "created_at": "2026-04-29T20:30:00Z"
  }
]
```

### **Embedded System Statistics**
- **Endpoint**: `GET /api/web/statistics/`
- **Description**: Summary of sensor data and distraction events.
- **Response**:
```json
{
  "total_readings": 1500,
  "average_temperature": 25.4,
  "distractions_count": 12,
  "latest_data": {
    "temp": 26.5,
    "light": 1800,
    "time": "2026-04-29T20:30:00Z"
  }
}
```

---

## 🚥 Status Codes
- `200`: Success
- `201`: Created (Registration/Upload)
- `400`: Bad Request (Invalid JSON or Missing Fields)
- `401`: Unauthorized (Check Token)
- `403`: Forbidden (Teacher vs Student access)
- `404`: Not Found

*Last Updated: 2026-04-29 | Generated by Antigravity AI*
