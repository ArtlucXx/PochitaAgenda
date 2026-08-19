# agenda/admin.py
from django.contrib import admin

from core.admin import CAMPOS_AUDITORIA, AuditModelAdmin

from .models import (
    DisponibilidadVeterinario,
    BloqueAtencion,
    AlertaCancelacion,
    Cita,
)


@admin.register(DisponibilidadVeterinario)
class DisponibilidadVeterinarioAdmin(AuditModelAdmin):
    list_display = (
        "veterinario",
        "fecha",
        "hora_inicio",
        "hora_fin",
        "duracion_bloque",
        "disponible",
    ) + CAMPOS_AUDITORIA
    list_filter = ("fecha", "veterinario", "disponible")
    search_fields = (
        "veterinario__username",
        "veterinario__first_name",
        "veterinario__last_name",
    )


@admin.register(BloqueAtencion)
class BloqueAtencionAdmin(AuditModelAdmin):
    list_display = (
        "fecha",
        "hora_inicio",
        "hora_fin",
        "disponibilidad",
        "estado",
        "paciente",
    ) + CAMPOS_AUDITORIA
    list_filter = ("estado", "fecha", "disponibilidad__veterinario")
    search_fields = ("paciente__nombre", "disponibilidad__veterinario__username")


@admin.register(AlertaCancelacion)
class AlertaCancelacionAdmin(AuditModelAdmin):
    list_display = (
        "veterinario",
        "fecha_cancelacion",
        "motivo",
        "notificada",
    ) + CAMPOS_AUDITORIA
    list_filter = ("notificada", "fecha_cancelacion")
    search_fields = ("motivo", "veterinario__username")


@admin.register(Cita)
class CitaAdmin(AuditModelAdmin):
    list_display = ("paciente", "fecha") + CAMPOS_AUDITORIA
