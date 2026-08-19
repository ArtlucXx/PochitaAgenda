"""Datos de apoyo para las pruebas de la app agenda."""

from datetime import time

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone

from agenda.models import BloqueAtencion, DisponibilidadVeterinario

User = get_user_model()

PASSWORD = "clave-super-secreta"


def crear_usuario(username="vet", grupo=None, **kwargs):
    user = User.objects.create_user(username=username, password=PASSWORD, **kwargs)
    if grupo:
        user.groups.add(Group.objects.get_or_create(name=grupo)[0])
    return user


def crear_veterinario(username="vet", **kwargs):
    return crear_usuario(username=username, grupo="Veterinario", **kwargs)


def crear_recepcionista(username="recepcion", **kwargs):
    return crear_usuario(username=username, grupo="Recepcionista", **kwargs)


def crear_disponibilidad(veterinario=None, fecha=None, **kwargs):
    datos = {
        "hora_inicio": time(9, 0),
        "hora_fin": time(10, 0),
        "duracion_bloque": 30,
    }
    datos.update(kwargs)
    return DisponibilidadVeterinario.objects.create(
        veterinario=veterinario,
        fecha=fecha or timezone.localdate(),
        **datos,
    )


def crear_bloque(disponibilidad=None, **kwargs):
    datos = {
        "hora_inicio": time(9, 0),
        "hora_fin": time(9, 30),
        "estado": "disponible",
    }
    datos.update(kwargs)
    if disponibilidad is None:
        disponibilidad = crear_disponibilidad()
    datos.setdefault("fecha", disponibilidad.fecha)
    return BloqueAtencion.objects.create(disponibilidad=disponibilidad, **datos)
