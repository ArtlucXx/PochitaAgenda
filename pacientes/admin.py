# pacientes/admin.py
from django.contrib import admin
from .models import Paciente


@admin.register(Paciente)
class PacienteAdmin(admin.ModelAdmin):
    """
    Configuración del panel de administración para Paciente.
    Adaptado a los campos reales del modelo:
    nombre, especie, raza, dueno_nombre, dueno_telefono, dueno_email,
    rut_dueno, fecha_registro, activo, etc.
    """

    list_display = (
        "nombre",
        "especie",
        "raza",
        "dueno_nombre",
        "dueno_telefono",
        "rut_dueno",
        "fecha_registro",
        "activo",
    )

    list_filter = (
        "especie",
        "activo",
        "fecha_registro",
    )

    search_fields = (
        "nombre",
        "raza",
        "dueno_nombre",
        "rut_dueno",
        "dueno_telefono",
        "dueno_email",
    )

    ordering = ("-fecha_registro",)

    # IMPORTANTE: nada de readonly_fields con campos que no existen
    readonly_fields = ()
