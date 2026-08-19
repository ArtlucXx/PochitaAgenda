"""Datos de apoyo para las pruebas de la app pacientes."""

from pacientes.models import Paciente

# RUTs con dígito verificador válido, usados en varias pruebas.
RUT_VALIDO = "11.111.111-1"
RUT_VALIDO_2 = "12.345.678-5"
RUT_VALIDO_3 = "22.222.222-2"


def crear_paciente(**kwargs):
    datos = {
        "nombre": "Pochita",
        "especie": "Perro",
        "raza": "Quiltro",
        "rut_dueno": RUT_VALIDO,
        "dueno_nombre": "Ana Pérez",
        "dueno_email": "ana@example.cl",
        "dueno_telefono": "+56 9 11111111",
    }
    datos.update(kwargs)
    return Paciente.objects.create(**datos)


def datos_formulario(**kwargs):
    datos = {
        "nombre": "Pochita",
        "especie": "Perro",
        "raza": "Quiltro",
        "fecha_nacimiento": "2020-01-15",
        "rut_dueno": RUT_VALIDO,
        "dueno_nombre": "Ana Pérez",
        "dueno_email": "Ana@Example.CL",
        "dueno_telefono": "+56 9 11111111",
        "activo": True,
    }
    datos.update(kwargs)
    return datos
