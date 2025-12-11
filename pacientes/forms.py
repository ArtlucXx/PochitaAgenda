# pacientes/forms.py
from django import forms
from django.core.exceptions import ValidationError
from .models import Paciente
import re


class PacienteForm(forms.ModelForm):
    class Meta:
        model = Paciente
        fields = [
            "nombre",
            "especie",
            "raza",
            "fecha_nacimiento",
            "rut_dueno",
            "dueno_nombre",
            "dueno_email",
            "dueno_telefono",
            "activo",
        ]
        widgets = {
            "nombre": forms.TextInput(attrs={"placeholder": "Nombre de la mascota"}),
            "especie": forms.Select(),
            "raza": forms.TextInput(attrs={"placeholder": "Raza (opcional)"}),
            "fecha_nacimiento": forms.DateInput(attrs={"type": "date"}),
            "rut_dueno": forms.TextInput(attrs={"placeholder": "23.453.123-8"}),
            "dueno_nombre": forms.TextInput(attrs={"placeholder": "Nombre completo del dueño"}),
            "dueno_email": forms.EmailInput(attrs={"placeholder": "correo@ejemplo.cl"}),
            "dueno_telefono": forms.TextInput(attrs={"placeholder": "+56 9 12345678"}),
        }

    def clean_rut_dueno(self):
        rut_raw = (self.cleaned_data.get("rut_dueno") or "").strip()
        rut_clean = re.sub(r"[.\-]", "", rut_raw).upper()

        if not rut_clean:
            raise ValidationError("Debe ingresar el RUT del dueño.")
        if len(rut_clean) < 8:
            raise ValidationError("El RUT es demasiado corto.")

        cuerpo = rut_clean[:-1]
        dv_ingresado = rut_clean[-1]

        if not cuerpo.isdigit():
            raise ValidationError("El RUT solo debe contener números en el cuerpo.")

        reversed_digits = map(int, reversed(cuerpo))
        factors = [2, 3, 4, 5, 6, 7]
        s = 0
        factor_index = 0
        for d in reversed_digits:
            s += d * factors[factor_index]
            factor_index = (factor_index + 1) % len(factors)

        mod = 11 - (s % 11)
        if mod == 11:
            dv_correcto = "0"
        elif mod == 10:
            dv_correcto = "K"
        else:
            dv_correcto = str(mod)

        if dv_ingresado != dv_correcto:
            raise ValidationError("El RUT no es válido (dígito verificador incorrecto).")

        cuerpo_str = cuerpo

        if len(cuerpo_str) <= 2:
            cuerpo_fmt = cuerpo_str
        elif len(cuerpo_str) <= 5:
            cuerpo_fmt = f"{cuerpo_str[:-3]}.{cuerpo_str[-3:]}"
        else:
            cuerpo_fmt = f"{cuerpo_str[:-6]}.{cuerpo_str[-6:-3]}.{cuerpo_str[-3:]}"

        rut_formateado = f"{cuerpo_fmt}-{dv_ingresado}"

        qs = Paciente.objects.filter(rut_dueno__iexact=rut_formateado)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("Ya existe un paciente registrado con este RUT.")

        return rut_formateado

    def clean_dueno_nombre(self):
        nombre = (self.cleaned_data.get("dueno_nombre") or "").strip()

        if len(nombre.split()) < 2:
            raise ValidationError("Ingrese al menos nombre y apellido del dueño.")

        if not re.match(r"^[A-Za-zÁÉÍÓÚÑáéíóúñ ]+$", nombre):
            raise ValidationError("El nombre del dueño debe contener solo letras y espacios.")

        return nombre

    def clean_dueno_email(self):
        email = (self.cleaned_data.get("dueno_email") or "").strip().lower()
        if not email:
            raise ValidationError("Debe ingresar el correo del dueño.")

        qs = Paciente.objects.filter(dueno_email__iexact=email)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("Este correo ya está registrado para otro paciente.")

        return email

    def clean_dueno_telefono(self):
        telefono = (self.cleaned_data.get("dueno_telefono") or "").strip()
        telefono = re.sub(r"\s+", " ", telefono)

        solo_numeros = re.sub(r"\D", "", telefono)
        if len(solo_numeros) == 9 and solo_numeros.startswith("9"):
            telefono = f"+56 9 {solo_numeros[1:]}"

        patron = r"^\+56 9 \d{8}$"
        if not re.match(patron, telefono):
            raise ValidationError("El teléfono debe tener el formato: +56 9 12345678 (8 dígitos).")

        qs = Paciente.objects.filter(dueno_telefono=telefono)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("Este número de teléfono ya está registrado para otro paciente.")

        return telefono


class BuscarPacienteForm(forms.Form):
    q = forms.CharField(
        label="Nombre / Dueño / RUT",
        required=False,
        widget=forms.TextInput(
            attrs={"placeholder": "Nombre de mascota, dueño o RUT..."}
        ),
    )
    fecha_desde = forms.DateField(
        label="Desde fecha de registro",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    fecha_hasta = forms.DateField(
        label="Hasta fecha de registro",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
