from datetime import time, timedelta

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from pacientes.models import Paciente

from .models import AlertaCancelacion, BloqueAtencion, DisponibilidadVeterinario
from .views import crear_alerta_desde_bloque

User = get_user_model()


class AgendaErrorHandlingTests(TestCase):
    def setUp(self):
        self.vet = User.objects.create_user(username="vet", password="clave-segura-1")
        self.hoy = timezone.localdate()
        self.disponibilidad = DisponibilidadVeterinario.objects.create(
            veterinario=self.vet,
            fecha=self.hoy,
            hora_inicio=time(9, 0),
            hora_fin=time(10, 0),
            duracion_bloque=30,
        )
        self.bloque = BloqueAtencion.objects.create(
            disponibilidad=self.disponibilidad,
            fecha=self.hoy,
            hora_inicio=time(9, 0),
            hora_fin=time(9, 30),
        )
        self.paciente = Paciente.objects.create(
            nombre="Pochita",
            especie="Perro",
            dueno_nombre="Ana Pérez",
            rut_dueno="23.453.123-9",
            dueno_email="ana@ejemplo.cl",
            dueno_telefono="+56 9 12345678",
        )

    def mensajes(self, response):
        return [str(m) for m in get_messages(response.wsgi_request)]

    def test_alerta_sin_disponibilidad_lanza_validation_error(self):
        bloque_suelto = BloqueAtencion.objects.create(
            disponibilidad=None,
            fecha=self.hoy,
            hora_inicio=time(11, 0),
            hora_fin=time(11, 30),
        )

        with self.assertRaises(ValidationError):
            crear_alerta_desde_bloque(bloque_suelto, tipo="cancelado")

        self.assertFalse(AlertaCancelacion.objects.exists())

    def test_cancelar_bloque_no_agendado_informa_error_y_no_cambia_estado(self):
        self.client.force_login(self.vet)

        response = self.client.post(
            reverse("agenda:cancelar_cita", args=[self.bloque.pk]),
            {"motivo_cancelacion": "El dueño no puede asistir."},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "Solo se pueden cancelar bloques agendados", self.mensajes(response)
        )
        self.bloque.refresh_from_db()
        self.assertEqual(self.bloque.estado, "disponible")

    def test_cancelar_bloque_agendado_genera_alerta(self):
        self.client.force_login(self.vet)
        self.bloque.agendar(paciente=self.paciente, motivo="Control", usuario=self.vet)

        response = self.client.post(
            reverse("agenda:cancelar_cita", args=[self.bloque.pk]),
            {"motivo_cancelacion": "El dueño no puede asistir."},
            follow=True,
        )

        self.bloque.refresh_from_db()
        self.assertEqual(self.bloque.estado, "cancelado")
        self.assertEqual(AlertaCancelacion.objects.count(), 1)
        self.assertIn(
            self.bloque, AlertaCancelacion.objects.get().bloques_afectados.all()
        )
        self.assertIn(
            "La cita fue cancelada correctamente y se generó la alerta.",
            self.mensajes(response),
        )

    def test_agendar_bloque_no_disponible_informa_error(self):
        self.client.force_login(self.vet)
        self.bloque.bloquear()

        response = self.client.post(
            reverse("agenda:agendar_cita", args=[self.bloque.pk]),
            {"paciente": self.paciente.pk, "motivo": "Vacunación"},
            follow=True,
        )

        self.bloque.refresh_from_db()
        self.assertEqual(self.bloque.estado, "bloqueado")
        self.assertTrue(
            any("no está disponible" in m for m in self.mensajes(response)),
            self.mensajes(response),
        )

    def test_registrar_disponibilidad_duplicada_devuelve_error_en_el_formulario(self):
        self.client.force_login(self.vet)

        response = self.client.post(
            reverse("agenda:registrar_disponibilidad"),
            {
                "fecha": self.hoy.isoformat(),
                "hora_inicio": "09:00",
                "hora_fin": "10:00",
                "duracion_bloque": 30,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(DisponibilidadVeterinario.objects.count(), 1)
        self.assertEqual(BloqueAtencion.objects.count(), 1)

    def test_registrar_disponibilidad_valida_crea_bloques(self):
        self.client.force_login(self.vet)

        response = self.client.post(
            reverse("agenda:registrar_disponibilidad"),
            {
                "fecha": (self.hoy + timedelta(days=1)).isoformat(),
                "hora_inicio": "09:00",
                "hora_fin": "10:00",
                "duracion_bloque": 30,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(DisponibilidadVeterinario.objects.count(), 2)
        self.assertEqual(
            BloqueAtencion.objects.filter(fecha=self.hoy + timedelta(days=1)).count(), 2
        )

    def test_bloquear_bloque_sin_disponibilidad_avisa_al_usuario(self):
        self.client.force_login(self.vet)
        bloque_suelto = BloqueAtencion.objects.create(
            disponibilidad=None,
            fecha=self.hoy,
            hora_inicio=time(12, 0),
            hora_fin=time(12, 30),
        )

        response = self.client.get(
            reverse("agenda:bloquear_bloque", args=[bloque_suelto.pk]), follow=True
        )

        bloque_suelto.refresh_from_db()
        self.assertEqual(bloque_suelto.estado, "bloqueado")
        self.assertTrue(
            any(
                "no se pudo generar la alerta" in m.lower()
                for m in self.mensajes(response)
            ),
            self.mensajes(response),
        )

    def test_buscar_disponibilidad_informa_filtros_invalidos(self):
        self.client.force_login(self.vet)

        response = self.client.get(
            reverse("agenda:buscar_disponibilidad"), {"fecha": "no-es-fecha"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            any("filtros de búsqueda no son válidos" in m for m in self.mensajes(response)),
            self.mensajes(response),
        )
