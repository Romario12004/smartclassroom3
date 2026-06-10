from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth import authenticate, login
from django.conf import settings
from .models import VerificationSession, User, Attendance, Material, Subject, Enrollment
from django.utils import timezone
from .utils import decode_image, get_face_orientation
from django.core.files.base import ContentFile
import base64


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def verify_step1(request):
    try:
        image_data = request.data.get('image') or request.FILES.get('image')
        if not image_data: return Response({'success': False, 'error': 'No image data'}, status=status.HTTP_400_BAD_REQUEST)
        img = decode_image(image_data)
        if img is None: return Response({'success': False, 'error': 'Failed to decode image'}, status=status.HTTP_400_BAD_REQUEST)
        orientation = get_face_orientation(img)
        if orientation is not None:
            session, _ = VerificationSession.objects.get_or_create(user=request.user, is_completed=False)
            session.step1_completed = True
            if hasattr(image_data, 'read'):
                session.front_image = image_data
            elif isinstance(image_data, str) and ';base64,' in image_data:
                format, imgstr = image_data.split(';base64,') 
                ext = format.split('/')[-1] 
                data = ContentFile(base64.b64decode(imgstr), name=f'{request.user.username}_front.{ext}')
                session.front_image = data
            session.save()
            return Response({'success': True, 'next_step': 'right'}, status=status.HTTP_200_OK)
        return Response({'success': False, 'error': f'Face not detected. Please look straight.'}, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e: return Response({'success': False, 'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def verify_step2(request):
    try:
        session = VerificationSession.objects.filter(user=request.user, is_completed=False).last()
        if not session:
            return Response({'success': False, 'error': 'No active verification session found. Please start from step 1.'}, status=status.HTTP_400_BAD_REQUEST)
        if not session.step1_completed: return Response({'success': False, 'error': 'Step 1 not completed'}, status=status.HTTP_400_BAD_REQUEST)
        image_data = request.data.get('image') or request.FILES.get('image')
        if not image_data:
            return Response({'success': False, 'error': 'No image data'}, status=status.HTTP_400_BAD_REQUEST)
        img = decode_image(image_data)
        if img is None:
            return Response({'success': False, 'error': 'Failed to decode image'}, status=status.HTTP_400_BAD_REQUEST)
        orientation = get_face_orientation(img)
        if orientation is not None:
            session.step2_completed = True
            if hasattr(image_data, 'read'):
                session.right_image = image_data
            elif isinstance(image_data, str) and ';base64,' in image_data:
                format, imgstr = image_data.split(';base64,') 
                ext = format.split('/')[-1] 
                session.right_image = ContentFile(base64.b64decode(imgstr), name=f'{request.user.username}_right.{ext}')
            session.save()
            return Response({'success': True, 'next_step': 'left'}, status=status.HTTP_200_OK)
        return Response({'success': False, 'error': f'Face not detected. Please turn right.'}, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e: return Response({'success': False, 'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def verify_step3(request):
    try:
        session = VerificationSession.objects.filter(user=request.user, is_completed=False).last()
        if not session:
            return Response({'success': False, 'error': 'No active verification session found. Please start from step 1.'}, status=status.HTTP_400_BAD_REQUEST)
        if not session.step2_completed: return Response({'success': False, 'error': 'Step 2 not completed'}, status=status.HTTP_400_BAD_REQUEST)
        image_data = request.data.get('image') or request.FILES.get('image')
        if not image_data:
            return Response({'success': False, 'error': 'No image data'}, status=status.HTTP_400_BAD_REQUEST)
        img = decode_image(image_data)
        if img is None:
            return Response({'success': False, 'error': 'Failed to decode image'}, status=status.HTTP_400_BAD_REQUEST)
        orientation = get_face_orientation(img)
        if orientation is not None:
            session.step3_completed = True
            session.is_completed = True
            session.completed_at = timezone.now()
            if hasattr(image_data, 'read'):
                session.left_image = image_data
            elif isinstance(image_data, str) and ';base64,' in image_data:
                format, imgstr = image_data.split(';base64,') 
                ext = format.split('/')[-1] 
                session.left_image = ContentFile(base64.b64decode(imgstr), name=f'{request.user.username}_left.{ext}')
            session.save()
            request.user.is_verified = True
            request.user.verification_date = timezone.now()
            request.user.save()
            Attendance.objects.create(user=request.user, verification_session=session, status='Present')
            
            # Sync with Web Dashboard Attendance
            try:
                from web_apis.models import Student, Lecture, WebAttendance
                
                # 1. Get Web Student Profile
                student_profile = Student.objects.filter(user=request.user).first()
                if student_profile:
                    # 2. Find an active lecture for one of the student's courses
                    active_lecture = Lecture.objects.filter(
                        course__students=student_profile,
                        is_active=True
                    ).first()
                    
                    if active_lecture:
                        # 3. Create or update WebAttendance
                        WebAttendance.objects.update_or_create(
                            student=student_profile,
                            lecture=active_lecture,
                            defaults={
                                'is_present': True,
                                'week_number': timezone.now().isocalendar()[1]  # ISO week number
                            }
                        )
            except Exception as e:
                import traceback
                print(f"Error syncing attendance to web dashboard: {e}")
                traceback.print_exc()

            return Response({'success': True, 'message': 'Verification complete'}, status=status.HTTP_200_OK)
        return Response({'success': False, 'error': f'Face not detected. Please turn left.'}, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return Response({'success': False, 'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
