# agenda/admin.py
from django.contrib import admin
from .models import (
    DisponibilidadVeterinario,
    BloqueAtencion,
    AlertaCancelacion,
    Cita,
)


@admin.register(DisponibilidadVeterinario)
class DisponibilidadVeterinarioAdmin(admin.ModelAdmin):
    list_display = (
        "veterinario",
        "fecha",
        "hora_inicio",
        "hora_fin",
        "duracion_bloque",
        "disponible",
        "creado_por",
        "creado_en",
        "actualizado_por",
        "actualizado_en",
    )
    list_filter = ("fecha", "veterinario", "disponible")
    search_fields = (
        "veterinario__username",
        "veterinario__first_name",
        "veterinario__last_name",
    )
    readonly_fields = ("creado_por", "creado_en", "actualizado_por", "actualizado_en")

    def save_model(self, request, obj, form, change):
        if not obj.pk:
            obj.creado_por = request.user
        obj.actualizado_por = request.user
        super().save_model(request, obj, form, change)


@admin.register(BloqueAtencion)
class BloqueAtencionAdmin(admin.ModelAdmin):
    list_display = (
        "fecha",
        "hora_inicio",
        "hora_fin",
        "disponibilidad",
        "estado",
        "paciente",
        "creado_por",
        "creado_en",
        "actualizado_por",
        "actualizado_en",
    )
    list_filter = ("estado", "fecha", "disponibilidad__veterinario")
    search_fields = ("paciente__nombre", "disponibilidad__veterinario__username")
    readonly_fields = ("creado_por", "creado_en", "actualizado_por", "actualizado_en")

    def save_model(self, request, obj, form, change):
        if not obj.pk:
            obj.creado_por = request.user
        obj.actualizado_por = request.user
        super().save_model(request, obj, form, change)


@admin.register(AlertaCancelacion)
class AlertaCancelacionAdmin(admin.ModelAdmin):
    list_display = (
        "veterinario",
        "fecha_cancelacion",
        "motivo",
        "notificada",
        "creado_por",
        "creado_en",
        "actualizado_por",
        "actualizado_en",
    )
    list_filter = ("notificada", "fecha_cancelacion")
    search_fields = ("motivo", "veterinario__username")
    readonly_fields = ("creado_por", "creado_en", "actualizado_por", "actualizado_en")

    def save_model(self, request, obj, form, change):
        if not obj.pk:
            obj.creado_por = request.user
        obj.actualizado_por = request.user
        super().save_model(request, obj, form, change)


@admin.register(Cita)
class CitaAdmin(admin.ModelAdmin):
    list_display = (
        "paciente",
        "fecha",
        "creado_por",
        "creado_en",
        "actualizado_por",
        "actualizado_en",
    )
    readonly_fields = ("creado_por", "creado_en", "actualizado_por", "actualizado_en")

    def save_model(self, request, obj, form, change):
        if not obj.pk:
            obj.creado_por = request.user
        obj.actualizado_por = request.user
        super().save_model(request, obj, form, change)
