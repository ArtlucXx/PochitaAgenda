from django.core.exceptions import ValidationError
from django.test import TestCase

from pacientes.models import Paciente

from .factories import RUT_VALIDO_2, RUT_VALIDO_3, crear_paciente


class PacienteModelTests(TestCase):
    def test_str_incluye_nombre_y_especie(self):
        paciente = crear_paciente(nombre="Pochita", especie="Perro")

        self.assertEqual(str(paciente), "Pochita (Perro)")

    def test_ordering_por_dueno_y_nombre(self):
        crear_paciente(
            nombre="Zeus",
            dueno_nombre="Bruno Soto",
            rut_dueno=RUT_VALIDO_2,
            dueno_email="bruno@example.cl",
            dueno_telefono="+56 9 22222222",
        )
        crear_paciente(
            nombre="Ada",
            dueno_nombre="Ana Pérez",
            rut_dueno=RUT_VALIDO_3,
            dueno_email="ana2@example.cl",
            dueno_telefono="+56 9 33333333",
        )

        self.assertEqual(
            [p.nombre for p in Paciente.objects.all()],
            ["Ada", "Zeus"],
        )

    def test_valores_por_defecto(self):
        paciente = crear_paciente()

        self.assertTrue(paciente.activo)
        self.assertIsNotNone(paciente.fecha_registro)

    def test_telefono_con_formato_invalido_falla_al_validar(self):
        paciente = crear_paciente(dueno_telefono="912345678")

        with self.assertRaises(ValidationError) as ctx:
            paciente.full_clean()

        self.assertIn("dueno_telefono", ctx.exception.message_dict)

    def test_telefono_con_formato_valido_pasa_la_validacion(self):
        paciente = crear_paciente(dueno_telefono="+56 9 12345678")

        paciente.full_clean()
