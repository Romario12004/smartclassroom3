from rest_framework.authentication import BaseAuthentication
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.exceptions import AuthenticationFailed
from django.contrib.auth import get_user_model

User = get_user_model()

class BypassJWTAuthentication(BaseAuthentication):
    """
    Multi-strategy authentication supporting:
    1. Standard JWT Bearer tokens (primary — for web and mobile)
    2. X-User-ID header (secondary — for mobile/dev convenience)
    
    The old "fallback to first active user" has been removed as it
    was a security vulnerability that auto-authenticated all unauthenticated requests.
    """

    def authenticate(self, request):
        # --- Strategy 1: Standard JWT Bearer Token ---
        jwt_auth = JWTAuthentication()
        try:
            result = jwt_auth.authenticate(request)
            if result is not None:
                return result  # (user, token) tuple
        except AuthenticationFailed:
            # Token present but invalid — raise immediately
            raise
        except Exception:
            pass  # No token present, try next strategy

        # --- Strategy 2: X-User-ID header (mobile/dev fallback) ---
        user_id = request.headers.get('X-User-ID') or request.META.get('HTTP_X_USER_ID')
        if user_id:
            try:
                user = User.objects.get(pk=user_id, is_active=True)
                return (user, None)
            except (User.DoesNotExist, ValueError):
                raise AuthenticationFailed('Invalid X-User-ID header.')

        # No credentials provided — return None (allows AllowAny views to proceed)
        return None
