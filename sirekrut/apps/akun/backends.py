from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class UsernameAtauEmailBackend(ModelBackend):
    """Login staf memakai username ATAU email."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        User = get_user_model()
        if username is None:
            username = kwargs.get(User.USERNAME_FIELD)
        if not username or password is None:
            return None
        user = User._default_manager.filter(username__iexact=username).first()
        if user is None and "@" in username:
            cocok = list(User._default_manager.filter(email__iexact=username)[:2])
            user = cocok[0] if len(cocok) == 1 else None  # email ganda → tolak
        if user is None:
            User().set_password(password)  # samakan waktu respons
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
