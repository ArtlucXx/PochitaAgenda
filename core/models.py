# core/models.py
from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()

class AuditModel(models.Model):
    creado_por = models.ForeignKey(
        User,
        null=True, blank=True,
        related_name="%(class)s_creados",
        on_delete=models.SET_NULL
    )
    actualizado_por = models.ForeignKey(
        User,
        null=True, blank=True,
        related_name="%(class)s_actualizados",
        on_delete=models.SET_NULL
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True  # NO crea tabla propia
