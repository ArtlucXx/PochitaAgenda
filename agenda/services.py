# agenda/services.py
"""Operaciones de negocio compartidas por las vistas de la agenda."""

from .models import AlertaCancelacion, BloqueAtencion, DisponibilidadVeterinario


def crear_disponibilidad(veterinario, fecha, hora_inicio, hora_fin, duracion_bloque,
                         reutilizar=False):
    """
    Crea una disponibilidad con sus bloques de atención.

    Con ``reutilizar=True`` reutiliza la disponibilidad y los bloques que ya
    existan (usado en el modo demostración).
    """
    if reutilizar:
        disponibilidad, _ = DisponibilidadVeterinario.objects.get_or_create(
            veterinario=veterinario,
            fecha=fecha,
            hora_inicio=hora_inicio,
            defaults={
                "hora_fin": hora_fin,
                "duracion_bloque": duracion_bloque,
                "disponible": True,
            },
        )
    else:
        disponibilidad = DisponibilidadVeterinario.objects.create(
            veterinario=veterinario,
            fecha=fecha,
            hora_inicio=hora_inicio,
            hora_fin=hora_fin,
            duracion_bloque=duracion_bloque,
            disponible=True,
        )

    generar_bloques(disponibilidad, reutilizar=reutilizar)
    return disponibilidad


def crear_disponibilidad_desde_form(form, veterinario):
    """Crea la disponibilidad y sus bloques a partir de un ``DisponibilidadForm``."""
    return crear_disponibilidad(
        veterinario=veterinario,
        fecha=form.cleaned_data["fecha"],
        hora_inicio=form.cleaned_data["hora_inicio"],
        hora_fin=form.cleaned_data["hora_fin"],
        duracion_bloque=form.cleaned_data["duracion_bloque"],
    )


def generar_bloques(disponibilidad, reutilizar=False):
    """Crea los bloques de atención de una disponibilidad."""
    bloques = []
    for datos in disponibilidad.generar_bloques():
        if reutilizar:
            bloque, _ = BloqueAtencion.objects.get_or_create(
                disponibilidad=disponibilidad,
                fecha=disponibilidad.fecha,
                hora_inicio=datos["hora_inicio"],
                defaults={
                    "hora_fin": datos["hora_fin"],
                    "estado": "disponible",
                },
            )
        else:
            bloque = BloqueAtencion.objects.create(
                disponibilidad=disponibilidad,
                fecha=disponibilidad.fecha,
                hora_inicio=datos["hora_inicio"],
                hora_fin=datos["hora_fin"],
                estado="disponible",
            )
        bloques.append(bloque)
    return bloques


def bloquear_bloque(bloque, motivo_extra="", crear_alerta=True):
    """Bloquea un bloque de atención y genera la alerta HU005."""
    _cambiar_estado(bloque, "bloqueado", lambda: bloque.bloquear())
    if crear_alerta:
        crear_alerta_segura(bloque, tipo="bloqueado", motivo_extra=motivo_extra)


def cancelar_bloque(bloque, motivo="", crear_alerta=True):
    """Cancela un bloque de atención y genera la alerta HU005."""
    _cambiar_estado(bloque, "cancelado", lambda: bloque.cancelar(motivo=motivo),
                    motivo=motivo)
    if crear_alerta:
        crear_alerta_segura(bloque, tipo="cancelado", motivo_extra=motivo)


def _cambiar_estado(bloque, estado, accion, motivo=""):
    """
    Aplica la transición de estado del modelo y, si esta no es válida
    (por ejemplo cancelar un bloque no agendado), fuerza el estado.
    """
    try:
        accion()
    except Exception:
        bloque.estado = estado
        if motivo:
            bloque.motivo = motivo
        bloque.save()


def crear_alerta_segura(bloque, tipo, motivo_extra=""):
    """Igual que ``crear_alerta_desde_bloque`` pero nunca propaga errores."""
    try:
        return crear_alerta_desde_bloque(bloque, tipo=tipo, motivo_extra=motivo_extra)
    except Exception:
        return None


def crear_alerta_desde_bloque(bloque, tipo="bloqueado", motivo_extra=""):
    """
    Crea una alerta HU005 asociando el bloque afectado.

    Se adapta dinámicamente a los campos reales de AlertaCancelacion,
    así no revienta si el modelo tiene otros nombres u opcionales.
    """
    disponibilidad = getattr(bloque, "disponibilidad", None)
    veterinario = getattr(disponibilidad, "veterinario", None) if disponibilidad else None

    campos = {f.name for f in AlertaCancelacion._meta.fields}
    m2m = {f.name for f in AlertaCancelacion._meta.many_to_many}

    data = {}

    if "veterinario" in campos:
        data["veterinario"] = veterinario

    if "disponibilidad" in campos:
        data["disponibilidad"] = disponibilidad

    if "tipo" in campos:
        data["tipo"] = tipo

    texto = f"Bloque {tipo}"
    if motivo_extra:
        texto += f" · {motivo_extra}"

    for campo_texto in ("motivo", "descripcion", "detalle"):
        if campo_texto in campos:
            data[campo_texto] = texto
            break

    alerta = AlertaCancelacion.objects.create(**data)

    if "bloques_afectados" in m2m:
        try:
            alerta.bloques_afectados.add(bloque)
        except Exception:
            pass

    return alerta
