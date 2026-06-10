from django.urls import path
from . import views

urlpatterns = [
    # Face Verification for Logged-In Users APIs
    path('api/verify/step1/', views.verify_step1, name='verify_step1'),
    path('api/verify/step2/', views.verify_step2, name='verify_step2'),
    path('api/verify/step3/', views.verify_step3, name='verify_step3'),
]
