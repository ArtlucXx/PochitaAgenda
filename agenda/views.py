# agenda/views.py

import random
from datetime import timedelta, time

from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.views.decorators.cache import never_cache
from django.utils import timezone
from django.contrib.auth import get_user_model

from core.utils import combinar_fecha_hora
from pacientes.models import Paciente

from . import queries, services
from .models import BloqueAtencion, Cita
from .forms import (
    DisponibilidadForm,
    BuscarDisponibilidadForm,
    AgendarCitaForm,
    CancelarCitaForm,
)

User = get_user_model()


# ==============================================================  
#  MAPEO DE HISTORIAS DE USUARIO (HU) CON ESTE MÓDULO
#
#  RECEPCIONISTA
#   HU001: Ver disponibilidad de veterinario
#          -> buscar_disponibilidad()
#   HU002: Agendar hora de atención
#          -> buscar_disponibilidad(), agendar_cita()
#   HU003: Crear la ficha del paciente
#          -> se implementa en la app `pacientes`
#   HU004: Cancelar una hora de atención
#          -> cancelar_cita()
#   HU005: Alerta cuando el veterinario cancela un horario
#          -> listar_alertas(), modelo AlertaCancelacion
#   HU006: Replanificar horas de atención
#          -> replanificar_horarios()
#   HU007: Cambiar disponibilidad de veterinario
#          -> gestionar_disponibilidad(), bloquear_bloque(), liberar_bloque()
#
#  VETERINARIO
#   HU008: Ingreso de horario de disponibilidad
#          -> registrar_disponibilidad(), crear_disponibilidad_demo()
#   HU009: Registro en la ficha del paciente
#          -> se implementa en la app `pacientes`
#   HU010: Consultar datos de los pacientes
#          -> se implementa en la app `pacientes`
#   HU011: Cancelar horarios asignados (bloquear bloques)
#          -> bloquear_bloque(), gestionar_disponibilidad()
#   HU012: Cambio de disponibilidad (agregar / quitar bloques)
#          -> modificar_disponibilidad()
#   HU013: Creación de receta médica
#          -> FUTURO
# ==============================================================


# ==========================
#  LOGIN REAL
# ==========================
@never_cache
def login_view(request):
    """
    Pantalla de inicio de sesión.

    - Selección de rol (Recepcionista / Veterinario) antes de autenticarse.
    - Valida que el usuario pertenezca al grupo correspondiente.
    """

    storage = messages.get_messages(request)
    list(storage)

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        role = request.POST.get("role", "").upper()

        context = {"selected_role": role}

        def error(mensaje):
            messages.error(request, mensaje)
            return render(request, "agenda/login.html", context)

        if not username or not password:
            return error("Debe ingresar usuario y contraseña.")

        user = authenticate(request, username=username, password=password)

        if user is None:
            return error("Usuario o contraseña incorrectos.")

        grupo_requerido = {
            "RECEPCIONISTA": "Recepcionista",
            "VETERINARIO": "Veterinario",
        }.get(role)

        if grupo_requerido and not user.groups.filter(name=grupo_requerido).exists():
            return error(f"Este usuario no pertenece al perfil {grupo_requerido}.")

        login(request, user)

        if role in ("RECEPCIONISTA", "VETERINARIO"):
            panel_url = f"{reverse('agenda:inicio')}?rol={role}"
        else:
            panel_url = reverse("agenda:inicio")

        return redirect(panel_url)

    context = {"selected_role": request.GET.get("rol", "")}
    return render(request, "agenda/login.html", context)


# ==========================
#  LOGOUT
# ==========================
@never_cache
def logout_view(request):
    logout(request)
    return redirect("agenda:login")


# ==========================
#  MODO DEMO
# ==========================
@never_cache
def demo_login(request):
    """
    Acceso rápido en modo demostración.
    """
    if request.user.is_authenticated:
        logout(request)

    panel_url = f"{reverse('agenda:inicio')}?rol=RECEPCIONISTA"
    return redirect(panel_url)


