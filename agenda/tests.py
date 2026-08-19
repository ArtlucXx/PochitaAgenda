from datetime import time

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from pacientes.models import Paciente

from . import services
from .models import AlertaCancelacion, BloqueAtencion

User = get_user_model()


class ServiciosAgendaTests(TestCase):
    def setUp(self):
        self.vet = User.objects.create_user(username="vet", password="x")
        self.paciente = Paciente.objects.create(
            nombre="Pochita",
            especie="Perro",
            dueno_nombre="Ana Soto",
            rut_dueno="11.111.111-1",
        )

    def _crear_disponibilidad(self, **kwargs):
        datos = {
            "veterinario": self.vet,
            "fecha": timezone.localdate(),
            "hora_inicio": time(9, 0),
            "hora_fin": time(10, 0),
            "duracion_bloque": 30,
        }
        datos.update(kwargs)
        return services.crear_disponibilidad(**datos)

    def test_crear_disponibilidad_genera_bloques(self):
        disp = self._crear_disponibilidad()
        self.assertEqual(disp.bloques.count(), 2)

    def test_crear_disponibilidad_reutilizable_no_duplica(self):
        self._crear_disponibilidad(reutilizar=True)
        self._crear_disponibilidad(reutilizar=True)
        self.assertEqual(BloqueAtencion.objects.count(), 2)

    def test_cancelar_bloque_agendado_crea_alerta(self):
        bloque = self._crear_disponibilidad().bloques.first()
        bloque.agendar(paciente=self.paciente, motivo="control")

        services.cancelar_bloque(bloque, motivo="paciente no asiste")

        bloque.refresh_from_db()
        self.assertEqual(bloque.estado, "cancelado")
        self.assertEqual(AlertaCancelacion.objects.count(), 1)

    def test_cancelar_bloque_no_agendado_fuerza_estado(self):
        bloque = self._crear_disponibilidad().bloques.first()

        services.cancelar_bloque(bloque, motivo="cierre")

        bloque.refresh_from_db()
        self.assertEqual(bloque.estado, "cancelado")
        self.assertEqual(bloque.motivo, "cierre")

    def test_bloquear_bloque_crea_alerta(self):
        bloque = self._crear_disponibilidad().bloques.first()

        services.bloquear_bloque(bloque, motivo_extra="urgencia")

        bloque.refresh_from_db()
        self.assertEqual(bloque.estado, "bloqueado")
        self.assertEqual(AlertaCancelacion.objects.count(), 1)


class VistasAgendaTests(TestCase):
    def test_modo_demo_rechaza_bloqueo(self):
        respuesta = self.client.get(reverse("agenda:bloquear_bloque", args=[1]))
        self.assertRedirects(respuesta, reverse("agenda:login"))

    def test_listados_responden_autenticado(self):
        User.objects.create_user(username="recep", password="secreto")
        self.client.login(username="recep", password="secreto")

        for nombre in ("listar_citas", "gestionar_disponibilidad", "listar_alertas",
                       "buscar_disponibilidad", "replanificar_horarios"):
            with self.subTest(vista=nombre):
                self.assertEqual(self.client.get(reverse(f"agenda:{nombre}")).status_code, 200)
