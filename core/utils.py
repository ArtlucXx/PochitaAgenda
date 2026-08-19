# core/utils.py
"""Utilidades compartidas entre las apps del proyecto."""

from datetime import datetime

from django.utils import timezone

SIN_VETERINARIO = "Veterinario sin asignar"


def nombre_usuario(usuario, fallback=SIN_VETERINARIO):
    """Nombre legible de un usuario (nombre completo, o username)."""
    if not usuario:
        return fallback
    return usuario.get_full_name() or usuario.username


def combinar_fecha_hora(fecha, hora):
    """Combina fecha y hora en un datetime con zona horaria."""
    dt = datetime.combine(fecha, hora)
    return timezone.make_aware(dt) if timezone.is_naive(dt) else dt
