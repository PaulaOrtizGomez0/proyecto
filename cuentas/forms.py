
# cuentas/forms.py

from django import forms
from django.contrib.auth.forms import (
    UserCreationForm,
    UserChangeForm,
)

from .models import Usuario
from core.utils import rut as rut_utils


# ==========================================
# VALIDACION DEL RUT
# ==========================================

def validar_rut_numero(rut):

    if not rut:
        return rut

    rut = rut_utils.normalizar_rut_numero(rut)

    if not rut.isdigit():
        raise forms.ValidationError(
            "El RUT debe contener solo numeros."
        )

    if len(rut) not in (7, 8):
        raise forms.ValidationError(
            "El RUT debe tener 7 u 8 digitos."
        )

    return rut


# ==========================================
# CREACION DE USUARIOS - ADMIN
# ==========================================

class UsuarioCreationForm(UserCreationForm):

    rut_numero = forms.CharField(
        max_length=8,
        required=True,
        label="RUT (sin DV)",
        help_text="Ingrese solo numeros."
    )

    class Meta(UserCreationForm.Meta):
        model = Usuario
        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "rut_numero",
            "rol",
        )

    def clean_rut_numero(self):
        return validar_rut_numero(
            self.cleaned_data["rut_numero"]
        )

    def save(self, commit=True):

        usuario = super().save(commit=False)

        # El modelo calcula automaticamente el DV.
        usuario.is_staff = False
        usuario.is_superuser = False

        if commit:
            usuario.save()

        return usuario


# ==========================================
# EDICION DE USUARIOS - ADMIN
# ==========================================

class UsuarioChangeForm(UserChangeForm):

    # No permitir editar el hash de contrasena.
    password = None

    rut_numero = forms.CharField(
        max_length=8,
        required=False,
        label="RUT (sin DV)"
    )

    class Meta:
        model = Usuario
        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "rut_numero",
            "rol",
            "is_active",
        )

    def clean_rut_numero(self):

        rut = self.cleaned_data.get("rut_numero")

        return validar_rut_numero(rut)


# ==========================================
# REGISTRO BASICO
# ==========================================

class RegistroUsuarioForm(UserCreationForm):

    class Meta(UserCreationForm.Meta):
        model = Usuario
        fields = (
            "username",
            "email",
            "rut_numero",
        )

    def clean_rut_numero(self):

        rut = self.cleaned_data.get("rut_numero")

        return validar_rut_numero(rut)

    def save(self, commit=True):

        usuario = super().save(commit=False)

        # El registro no puede asignar privilegios.
        usuario.rol = Usuario.Rol.OPERARIO
        usuario.is_staff = False
        usuario.is_superuser = False
        usuario.is_active = False

        if commit:
            usuario.save()

        return usuario

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        for field in self.fields.values():

            if not isinstance(
                field.widget,
                forms.CheckboxInput
            ):
                field.widget.attrs.setdefault(
                    "class",
                    "form-control"
                )


# ==========================================
# PERFIL DEL USUARIO
# ==========================================

class PerfilUsuarioForm(forms.ModelForm):

    class Meta:
        model = Usuario
        fields = (
            "first_name",
            "last_name",
            "email",
            "rut_numero",
        )

        widgets = {
            "email": forms.EmailInput(
                attrs={"class": "form-control"}
            ),
        }

    def clean_rut_numero(self):

        rut = self.cleaned_data.get("rut_numero")

        return validar_rut_numero(rut)

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        for field in self.fields.values():

            if not isinstance(
                field.widget,
                forms.CheckboxInput
            ):
                field.widget.attrs.setdefault(
                    "class",
                    "form-control"
                )