def es_modo_demo(request):
    return not request.user.is_authenticated


def rechazar_modo_demo(request, mensaje, solo_post=False):
    """
    Si la petición corre en modo demostración, avisa y devuelve la redirección
    al login. Devuelve ``None`` cuando la acción sí está permitida.
    """
    if solo_post and request.method != "POST":
        return None
    if not es_modo_demo(request):
        return None

    messages.error(request, mensaje)
    return redirect("agenda:login")


def preparar_datos_demo(request):
    """Genera disponibilidad y citas de ejemplo cuando se navega en modo demo."""
    if not es_modo_demo(request):
        return None

    crear_disponibilidad_demo()
    return asignar_citas_por_paciente()


def contexto(request, **extra):
    """Contexto común de las plantillas de la agenda."""
    datos = {"modo_demo": es_modo_demo(request)}
    datos.update(extra)
    return datos


# ==========================
#  DISPONIBILIDAD DEMO AUTO
# ==========================
def crear_disponibilidad_demo():
    """
    Crea (o reutiliza) disponibilidad y bloques de atención para HOY.
    Solo para modo demo.
    """
    hoy = timezone.localdate()

    vets = User.objects.filter(groups__name="Veterinario").distinct()
    if not vets.exists():
        vets = User.objects.filter(username__in=["pepe", "jose"])

    if not vets.exists():
        return

    for vet in vets:
        services.crear_disponibilidad(
            veterinario=vet,
            fecha=hoy,
            hora_inicio=time(9, 0),
            hora_fin=time(17, 0),
            duracion_bloque=30,
            reutilizar=True,
        )


# ==========================
#  ASIGNAR CITAS POR PACIENTE (DEMO/TEST)
# ==========================
def asignar_citas_por_paciente():
    """
    Asigna automáticamente citas para que cada paciente tenga 1 hora,
    mientras existan bloques disponibles.
    """
    total_pacientes = Paciente.objects.count()
    if total_pacientes == 0:
        return {"total_pacientes": 0, "pacientes_con_cita": 0}

    pacientes_con_cita_qs = Paciente.objects.filter(citas__isnull=False).distinct()
    pacientes_con_cita = pacientes_con_cita_qs.count()

    def resultado():
        return {
            "total_pacientes": total_pacientes,
            "pacientes_con_cita": pacientes_con_cita,
        }

    if pacientes_con_cita >= total_pacientes:
        return resultado()

    pacientes_sin_cita = list(
        Paciente.objects.exclude(id__in=pacientes_con_cita_qs.values("id"))
    )

    if not pacientes_sin_cita:
        return resultado()

    bloques = list(queries.bloques(estado="disponible"))

    if not bloques:
        return resultado()

    random.shuffle(pacientes_sin_cita)

    for paciente, bloque in zip(pacientes_sin_cita, bloques):
        Cita.objects.create(
            paciente=paciente,
            fecha=combinar_fecha_hora(bloque.fecha, bloque.hora_inicio),
        )

        bloque.estado = "agendado"
        bloque.paciente = paciente
        bloque.motivo = "Cita generada automáticamente en base a la carga de pacientes."
        bloque.save()

        pacientes_con_cita += 1
        if pacientes_con_cita >= total_pacientes:
            break

    return resultado()


