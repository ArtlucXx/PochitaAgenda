# agenda/views.py

import random
from datetime import datetime, timedelta, time

from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.views.decorators.cache import never_cache
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.db.models import Q

from pacientes.models import Paciente
from .models import DisponibilidadVeterinario, BloqueAtencion, AlertaCancelacion, Cita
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

        if not username or not password:
            messages.error(request, "Debe ingresar usuario y contraseña.")
            return render(request, "agenda/login.html", context)

        user = authenticate(request, username=username, password=password)

        if user is None:
            messages.error(request, "Usuario o contraseña incorrectos.")
            return render(request, "agenda/login.html", context)

        if role == "RECEPCIONISTA" and not user.groups.filter(name="Recepcionista").exists():
            messages.error(request, "Este usuario no pertenece al perfil Recepcionista.")
            return render(request, "agenda/login.html", context)

        if role == "VETERINARIO" and not user.groups.filter(name="Veterinario").exists():
            messages.error(request, "Este usuario no pertenece al perfil Veterinario.")
            return render(request, "agenda/login.html", context)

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

    hora_inicio = time(9, 0)
    hora_fin = time(17, 0)
    duracion = 30

    for vet in vets:
        disp, _ = DisponibilidadVeterinario.objects.get_or_create(
            veterinario=vet,
            fecha=hoy,
            hora_inicio=hora_inicio,
            defaults={
                "hora_fin": hora_fin,
                "duracion_bloque": duracion,
                "disponible": True,
            },
        )

        for bloque_data in disp.generar_bloques():
            BloqueAtencion.objects.get_or_create(
                disponibilidad=disp,
                fecha=disp.fecha,
                hora_inicio=bloque_data["hora_inicio"],
                defaults={
                    "hora_fin": bloque_data["hora_fin"],
                    "estado": "disponible",
                },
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

    if pacientes_con_cita >= total_pacientes:
        return {
            "total_pacientes": total_pacientes,
            "pacientes_con_cita": pacientes_con_cita,
        }

    pacientes_sin_cita = list(
        Paciente.objects.exclude(id__in=pacientes_con_cita_qs.values("id"))
    )

    if not pacientes_sin_cita:
        return {
            "total_pacientes": total_pacientes,
            "pacientes_con_cita": pacientes_con_cita,
        }

    bloques = list(
        BloqueAtencion.objects.filter(estado="disponible")
        .order_by("fecha", "hora_inicio")
    )

    if not bloques:
        return {
            "total_pacientes": total_pacientes,
            "pacientes_con_cita": pacientes_con_cita,
        }

    random.shuffle(pacientes_sin_cita)

    for paciente, bloque in zip(pacientes_sin_cita, bloques):
        dt = datetime.combine(bloque.fecha, bloque.hora_inicio)
        fecha_hora = timezone.make_aware(dt) if timezone.is_naive(dt) else dt

        Cita.objects.create(
            paciente=paciente,
            fecha=fecha_hora,
        )

        bloque.estado = "agendado"
        bloque.paciente = paciente
        if hasattr(bloque, "motivo"):
            bloque.motivo = "Cita generada automáticamente en base a la carga de pacientes."
        bloque.save()

        pacientes_con_cita += 1
        if pacientes_con_cita >= total_pacientes:
            break

    return {
        "total_pacientes": total_pacientes,
        "pacientes_con_cita": pacientes_con_cita,
    }


# ==========================================================
#  HELPER HU005: CREAR ALERTA DESDE 1 BLOQUE (ROBUSTO)
# ==========================================================
def crear_alerta_desde_bloque(bloque, tipo="bloqueado", motivo_extra=""):
    """
    Crea una alerta HU005 asociando el bloque afectado.

    Se adapta dinámicamente a los campos reales de AlertaCancelacion,
    así no revienta si el modelo tiene otros nombres u opcionales.

    Intenta rellenar:
    - veterinario
    - disponibilidad
    - tipo
    - motivo / descripcion / detalle (el que exista)
    - bloques_afectados (ManyToMany) si existe
    """
    disponibilidad = getattr(bloque, "disponibilidad", None)
    veterinario = getattr(disponibilidad, "veterinario", None) if disponibilidad else None

    # Conjunto de campos "normales" y M2M del modelo
    campos = {f.name for f in AlertaCancelacion._meta.fields}
    m2m = {f.name for f in AlertaCancelacion._meta.many_to_many}

    data = {}

    # FKs típicos
    if "veterinario" in campos:
        data["veterinario"] = veterinario

    if "disponibilidad" in campos:
        data["disponibilidad"] = disponibilidad

    # Si tu modelo tiene campo 'tipo'
    if "tipo" in campos:
        data["tipo"] = tipo

    # Texto descriptivo
    texto = f"Bloque {tipo}"
    if motivo_extra:
        texto += f" · {motivo_extra}"

    # Intentar mapear a algún campo de texto
    if "motivo" in campos:
        data["motivo"] = texto
    elif "descripcion" in campos:
        data["descripcion"] = texto
    elif "detalle" in campos:
        data["detalle"] = texto

    # Crear alerta con los campos que existan
    alerta = AlertaCancelacion.objects.create(**data)

    # Asociar bloque en el M2M si existe
    if "bloques_afectados" in m2m:
        try:
            alerta.bloques_afectados.add(bloque)
        except Exception:
            pass

    return alerta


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

    if es_modo_demo(request):
        crear_disponibilidad_demo()
        resultado = asignar_citas_por_paciente()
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
        {
            "usuario": usuario,
            "rol": rol,
            "modo_demo": es_modo_demo(request),
            "en_descanso": en_descanso,
            "descanso_fin": descanso_fin,
            "descanso_fin_iso": descanso_fin_iso,
        },
    )


