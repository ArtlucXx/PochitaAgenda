# agenda/queries.py
"""Consultas reutilizables sobre los modelos de la agenda."""

from .models import AlertaCancelacion, BloqueAtencion

ESTADOS_AFECTADOS = ["cancelado", "bloqueado"]


def bloques(con_paciente=True, **filtros):
    """Bloques de atención con sus relaciones precargadas y orden cronológico."""
    relacionados = ["disponibilidad", "disponibilidad__veterinario"]
    if con_paciente:
        relacionados.append("paciente")

    return (
        BloqueAtencion.objects.filter(**filtros)
        .select_related(*relacionados)
        .order_by("fecha", "hora_inicio")
    )


def filtrar_por_veterinario(queryset, request):
    """Restringe un queryset de bloques al veterinario autenticado (rol VETERINARIO)."""
    if request.GET.get("rol") == "VETERINARIO" and request.user.is_authenticated:
        return queryset.filter(disponibilidad__veterinario=request.user)
    return queryset


def bloque_con_veterinario(bloque_id):
    """Un bloque con la disponibilidad y el veterinario precargados."""
    return BloqueAtencion.objects.select_related(
        "disponibilidad", "disponibilidad__veterinario"
    ).filter(id=bloque_id)


def alertas():
    """Alertas de cancelación con sus relaciones precargadas."""
    return (
        AlertaCancelacion.objects
        .select_related("veterinario", "disponibilidad")
        .prefetch_related("bloques_afectados")
        .order_by("-id")
    )
