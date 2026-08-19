from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from .models import Paciente


class PacienteErrorHandlingTests(TestCase):
    datos_validos = {
        "nombre": "Pochita",
        "especie": "Perro",
        "raza": "Mestizo",
        "rut_dueno": "23.453.123-9",
        "dueno_nombre": "Ana Pérez",
        "dueno_email": "ana@ejemplo.cl",
        "dueno_telefono": "+56 9 12345678",
        "activo": True,
    }

    def mensajes(self, response):
        return [str(m) for m in get_messages(response.wsgi_request)]

    def test_crear_paciente_invalido_informa_el_error(self):
        response = self.client.post(
            reverse("pacientes:crear_paciente"),
            {**self.datos_validos, "rut_dueno": "1.111.111-1"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertFalse(Paciente.objects.exists())
        self.assertTrue(
            any("No se pudo guardar la ficha" in m for m in self.mensajes(response)),
            self.mensajes(response),
        )

    def test_crear_paciente_valido_confirma_al_usuario(self):
        response = self.client.post(
            reverse("pacientes:crear_paciente"), self.datos_validos, follow=True
        )

        self.assertEqual(Paciente.objects.count(), 1)
        self.assertTrue(
            any("fue creada correctamente" in m for m in self.mensajes(response)),
            self.mensajes(response),
        )

    def test_lista_pacientes_informa_filtros_invalidos(self):
        response = self.client.get(
            reverse("pacientes:lista_pacientes"), {"fecha_desde": "no-es-fecha"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            any(
                "filtros de búsqueda no son válidos" in m
                for m in self.mensajes(response)
            ),
            self.mensajes(response),
        )