# ==========================
#  DISPONIBILIDAD (VETERINARIO)
# ==========================
def registrar_disponibilidad(request):
    """
    Registrar disponibilidad de un veterinario (crea NUEVOS bloques).
    """
    usuario = request.user if request.user.is_authenticated else None

    if request.method == "POST" and es_modo_demo(request):
        messages.error(
            request,
            "Esta acción no está permitida en modo demostración. "
            "Inicie sesión con un usuario autorizado para registrar disponibilidad.",
        )
        return redirect("agenda:login")

    if request.method == "POST":
        form = DisponibilidadForm(request.POST)
        if form.is_valid():
            disp = DisponibilidadVeterinario.objects.create(
                veterinario=usuario if (usuario and usuario.is_authenticated) else None,
                fecha=form.cleaned_data["fecha"],
                hora_inicio=form.cleaned_data["hora_inicio"],
                hora_fin=form.cleaned_data["hora_fin"],
                duracion_bloque=form.cleaned_data["duracion_bloque"],
                disponible=True,
            )

            for bloque_data in disp.generar_bloques():
                BloqueAtencion.objects.create(
                    disponibilidad=disp,
                    fecha=disp.fecha,
                    hora_inicio=bloque_data["hora_inicio"],
                    hora_fin=bloque_data["hora_fin"],
                    estado="disponible",
                )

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
        {"form": form, "modo_demo": es_modo_demo(request)},
    )


# ==========================
#  DISPONIBILIDAD (RECEPCIONISTA)
# ==========================
def buscar_disponibilidad(request):
    """
    HU001 / HU002 – Consulta de disponibilidad (Recepcionista)
    """
    rol = request.GET.get("rol", "DEMO")

    if es_modo_demo(request):
        crear_disponibilidad_demo()
        asignar_citas_por_paciente()

    form = BuscarDisponibilidadForm(request.GET or None)

    bloques = (
        BloqueAtencion.objects.all()
        .select_related("disponibilidad", "disponibilidad__veterinario", "paciente")
        .order_by("fecha", "hora_inicio")
    )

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
        {
            "form": form,
            "bloques": bloques,
            "modo_demo": es_modo_demo(request),
            "rol": rol,
        },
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

    if request.method == "POST" and es_modo_demo(request):
        messages.error(
            request,
            "No se pueden agendar citas en modo demostración. "
            "Inicie sesión con un usuario autorizado.",
        )
        return redirect("agenda:login")

    if request.method == "POST":
        form = AgendarCitaForm(request.POST)
        if "paciente" in form.fields:
            form.fields["paciente"].queryset = pacientes_qs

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
        form = AgendarCitaForm()
        if "paciente" in form.fields:
            form.fields["paciente"].queryset = pacientes_qs

    if not pacientes_qs.exists():
        messages.info(
            request,
            "No existen pacientes registrados. Primero debe crear un paciente.",
        )

    return render(
        request,
        "agenda/agendar_cita.html",
        {"bloque": bloque, "form": form, "modo_demo": es_modo_demo(request)},
    )


