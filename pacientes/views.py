# pacientes/views.py
import logging

from django.contrib import messages
from django.db import IntegrityError
from django.shortcuts import render, get_object_or_404, redirect
from django.db.models import Q

from .models import Paciente
from .forms import PacienteForm, BuscarPacienteForm

logger = logging.getLogger(__name__)


def guardar_paciente(request, form):
    """
    Guarda el formulario de paciente informando los errores al usuario.

    Devuelve el paciente guardado o None si el formulario es inválido o la
    base de datos rechaza el registro (por ejemplo, RUT o correo duplicado
    creado por otra sesión entre la validación y el guardado).
    """
    if not form.is_valid():
        messages.error(
            request,
            "No se pudo guardar la ficha: revise los campos marcados en el formulario.",
        )
        return None

    try:
        return form.save()
    except IntegrityError:
        logger.exception("Error de integridad al guardar la ficha del paciente")
        form.add_error(
            None,
            "No se pudo guardar la ficha: el RUT, correo o teléfono ya está "
            "registrado en otro paciente.",
        )
        messages.error(
            request,
            "No se pudo guardar la ficha porque los datos del dueño ya existen "
            "en otro paciente.",
        )
        return None


def lista_pacientes(request):
    """
    HU010: Consultar datos de los pacientes.
    Permite filtrar por nombre / dueño / RUT y/o por rango de fechas de registro.
    NO requiere llenar todos los campos.
    """

    rol = request.GET.get("rol", "DEMO")
    form = BuscarPacienteForm(request.GET or None)

    pacientes_qs = Paciente.objects.all().order_by("-fecha_registro")

    if form.is_valid():
        q = (form.cleaned_data.get("q") or "").strip()
        f_desde = form.cleaned_data.get("fecha_desde")
        f_hasta = form.cleaned_data.get("fecha_hasta")

        if q:
            pacientes_qs = pacientes_qs.filter(
                Q(nombre__icontains=q) |
                Q(dueno_nombre__icontains=q) |
                Q(rut_dueno__icontains=q)
            )

        # Si fecha_registro es DateTimeField (lo más común)
        if f_desde:
            pacientes_qs = pacientes_qs.filter(fecha_registro__date__gte=f_desde)
        if f_hasta:
            pacientes_qs = pacientes_qs.filter(fecha_registro__date__lte=f_hasta)

        # Si tu fecha_registro fuera DateField, usa esto en vez de __date:
        # if f_desde:
        #     pacientes_qs = pacientes_qs.filter(fecha_registro__gte=f_desde)
        # if f_hasta:
        #     pacientes_qs = pacientes_qs.filter(fecha_registro__lte=f_hasta)
    elif form.errors:
        messages.error(
            request,
            "Los filtros de búsqueda no son válidos, por lo que se muestran todos "
            "los pacientes. Corrija los datos e intente nuevamente.",
        )

    pacientes_count = pacientes_qs.count()
    total_count = Paciente.objects.count()

    return render(
        request,
        "pacientes/lista_pacientes.html",
        {
            "form": form,
            "pacientes": pacientes_qs,
            "pacientes_count": pacientes_count,
            "total_count": total_count,
            "rol": rol,
        },
    )


def crear_paciente(request):
    if request.method == "POST":
        form = PacienteForm(request.POST)
        paciente = guardar_paciente(request, form)
        if paciente is not None:
            messages.success(
                request, f"La ficha de {paciente.nombre} fue creada correctamente."
            )
            return redirect("pacientes:lista_pacientes")
    else:
        form = PacienteForm()

    return render(
        request,
        "pacientes/crear_paciente.html",
        {
            "form": form,
            "titulo": "Crear ficha de paciente",
            "modo": "crear",
        },
    )


def editar_paciente(request, pk):
    paciente = get_object_or_404(Paciente, pk=pk)

    if request.method == "POST":
        form = PacienteForm(request.POST, instance=paciente)
        if guardar_paciente(request, form) is not None:
            messages.success(
                request, f"La ficha de {paciente.nombre} fue actualizada correctamente."
            )
            return redirect("pacientes:detalle_paciente", pk=paciente.pk)
    else:
        form = PacienteForm(instance=paciente)

    return render(
        request,
        "pacientes/crear_paciente.html",
        {
            "form": form,
            "titulo": "Editar ficha de paciente",
            "modo": "editar",
            "paciente": paciente,
        },
    )


def detalle_paciente(request, pk):
    paciente = get_object_or_404(Paciente, pk=pk)
    return render(request, "pacientes/detalle_paciente.html", {"paciente": paciente})
