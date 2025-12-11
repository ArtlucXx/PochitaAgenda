from django.db import models
from django.core.validators import RegexValidator


class Paciente(models.Model):
    nombre = models.CharField("Nombre de la mascota", max_length=100)
    especie = models.CharField("Tipo de animal", max_length=50)
    raza = models.CharField("Raza", max_length=80, blank=True)

    # Puede quedar como opcional para los registros antiguos
    fecha_nacimiento = models.DateField(
        "Fecha de nacimiento",
        null=True,
        blank=True,
    )

    # 🔹 RUT del dueño, lo dejamos nullable para no romper los registros viejos
    rut_dueno = models.CharField(
        "RUT del dueño",
        max_length=12,
        unique=True,
        null=True,
        blank=True,
    )

    dueno_nombre = models.CharField("Nombre del dueño", max_length=120)

    dueno_email = models.EmailField(
        "Correo electrónico del dueño",
        max_length=254,
        blank=True,
        null=True,
        unique=True,
    )

    telefono_validator = RegexValidator(
        regex=r'^\+56 9 \d{8}$',
        message="El teléfono debe tener el formato +56 9 12345678 (8 dígitos finales).",
    )

    dueno_telefono = models.CharField(
        "Teléfono de contacto",
        max_length=16,
        blank=True,
        null=True,
        unique=True,
        validators=[telefono_validator],
    )

    fecha_registro = models.DateTimeField("Fecha de registro", auto_now_add=True)
    activo = models.BooleanField("Activo", default=True)

    class Meta:
        ordering = ["dueno_nombre", "nombre"]

    def __str__(self):
        return f"{self.nombre} ({self.especie})"