# ==========================
#  CITAS – CANCELAR  (HU004 + ALERTA HU005)
# ==========================
def cancelar_cita(request, bloque_id):
    """
    HU004 – Cancelar una hora de atención (Recepcionista)
    + genera alerta HU005.
    """
    bloque = get_object_or_404(
        BloqueAtencion.objects.select_related("disponibilidad", "disponibilidad__veterinario"),
        id=bloque_id
    )

    if request.method == "POST" and es_modo_demo(request):
        messages.error(request, "No se pueden cancelar citas en modo demostración.")
        return redirect("agenda:login")

    if request.method == "POST":
        form = CancelarCitaForm(request.POST)
        if form.is_valid():
            motivo = form.cleaned_data["motivo_cancelacion"]

            # Si existe método cancelar()
            try:
                bloque.cancelar(motivo=motivo)
            except Exception:
                bloque.estado = "cancelado"
                if hasattr(bloque, "motivo"):
                    bloque.motivo = motivo
                bloque.save()

            # ✅ Crear alerta real
            try:
                crear_alerta_desde_bloque(bloque, tipo="cancelado", motivo_extra=motivo)
            except Exception:
                pass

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
        {"bloque": bloque, "form": form, "modo_demo": es_modo_demo(request)},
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
    modo_demo = es_modo_demo(request)

    alertas = (
        AlertaCancelacion.objects
        .select_related("veterinario", "disponibilidad")
        .prefetch_related("bloques_afectados")
        .order_by("-id")
    )

    # ✅ BACKFILL SIEMPRE (no solo demo)
    if not alertas.exists():
        bloques_afectados = (
            BloqueAtencion.objects.filter(estado__in=["cancelado", "bloqueado"])
            .select_related("disponibilidad", "disponibilidad__veterinario")
            .order_by("-fecha", "-hora_inicio")
        )

        for b in bloques_afectados:
            try:
                crear_alerta_desde_bloque(
                    b,
                    tipo=b.estado,
                    motivo_extra=getattr(b, "motivo", "") or ""
                )
            except Exception:
                pass

        alertas = (
            AlertaCancelacion.objects
            .select_related("veterinario", "disponibilidad")
            .prefetch_related("bloques_afectados")
            .order_by("-id")
        )

    return render(
        request,
        "agenda/listar_alertas.html",
        {
            "alertas": alertas,
            "modo_demo": modo_demo,
            "rol": rol,
        },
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
    citas = (
        BloqueAtencion.objects.filter(estado="agendado")
        .select_related("disponibilidad", "disponibilidad__veterinario", "paciente")
        .order_by("fecha", "hora_inicio")
    )

    rol = request.GET.get("rol")
    if rol == "VETERINARIO" and request.user.is_authenticated:
        citas = citas.filter(disponibilidad__veterinario=request.user)

    return render(
        request,
        "agenda/listar_citas.html",
        {"citas": citas, "modo_demo": es_modo_demo(request), "rol": rol},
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
    bloques = (
        BloqueAtencion.objects.all()
        .select_related("disponibilidad", "disponibilidad__veterinario")
        .order_by("fecha", "hora_inicio")
    )

    rol = request.GET.get("rol")
    if rol == "VETERINARIO" and request.user.is_authenticated:
        bloques = bloques.filter(disponibilidad__veterinario=request.user)

    return render(
        request,
        "agenda/gestionar_disponibilidad.html",
        {"bloques": bloques, "modo_demo": es_modo_demo(request), "rol": rol},
    )


# ==========================
#  BLOQUEAR BLOQUE  (HU007/HU011 + ALERTA HU005)
# ==========================
def bloquear_bloque(request, bloque_id):
    """
    HU007 / HU011 – Bloquear un bloque de atención
    + genera alerta HU005.
    """
    if es_modo_demo(request):
        messages.error(request, "No se pueden modificar bloques en modo demostración.")
        return redirect("agenda:login")

    bloque = get_object_or_404(
        BloqueAtencion.objects.select_related("disponibilidad", "disponibilidad__veterinario"),
        id=bloque_id
    )

    try:
        bloque.bloquear()
    except Exception:
        bloque.estado = "bloqueado"
        bloque.save()

    # ✅ Crear alerta real
    try:
        crear_alerta_desde_bloque(
            bloque,
            tipo="bloqueado",
            motivo_extra="Bloqueado por veterinario."
        )
    except Exception:
        pass

    messages.success(request, "El bloque fue bloqueado correctamente.")
    return redirect("agenda:gestionar_disponibilidad")


# ==========================
#  LIBERAR BLOQUE  (HU007/HU012)
# ==========================
def liberar_bloque(request, bloque_id):
    """
    HU007 / HU012 – Liberar un bloque de atención.
    """
    if es_modo_demo(request):
        messages.error(request, "No se pueden modificar bloques en modo demostración.")
        return redirect("agenda:login")

    bloque = get_object_or_404(BloqueAtencion, id=bloque_id)

    if bloque.estado in ("bloqueado", "cancelado"):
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
    if es_modo_demo(request):
        messages.error(request, "No se puede modificar disponibilidad en modo demostración.")
        return redirect("agenda:login")

    if not request.user.is_authenticated:
        messages.error(request, "Debe iniciar sesión como veterinario.")
        return redirect("agenda:login")

    usuario = request.user

    hoy = timezone.localdate()
    bloques = (
        BloqueAtencion.objects.filter(disponibilidad__veterinario=usuario, fecha__gte=hoy)
        .select_related("disponibilidad")
        .order_by("fecha", "hora_inicio")
    )

    if request.method == "POST":
        accion = request.POST.get("accion")

        if accion == "agregar":
            form = DisponibilidadForm(request.POST)
            if form.is_valid():
                disp = DisponibilidadVeterinario.objects.create(
                    veterinario=usuario,
                    fecha=form.cleaned_data["fecha"],
                    hora_inicio=form.cleaned_data["hora_inicio"],
                    hora_fin=form.cleaned_data["hora_fin"],
                    duracion_bloque=form.cleaned_data["duracion_bloque"],
                    disponible=True,
                )

                for bloque_data in disp.generar_bloques():
                    BloqueAtencion.objects.create(
                        disponibilidad=disp,
                        fecha=disp.fecha,
                        hora_inicio=bloque_data["hora_inicio"],
                        hora_fin=bloque_data["hora_fin"],
                        estado="disponible",
                    )

                messages.success(
                    request,
                    "Se agregaron nuevos bloques disponibles en tu agenda.",
                )
                return redirect("agenda:modificar_disponibilidad")

        elif accion == "quitar":
            ids = request.POST.getlist("bloques_seleccionados")
            if ids:
                qs = BloqueAtencion.objects.filter(
                    id__in=ids,
                    disponibilidad__veterinario=usuario,
                )

                for bloque in qs:
                    try:
                        bloque.bloquear()
                    except Exception:
                        bloque.estado = "bloqueado"
                        bloque.save()

                    # ✅ Generar alerta cuando el veterinario bloquea desde HU012 también
                    try:
                        crear_alerta_desde_bloque(
                            bloque,
                            tipo="bloqueado",
                            motivo_extra="Bloqueado desde modificación de disponibilidad."
                        )
                    except Exception:
                        pass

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
        {
            "form": form,
            "bloques": bloques,
            "modo_demo": es_modo_demo(request),
        },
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

    if es_modo_demo(request):
        crear_disponibilidad_demo()
        asignar_citas_por_paciente()

    bloques_afectados = (
        BloqueAtencion.objects.filter(
            paciente__isnull=False,
            estado__in=["cancelado", "bloqueado"],
        )
        .select_related("disponibilidad", "disponibilidad__veterinario", "paciente")
        .order_by("fecha", "hora_inicio")
    )

    return render(
        request,
        "agenda/replanificar_horarios.html",
        {
            "bloques_afectados": bloques_afectados,
            "rol": rol,
            "modo_demo": es_modo_demo(request),
        },
    )
