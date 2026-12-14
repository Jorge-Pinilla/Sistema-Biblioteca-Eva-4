import logging

from django import forms
from django.conf import settings
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.core.cache import cache

from .models import ParametrosSistema, Socio, Usuario
from .validadores import normalizar_rut, validador_rut, validador_telefono

logger = logging.getLogger("seguridad")


class LoginForm(AuthenticationForm):
    """Login con bloqueo temporal tras varios intentos fallidos (OWASP A07)."""

    error_messages = {
        **AuthenticationForm.error_messages,
        "bloqueado": "Demasiados intentos fallidos. Intente nuevamente en 15 minutos.",
        # Mensaje genérico: no revela si el usuario existe.
        "invalid_login": "Usuario o contraseña incorrectos.",
    }

    def _clave_cache(self):
        usuario = (self.data.get("username") or "").lower()
        ip = self.request.META.get("REMOTE_ADDR", "") if self.request else ""
        return f"login_fallido:{usuario}:{ip}"

    def clean(self):
        clave = self._clave_cache()
        if cache.get(clave, 0) >= settings.LOGIN_MAX_INTENTOS:
            logger.warning("Login bloqueado por intentos: %s", clave)
            raise forms.ValidationError(self.error_messages["bloqueado"], code="bloqueado")
        try:
            datos = super().clean()
        except forms.ValidationError:
            intentos = cache.get(clave, 0) + 1
            cache.set(clave, intentos, settings.LOGIN_BLOQUEO_SEGUNDOS)
            logger.info("Login fallido (%s/%s): %s", intentos, settings.LOGIN_MAX_INTENTOS, clave)
            raise
        cache.delete(clave)
        return datos


class _SocioBaseForm(forms.Form):
    first_name = forms.CharField(label="Nombre", max_length=150)
    last_name = forms.CharField(label="Apellido", max_length=150)
    rut = forms.CharField(label="RUT", max_length=12, validators=[validador_rut],
                          help_text="Formato 12.345.678-5")
    email = forms.EmailField(label="Correo electrónico")
    telefono = forms.CharField(label="Teléfono", max_length=20, validators=[validador_telefono])
    fecha_nacimiento = forms.DateField(label="Fecha de nacimiento", required=False,
                                       widget=forms.DateInput(attrs={"type": "date"}))
    direccion = forms.CharField(label="Dirección", max_length=200, required=False)

    socio_actual = None  # se usa al editar para excluirlo de la validación de unicidad

    def clean_first_name(self):
        return self.cleaned_data["first_name"].strip()

    def clean_last_name(self):
        return self.cleaned_data["last_name"].strip()

    def clean_rut(self):
        rut = normalizar_rut(self.cleaned_data["rut"].strip())
        qs = Socio.objects.filter(rut=rut)
        if self.socio_actual:
            qs = qs.exclude(pk=self.socio_actual.pk)
        if qs.exists():
            raise forms.ValidationError("Ya existe un socio con este RUT.")
        return rut

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        qs = Usuario.objects.filter(email__iexact=email)
        if self.socio_actual:
            qs = qs.exclude(pk=self.socio_actual.usuario_id)
        if qs.exists():
            raise forms.ValidationError("Ya existe una cuenta con este correo.")
        return email


class SolicitudRegistroForm(_SocioBaseForm):
    """RF-03: una persona solicita su registro como socio."""

    password1 = forms.CharField(label="Contraseña", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Repetir contraseña", widget=forms.PasswordInput)

    def clean(self):
        datos = super().clean()
        p1, p2 = datos.get("password1"), datos.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Las contraseñas no coinciden.")
        elif p1:
            usuario_temp = Usuario(username=datos.get("email", ""), email=datos.get("email", ""),
                                   first_name=datos.get("first_name", ""), last_name=datos.get("last_name", ""))
            try:
                password_validation.validate_password(p1, usuario_temp)
            except forms.ValidationError as error:
                self.add_error("password1", error)
        return datos


class SocioForm(_SocioBaseForm):
    """RF-02: el bibliotecario registra o actualiza un socio."""

    def __init__(self, *args, socio=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.socio_actual = socio
        if socio and not self.is_bound:
            u = socio.usuario
            self.initial.update({
                "first_name": u.first_name, "last_name": u.last_name, "rut": socio.rut,
                "email": u.email, "telefono": u.telefono,
                "fecha_nacimiento": socio.fecha_nacimiento, "direccion": socio.direccion,
            })


class PersonalForm(forms.Form):
    """RF-06: el administrador crea cuentas de personal."""

    username = forms.CharField(label="Nombre de usuario", max_length=150)
    first_name = forms.CharField(label="Nombre", max_length=150)
    last_name = forms.CharField(label="Apellido", max_length=150)
    email = forms.EmailField(label="Correo")
    rol = forms.ChoiceField(choices=[(Usuario.Rol.BIBLIOTECARIO, "Bibliotecario"),
                                     (Usuario.Rol.ADMINISTRADOR, "Administrador")])
    password = forms.CharField(label="Contraseña inicial", widget=forms.PasswordInput)

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if Usuario.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("El nombre de usuario ya existe.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ya existe una cuenta con este correo.")
        return email

    def clean_password(self):
        password = self.cleaned_data["password"]
        password_validation.validate_password(password)
        return password


class ParametrosForm(forms.ModelForm):
    class Meta:
        model = ParametrosSistema
        fields = "__all__"

    def clean(self):
        datos = super().clean()
        for campo in ("plazo_prestamo_dias", "limite_prestamos", "plazo_retiro_reserva_dias"):
            if datos.get(campo) == 0:
                self.add_error(campo, "Debe ser mayor que cero.")
        return datos