# ==========================
#  PANEL PRINCIPAL
# ==========================
@never_cache
def inicio(request):
    """
    Panel principal tipo hub.
    """
    usuario = request.user if request.user.is_authenticated else None

    rol_param = request.GET.get("rol")
    if rol_param in ("RECEPCIONISTA", "VETERINARIO"):
        rol = rol_param
    else:
        rol = "DEMO"

    resultado = preparar_datos_demo(request)
    if resultado is not None:
        total_pacientes = resultado["total_pacientes"]
        pacientes_con_cita = resultado["pacientes_con_cita"]
    else:
        total_pacientes = Paciente.objects.count()
        pacientes_con_cita = Cita.objects.values("paciente").distinct().count()

    en_descanso = False
    descanso_fin = None
    descanso_fin_iso = None

    if total_pacientes > 0 and pacientes_con_cita >= total_pacientes:
        en_descanso = True
        descanso_fin = timezone.now() + timedelta(hours=2)
        descanso_fin_iso = descanso_fin.isoformat()
        messages.info(
            request,
            "Todos los pacientes tienen hora asignada. "
            "Los veterinarios se encuentran en descanso por 2 horas.",
        )

    return render(
        request,
        "agenda/inicio.html",
        contexto(
            request,
            usuario=usuario,
            rol=rol,
            en_descanso=en_descanso,
            descanso_fin=descanso_fin,
            descanso_fin_iso=descanso_fin_iso,
        ),
    )


# ==========================
#  DISPONIBILIDAD (VETERINARIO)
# ==========================
def registrar_disponibilidad(request):
    """
    Registrar disponibilidad de un veterinario (crea NUEVOS bloques).
    """
    usuario = request.user if request.user.is_authenticated else None

    rechazo = rechazar_modo_demo(
        request,
        "Esta acción no está permitida en modo demostración. "
        "Inicie sesión con un usuario autorizado para registrar disponibilidad.",
        solo_post=True,
    )
    if rechazo:
        return rechazo

    if request.method == "POST":
        form = DisponibilidadForm(request.POST)
        if form.is_valid():
            services.crear_disponibilidad_desde_form(form, veterinario=usuario)

            messages.success(
                request,
                "La disponibilidad se registró correctamente y se generaron los bloques de atención.",
            )
            return redirect("agenda:registrar_disponibilidad")
    else:
        form = DisponibilidadForm()

    return render(
        request,
        "agenda/registrar_disponibilidad.html",
        contexto(request, form=form),
    )


# ==========================
#  DISPONIBILIDAD (RECEPCIONISTA)
# ==========================
def buscar_disponibilidad(request):
    """
    HU001 / HU002 – Consulta de disponibilidad (Recepcionista)
    """
    rol = request.GET.get("rol", "DEMO")

    preparar_datos_demo(request)

    form = BuscarDisponibilidadForm(request.GET or None)

    bloques = queries.bloques()

    if form.is_valid():
        fecha = form.cleaned_data.get("fecha")
        veterinario = form.cleaned_data.get("veterinario")

        if fecha:
            bloques = bloques.filter(fecha=fecha)
        if veterinario:
            bloques = bloques.filter(disponibilidad__veterinario=veterinario)

    return render(
        request,
        "agenda/buscar_disponibilidad.html",
        contexto(request, form=form, bloques=bloques, rol=rol),
    )


# ==========================
#  CITAS – AGENDAR
# ==========================
def agendar_cita(request, bloque_id):
    """
    HU002 – Agendar hora de atención (Recepcionista)
    """
    bloque = get_object_or_404(BloqueAtencion, id=bloque_id)

    pacientes_qs = Paciente.objects.all().order_by("nombre")

    def construir_form(data=None):
        form = AgendarCitaForm(data)
        if "paciente" in form.fields:
            form.fields["paciente"].queryset = pacientes_qs
        return form

    rechazo = rechazar_modo_demo(
        request,
        "No se pueden agendar citas en modo demostración. "
        "Inicie sesión con un usuario autorizado.",
        solo_post=True,
    )
    if rechazo:
        return rechazo

    if request.method == "POST":
        form = construir_form(request.POST)

        if form.is_valid():
            paciente = form.cleaned_data["paciente"]
            motivo = form.cleaned_data["motivo"]
            usuario = request.user if request.user.is_authenticated else None

            if bloque.estado != "disponible":
                messages.error(
                    request,
                    "Este bloque ya no está disponible. Actualice la página y seleccione otro horario.",
                )
                return redirect("agenda:buscar_disponibilidad")

            bloque.agendar(paciente=paciente, motivo=motivo, usuario=usuario)

            messages.success(
                request,
                f"Cita agendada correctamente para {paciente.nombre} el {bloque.fecha} a las {bloque.hora_inicio}.",
            )
            return redirect("agenda:buscar_disponibilidad")
    else:
        form = construir_form()

    if not pacientes_qs.exists():
        messages.info(
            request,
            "No existen pacientes registrados. Primero debe crear un paciente.",
        )

    return render(
        request,
        "agenda/agendar_cita.html",
        contexto(request, bloque=bloque, form=form),
    )


