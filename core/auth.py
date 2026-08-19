# core/auth.py
"""Helpers de autenticación y autorización compartidos por las apps."""

from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect


def modo_demo(request):
    """Modo demostración: sólo si está habilitado y no hay sesión iniciada."""
    return bool(getattr(settings, "DEMO_MODE", False)) and not request.user.is_authenticated


def acceso_lectura(view):
    """Permite el acceso a usuarios autenticados o, si DEMO_MODE está activo, anónimos."""

    @wraps(view)
    def _wrapped(request, *args, **kwargs):
        if request.user.is_authenticated or modo_demo(request):
            return view(request, *args, **kwargs)

        messages.error(request, "Debe iniciar sesión para acceder a esta sección.")
        return redirect("agenda:login")

    return _wrapped


def es_recepcionista(user):
    return user.is_superuser or user.groups.filter(name="Recepcionista").exists()


def es_veterinario(user):
    return user.groups.filter(name="Veterinario").exists()


def puede_gestionar_bloque(user, bloque):
    """Sólo recepción o el veterinario dueño del bloque pueden modificarlo."""
    if es_recepcionista(user):
        return True

    disponibilidad = bloque.disponibilidad
    return bool(disponibilidad and disponibilidad.veterinario_id == user.id)
