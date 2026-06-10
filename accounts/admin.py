from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, VerificationSession, Attendance, Material, Subject, Enrollment

# Custom User Admin
class CustomUserAdmin(UserAdmin):
    model = User
    list_display = ['email', 'username', 'is_verified', 'is_teacher', 'verification_date', 'is_staff']
    fieldsets = UserAdmin.fieldsets + (
        (None, {'fields': ('is_verified', 'is_teacher', 'verification_date')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        (None, {'fields': ('email', 'is_verified', 'is_teacher')}),
    )

admin.site.register(User, CustomUserAdmin)

@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'teacher', 'created_at']
    list_filter = ['teacher', 'created_at']
    search_fields = ['name', 'code']

@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ['student', 'subject', 'enrolled_at']
    list_filter = ['enrolled_at', 'subject']

@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ['title', 'subject', 'teacher', 'uploaded_at']
    list_filter = ['uploaded_at', 'teacher', 'subject']
    search_fields = ['title', 'teacher__email', 'subject__name']

@admin.register(VerificationSession)
class VerificationSessionAdmin(admin.ModelAdmin):
    list_display = ['user', 'start_time', 'is_completed', 'step1_completed', 'step2_completed', 'step3_completed']
    list_filter = ['is_completed', 'start_time']
    readonly_fields = ['start_time', 'completed_at']

@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ['user', 'timestamp', 'status', 'verification_session']
    list_filter = ['status', 'timestamp']
    readonly_fields = ['timestamp']
