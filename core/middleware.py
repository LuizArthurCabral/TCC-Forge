from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.tokens import AccessToken,RefreshToken
from rest_framework_simplejwt.exceptions import TokenError

User = get_user_model()

class JWTCookieAuthenticationMiddleware:
    """
    Substitui o AuthenticationMiddleware padrão do Django. Em vez de ler a
    sessão, lê o JWT guardado num cookie httpOnly e popula request.user.
    Se o access token expirou mas o refresh token ainda é válido, gera um
    novo access token silenciosamente (sem o usuário perceber).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.user = AnonymousUser()
        novo_access_token = None

        access_cookie = request.COOKIES.get(settings.JWT_ACCESS_COOKIE)
        refresh_cookie = request.COOKIES.get(settings.JWT_REFRESH_COOKIE)

        if access_cookie: 
            try:
                token = AccessToken(access_cookie)
                request.user = User.objects.get(id=token['user_id'])

            except (TokenError, User.DoesNotExist):
                pass

        if isinstance(request.user, AnonymousUser) and refresh_cookie:
            try:
                refresh = RefreshToken(refresh_cookie)
                novo_access_token = str(refresh.access_token)
                token = AccessToken(novo_access_token)
                request.user = User.objects.get(id=token['user_id'])
            except (TokenError, User.DoesNotExist):
                pass

        response = self.get_response(request)

        if novo_access_token:
            response.set_cookie(settings.JWT_ACCESS_COOKIE, novo_access_token, httponly=True, secure=settings.COOKIE_SECURE, samesite=settings.COOKIE_SAMESITE,)

        return response


        