# ==========================
#  CITAS – CANCELAR  (HU004 + ALERTA HU005)
# ==========================
def cancelar_cita(request, bloque_id):
    """
    HU004 – Cancelar una hora de atención (Recepcionista)
    + genera alerta HU005.
    """
    bloque = get_object_or_404(queries.bloque_con_veterinario(bloque_id))

    rechazo = rechazar_modo_demo(
        request,
        "No se pueden cancelar citas en modo demostración.",
        solo_post=True,
    )
    if rechazo:
        return rechazo

    if request.method == "POST":
        form = CancelarCitaForm(request.POST)
        if form.is_valid():
            services.cancelar_bloque(
                bloque,
                motivo=form.cleaned_data["motivo_cancelacion"],
            )

            messages.success(
                request,
                "La cita fue cancelada correctamente y se generó la alerta.",
            )
            return redirect("agenda:buscar_disponibilidad")
    else:
        form = CancelarCitaForm()

    return render(
        request,
        "agenda/cancelar_cita.html",
        contexto(request, bloque=bloque, form=form),
    )


# ==========================
#  HU005 – LISTAR ALERTAS  (CON BACKFILL)
# ==========================
def listar_alertas(request):
    """
    HU005 – Sistema de Alertas (Recepcionista)

    Muestra alertas reales.
    Si no hay alertas pero existen bloques cancelados/bloqueados,
    crea alertas automáticamente a partir de esos bloques.
    """
    rol = request.GET.get("rol", "RECEPCIONISTA")

    alertas = queries.alertas()

    # ✅ BACKFILL SIEMPRE (no solo demo)
    if not alertas.exists():
        bloques_afectados = queries.bloques(
            con_paciente=False,
            estado__in=queries.ESTADOS_AFECTADOS,
        ).order_by("-fecha", "-hora_inicio")

        for bloque in bloques_afectados:
            services.crear_alerta_segura(
                bloque,
                tipo=bloque.estado,
                motivo_extra=bloque.motivo or "",
            )

        alertas = queries.alertas()

    return render(
        request,
        "agenda/listar_alertas.html",
        contexto(request, alertas=alertas, rol=rol),
    )


# ==========================
#  LISTAR CITAS
# ==========================
def listar_citas(request):
    """
    Listado de citas agendadas.

    - Recepción: ve todas las citas.
    - Veterinario: “Mis citas” -> sólo las suyas.
    """
    citas = queries.filtrar_por_veterinario(
        queries.bloques(estado="agendado"), request
    )

    return render(
        request,
        "agenda/listar_citas.html",
        contexto(request, citas=citas, rol=request.GET.get("rol")),
    )


# ==========================
#  GESTIONAR DISPONIBILIDAD
# ==========================
def gestionar_disponibilidad(request):
    """
    Gestión de bloques de atención.

    - Recepción: puede ver todos los bloques.
    - Veterinario: sólo ve sus propios bloques.
    """
    bloques = queries.filtrar_por_veterinario(
        queries.bloques(con_paciente=False), request
    )

    return render(
        request,
        "agenda/gestionar_disponibilidad.html",
        contexto(request, bloques=bloques, rol=request.GET.get("rol")),
    )


