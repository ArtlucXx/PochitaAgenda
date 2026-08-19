# core/admin.py
"""Base de administración compartida para los modelos con auditoría."""

from django.contrib import admin

CAMPOS_AUDITORIA = ("creado_por", "creado_en", "actualizado_por", "actualizado_en")


class AuditModelAdmin(admin.ModelAdmin):
    """ModelAdmin para modelos que heredan de ``core.models.AuditModel``."""

    readonly_fields = CAMPOS_AUDITORIA

    def save_model(self, request, obj, form, change):
        if not obj.pk:
            obj.creado_por = request.user
        obj.actualizado_por = request.user
        super().save_model(request, obj, form, change)
