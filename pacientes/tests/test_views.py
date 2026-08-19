from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from pacientes.models import Paciente

from .factories import RUT_VALIDO_2, RUT_VALIDO_3, crear_paciente, datos_formulario


class ListaPacientesViewTests(TestCase):
    def setUp(self):
        self.pochita = crear_paciente(nombre="Pochita", dueno_nombre="Ana Pérez")
        self.zeus = crear_paciente(
            nombre="Zeus",
            dueno_nombre="Bruno Soto",
            rut_dueno=RUT_VALIDO_2,
            dueno_email="bruno@example.cl",
            dueno_telefono="+56 9 22222222",
        )
        self.url = reverse("pacientes:lista_pacientes")

    def test_sin_filtros_lista_todos_los_pacientes(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["pacientes_count"], 2)
        self.assertEqual(response.context["total_count"], 2)
        self.assertEqual(response.context["rol"], "DEMO")

    def test_rol_se_toma_del_querystring(self):
        response = self.client.get(self.url, {"rol": "VETERINARIO"})

        self.assertEqual(response.context["rol"], "VETERINARIO")

    def test_filtra_por_nombre_de_mascota(self):
        response = self.client.get(self.url, {"q": "zeus"})

        self.assertQuerySetEqual(response.context["pacientes"], [self.zeus])

    def test_filtra_por_nombre_del_dueno(self):
        response = self.client.get(self.url, {"q": "Ana"})

        self.assertQuerySetEqual(response.context["pacientes"], [self.pochita])

    def test_filtra_por_rut(self):
        response = self.client.get(self.url, {"q": RUT_VALIDO_2})

        self.assertQuerySetEqual(response.context["pacientes"], [self.zeus])

    def test_filtra_por_rango_de_fechas_de_registro(self):
        hoy = timezone.localdate()

        vacio = self.client.get(
            self.url, {"fecha_desde": (hoy + timedelta(days=1)).isoformat()}
        )
        self.assertEqual(vacio.context["pacientes_count"], 0)

        completo = self.client.get(
            self.url,
            {
                "fecha_desde": hoy.isoformat(),
                "fecha_hasta": hoy.isoformat(),
            },
        )
        self.assertEqual(completo.context["pacientes_count"], 2)

    def test_filtro_invalido_no_rompe_el_listado(self):
        response = self.client.get(self.url, {"fecha_desde": "no-es-fecha"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["pacientes_count"], 2)


class CrearPacienteViewTests(TestCase):
    def setUp(self):
        self.url = reverse("pacientes:crear_paciente")

    def test_get_muestra_formulario_vacio(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["modo"], "crear")
        self.assertFalse(response.context["form"].is_bound)

    def test_post_valido_crea_paciente_y_redirige(self):
        response = self.client.post(self.url, data=datos_formulario())

        self.assertRedirects(response, reverse("pacientes:lista_pacientes"))
        self.assertEqual(Paciente.objects.count(), 1)

    def test_post_invalido_no_crea_paciente(self):
        response = self.client.post(self.url, data=datos_formulario(dueno_nombre="Ana"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Paciente.objects.count(), 0)
        self.assertIn("dueno_nombre", response.context["form"].errors)


class EditarPacienteViewTests(TestCase):
    def setUp(self):
        self.paciente = crear_paciente()
        self.url = reverse("pacientes:editar_paciente", args=[self.paciente.pk])

    def test_get_precarga_la_instancia(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["modo"], "editar")
        self.assertEqual(response.context["paciente"], self.paciente)

    def test_post_valido_actualiza_y_redirige_al_detalle(self):
        response = self.client.post(
            self.url,
            data=datos_formulario(nombre="Pochita Editada"),
        )

        self.assertRedirects(
            response,
            reverse("pacientes:detalle_paciente", args=[self.paciente.pk]),
        )
        self.paciente.refresh_from_db()
        self.assertEqual(self.paciente.nombre, "Pochita Editada")

    def test_post_invalido_conserva_los_datos_originales(self):
        response = self.client.post(
            self.url,
            data=datos_formulario(nombre="Otra", rut_dueno="11.111.111-9"),
        )

        self.assertEqual(response.status_code, 200)
        self.paciente.refresh_from_db()
        self.assertEqual(self.paciente.nombre, "Pochita")

    def test_paciente_inexistente_devuelve_404(self):
        response = self.client.get(reverse("pacientes:editar_paciente", args=[9999]))

        self.assertEqual(response.status_code, 404)


class DetallePacienteViewTests(TestCase):
    def test_muestra_el_paciente(self):
        paciente = crear_paciente(rut_dueno=RUT_VALIDO_3)

        response = self.client.get(
            reverse("pacientes:detalle_paciente", args=[paciente.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["paciente"], paciente)

    def test_paciente_inexistente_devuelve_404(self):
        response = self.client.get(reverse("pacientes:detalle_paciente", args=[9999]))

        self.assertEqual(response.status_code, 404)
