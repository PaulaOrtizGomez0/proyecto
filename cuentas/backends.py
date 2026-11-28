from django.contrib.auth.backends import ModelBackend

from .models import Usuario


class AccesoInternoBackend(ModelBackend):
    def user_can_authenticate(self, user):
        return super().user_can_authenticate(user) and user.rol in Usuario.Rol.values
