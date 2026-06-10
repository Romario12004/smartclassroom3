import cv2
import numpy as np
import base64
import os

# Initialize Haar Cascades
# We use the built-in data from cv2
face_cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
profile_cascade_path = cv2.data.haarcascades + 'haarcascade_profileface.xml'
eye_cascade_path = cv2.data.haarcascades + 'haarcascade_eye.xml'

face_cascade = cv2.CascadeClassifier(face_cascade_path)
profile_cascade = cv2.CascadeClassifier(profile_cascade_path)
eye_cascade = cv2.CascadeClassifier(eye_cascade_path)

def decode_image(image_data):
    """
    Decodes base64 image data to a numpy array (OpenCV format).
    """
    try:
        if hasattr(image_data, 'read'):
            file_bytes = image_data.read()
            nparr = np.frombuffer(file_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            image_data.seek(0)
            return img
        elif isinstance(image_data, str):
            if ',' in image_data:
                header, encoded = image_data.split(',', 1)
            else:
                encoded = image_data
                
            nparr = np.frombuffer(base64.b64decode(encoded), np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            return img
        else:
            return None
    except Exception as e:
        print(f"Error decoding image: {e}")
        return None

def get_face_orientation(image):
    """
    Detects face presence and orientation (Front, Side) using multiple Haar Cascades.
    """
    if image is None:
        return None

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    
    # 1. Try detect frontal face
    faces = face_cascade.detectMultiScale(gray, 1.3, 5)
    
    analysis_img = gray
    # 2. Try detect profile face if frontal fails
    if len(faces) == 0:
        faces = profile_cascade.detectMultiScale(gray, 1.3, 5)
        if len(faces) == 0:
            # Try flipped (for the other side profile)
            analysis_img = cv2.flip(gray, 1)
            faces = profile_cascade.detectMultiScale(analysis_img, 1.3, 5)
            if len(faces) == 0:
                return None # No face found at all

    # Analyze the largest face found
    try:
        (x, y, w, h) = faces[0]
        roi_gray = analysis_img[y:y+h, x:x+w]
        
        # Check for eyes (frontal indicator)
        eyes = eye_cascade.detectMultiScale(roi_gray, 1.1, 10, minSize=(w//10, h//10))
        
        if len(eyes) >= 2:
            return 'front'
        else:
            return 'side'
    except Exception as e:
        print(f"Error processing face ROI: {e}")
        return 'side' # Fallback to generic side detection if analysis fails but face was found
