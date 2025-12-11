# agenda/forms.py
from django import forms
from django.contrib.auth import get_user_model

from .models import DisponibilidadVeterinario
from pacientes.models import Paciente

User = get_user_model()


# ==========================
#  FORM: REGISTRAR DISPONIBILIDAD (HU008, HU012)
# ==========================
class DisponibilidadForm(forms.ModelForm):
    class Meta:
        model = DisponibilidadVeterinario
        fields = ["fecha", "hora_inicio", "hora_fin", "duracion_bloque"]
        widgets = {
            "fecha": forms.DateInput(
                attrs={"type": "date", "class": "pixel-input-fecha"}
            ),
            "hora_inicio": forms.TimeInput(
                attrs={"type": "time", "class": "pixel-input-hora"}
            ),
            "hora_fin": forms.TimeInput(
                attrs={"type": "time", "class": "pixel-input-hora"}
            ),
            "duracion_bloque": forms.NumberInput(
                attrs={
                    "min": 10,
                    "max": 120,
                    "step": 5,
                    "class": "pixel-input-num",
                }
            ),
        }

    def clean(self):
        cleaned = super().clean()
        hora_inicio = cleaned.get("hora_inicio")
        hora_fin = cleaned.get("hora_fin")
        duracion = cleaned.get("duracion_bloque")

        if hora_inicio and hora_fin and hora_inicio >= hora_fin:
            self.add_error(
                "hora_fin",
                "La hora de término debe ser mayor a la de inicio.",
            )

        if duracion and duracion <= 0:
            self.add_error(
                "duracion_bloque",
                "La duración debe ser mayor que 0 minutos.",
            )

        return cleaned


# ==========================
#  FORM: BUSCAR DISPONIBILIDAD (HU001, HU002)
# ==========================
class BuscarDisponibilidadForm(forms.Form):
    fecha = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
        label="Fecha",
    )

    veterinario = forms.ModelChoiceField(
        queryset=User.objects.none(),
        required=False,
        label="Veterinario",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        qs_vets = User.objects.filter(
            groups__name="Veterinario"
        ).order_by("first_name", "last_name", "username")

        self.fields["veterinario"].queryset = qs_vets
        self.fields["veterinario"].empty_label = "Todos los veterinarios"


# ==========================
#  FORM: AGENDAR CITA (HU002, HU003)
# ==========================
class AgendarCitaForm(forms.Form):
    paciente = forms.ModelChoiceField(
        label="Paciente",
        queryset=Paciente.objects.none(),   # **IMPORTANTE**: vacío aquí
        widget=forms.Select(attrs={"class": "pixel-select-paciente"}),
    )

    motivo = forms.CharField(
        label="Motivo de la consulta",
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "placeholder": "Describa brevemente el motivo de la consulta...",
                "class": "pixel-textarea",
            }
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Aquí recién usamos order_by, y con el nombre CORRECTO del campo
        self.fields["paciente"].queryset = (
            Paciente.objects.filter(activo=True)
            .order_by("dueno_nombre", "nombre")
        )


# ==========================
#  FORM: CANCELAR CITA (HU004, HU011)
# ==========================
class CancelarCitaForm(forms.Form):
    motivo_cancelacion = forms.CharField(
        label="Motivo de la cancelación",
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "placeholder": "Explique por qué se cancela la cita...",
                "class": "pixel-textarea-cancelar",
            }
        ),
    )