# ==========================
#  BLOQUEAR BLOQUE  (HU007/HU011 + ALERTA HU005)
# ==========================
def bloquear_bloque(request, bloque_id):
    """
    HU007 / HU011 – Bloquear un bloque de atención
    + genera alerta HU005.
    """
    rechazo = rechazar_modo_demo(
        request, "No se pueden modificar bloques en modo demostración."
    )
    if rechazo:
        return rechazo

    bloque = get_object_or_404(queries.bloque_con_veterinario(bloque_id))

    services.bloquear_bloque(bloque, motivo_extra="Bloqueado por veterinario.")

    messages.success(request, "El bloque fue bloqueado correctamente.")
    return redirect("agenda:gestionar_disponibilidad")


# ==========================
#  LIBERAR BLOQUE  (HU007/HU012)
# ==========================
def liberar_bloque(request, bloque_id):
    """
    HU007 / HU012 – Liberar un bloque de atención.
    """
    rechazo = rechazar_modo_demo(
        request, "No se pueden modificar bloques en modo demostración."
    )
    if rechazo:
        return rechazo

    bloque = get_object_or_404(BloqueAtencion, id=bloque_id)

    if bloque.estado in queries.ESTADOS_AFECTADOS:
        bloque.estado = "disponible"
        bloque.save()
        messages.success(request, "El bloque fue marcado nuevamente como disponible.")
    else:
        messages.info(
            request,
            "El bloque ya estaba disponible o agendado. No se realizaron cambios.",
        )

    return redirect("agenda:gestionar_disponibilidad")


# ==========================
#  MODIFICAR DISPONIBILIDAD (HU012)
# ==========================
def modificar_disponibilidad(request):
    """
    HU012 – Cambio de disponibilidad (agregar / quitar bloques).
    """
    rechazo = rechazar_modo_demo(
        request, "No se puede modificar disponibilidad en modo demostración."
    )
    if rechazo:
        return rechazo

    if not request.user.is_authenticated:
        messages.error(request, "Debe iniciar sesión como veterinario.")
        return redirect("agenda:login")

    usuario = request.user

    bloques = queries.bloques(
        con_paciente=False,
        disponibilidad__veterinario=usuario,
        fecha__gte=timezone.localdate(),
    )

    if request.method == "POST":
        accion = request.POST.get("accion")

        if accion == "agregar":
            form = DisponibilidadForm(request.POST)
            if form.is_valid():
                services.crear_disponibilidad_desde_form(form, veterinario=usuario)

                messages.success(
                    request,
                    "Se agregaron nuevos bloques disponibles en tu agenda.",
                )
                return redirect("agenda:modificar_disponibilidad")

        elif accion == "quitar":
            ids = request.POST.getlist("bloques_seleccionados")
            if ids:
                seleccionados = BloqueAtencion.objects.filter(
                    id__in=ids,
                    disponibilidad__veterinario=usuario,
                )

                for bloque in seleccionados:
                    services.bloquear_bloque(
                        bloque,
                        motivo_extra="Bloqueado desde modificación de disponibilidad.",
                    )

                messages.success(
                    request,
                    "Los bloques seleccionados fueron bloqueados y ya no estarán disponibles.",
                )
                return redirect("agenda:modificar_disponibilidad")
            else:
                messages.info(request, "No se seleccionó ningún bloque para quitar.")

        form = DisponibilidadForm(request.POST)
    else:
        form = DisponibilidadForm()

    return render(
        request,
        "agenda/modificar_disponibilidad.html",
        contexto(request, form=form, bloques=bloques),
    )


# ==========================
#  REPLANIFICAR HORARIOS (HU006)
# ==========================
def replanificar_horarios(request):
    """
    HU006 – Replanificación de horarios.

    Muestra:
    - Bloqueado o cancelado con paciente asignado.
    """

    rol = request.GET.get("rol", "RECEPCIONISTA")

    preparar_datos_demo(request)

    bloques_afectados = queries.bloques(
        paciente__isnull=False,
        estado__in=queries.ESTADOS_AFECTADOS,
    )

    return render(
        request,
        "agenda/replanificar_horarios.html",
        contexto(request, bloques_afectados=bloques_afectados, rol=rol),
    )
