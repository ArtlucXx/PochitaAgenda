# pacientes/views.py
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404, redirect
from django.db.models import Q

from core.auth import acceso_lectura
from .models import Paciente
from .forms import PacienteForm, BuscarPacienteForm


@acceso_lectura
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


@login_required
def crear_paciente(request):
    if request.method == "POST":
        form = PacienteForm(request.POST)
        if form.is_valid():
            form.save()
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


@login_required
def editar_paciente(request, pk):
    paciente = get_object_or_404(Paciente, pk=pk)

    if request.method == "POST":
        form = PacienteForm(request.POST, instance=paciente)
        if form.is_valid():
            form.save()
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


@acceso_lectura
def detalle_paciente(request, pk):
    paciente = get_object_or_404(Paciente, pk=pk)
    return render(request, "pacientes/detalle_paciente.html", {"paciente": paciente})
