from datetime import time

from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory, TestCase
from django.utils import timezone

from agenda.models import AlertaCancelacion, BloqueAtencion, Cita, DisponibilidadVeterinario
from agenda.views import (
    asignar_citas_por_paciente,
    crear_alerta_desde_bloque,
    crear_disponibilidad_demo,
    es_modo_demo,
)
from pacientes.tests.factories import (
    RUT_VALIDO_2,
    RUT_VALIDO_3,
    crear_paciente,
)

from .factories import crear_bloque, crear_disponibilidad, crear_usuario, crear_veterinario


class EsModoDemoTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def test_usuario_anonimo_esta_en_modo_demo(self):
        request = self.factory.get("/")
        request.user = AnonymousUser()

        self.assertTrue(es_modo_demo(request))

    def test_usuario_autenticado_no_esta_en_modo_demo(self):
        request = self.factory.get("/")
        request.user = crear_usuario(username="alguien")

        self.assertFalse(es_modo_demo(request))


class CrearDisponibilidadDemoTests(TestCase):
    def test_crea_disponibilidad_y_bloques_para_cada_veterinario(self):
        crear_veterinario(username="vet1")
        crear_veterinario(username="vet2")

        crear_disponibilidad_demo()

        self.assertEqual(DisponibilidadVeterinario.objects.count(), 2)
        # 09:00 a 17:00 en bloques de 30 minutos => 16 bloques por veterinario.
        self.assertEqual(BloqueAtencion.objects.count(), 32)
        disp = DisponibilidadVeterinario.objects.first()
        self.assertEqual(disp.fecha, timezone.localdate())
        self.assertEqual(disp.hora_inicio, time(9, 0))
        self.assertEqual(disp.hora_fin, time(17, 0))

    def test_es_idempotente(self):
        crear_veterinario(username="vet1")

        crear_disponibilidad_demo()
        crear_disponibilidad_demo()

        self.assertEqual(DisponibilidadVeterinario.objects.count(), 1)
        self.assertEqual(BloqueAtencion.objects.count(), 16)

    def test_usa_usuarios_pepe_y_jose_si_no_hay_grupo_veterinario(self):
        crear_usuario(username="pepe")
        crear_usuario(username="jose")

        crear_disponibilidad_demo()

        self.assertEqual(DisponibilidadVeterinario.objects.count(), 2)

    def test_sin_veterinarios_no_crea_nada(self):
        crear_usuario(username="cualquiera")

        crear_disponibilidad_demo()

        self.assertEqual(DisponibilidadVeterinario.objects.count(), 0)
        self.assertEqual(BloqueAtencion.objects.count(), 0)


class AsignarCitasPorPacienteTests(TestCase):
    def test_sin_pacientes_no_hace_nada(self):
        self.assertEqual(
            asignar_citas_por_paciente(),
            {"total_pacientes": 0, "pacientes_con_cita": 0},
        )

    def test_sin_bloques_disponibles_no_crea_citas(self):
        crear_paciente()

        resultado = asignar_citas_por_paciente()

        self.assertEqual(resultado, {"total_pacientes": 1, "pacientes_con_cita": 0})
        self.assertEqual(Cita.objects.count(), 0)

    def test_asigna_un_bloque_a_cada_paciente_sin_cita(self):
        crear_paciente(nombre="Pochita")
        crear_paciente(
            nombre="Zeus",
            rut_dueno=RUT_VALIDO_2,
            dueno_email="zeus@example.cl",
            dueno_telefono="+56 9 22222222",
        )
        disp = crear_disponibilidad(hora_fin=time(11, 0))
        crear_bloque(disponibilidad=disp, hora_inicio=time(9, 0), hora_fin=time(9, 30))
        crear_bloque(disponibilidad=disp, hora_inicio=time(10, 0), hora_fin=time(10, 30))

        resultado = asignar_citas_por_paciente()

        self.assertEqual(resultado, {"total_pacientes": 2, "pacientes_con_cita": 2})
        self.assertEqual(Cita.objects.count(), 2)
        self.assertEqual(
            BloqueAtencion.objects.filter(estado="agendado").count(),
            2,
        )
        for bloque in BloqueAtencion.objects.all():
            self.assertIsNotNone(bloque.paciente)
            self.assertIn("automáticamente", bloque.motivo)

    def test_no_reasigna_a_pacientes_que_ya_tienen_cita(self):
        paciente = crear_paciente()
        bloque = crear_bloque()
        bloque.agendar(paciente=paciente, motivo="Control")

        resultado = asignar_citas_por_paciente()

        self.assertEqual(resultado, {"total_pacientes": 1, "pacientes_con_cita": 1})
        self.assertEqual(Cita.objects.count(), 0)

    def test_deja_de_asignar_cuando_no_alcanzan_los_bloques(self):
        crear_paciente(nombre="Pochita")
        crear_paciente(
            nombre="Zeus",
            rut_dueno=RUT_VALIDO_2,
            dueno_email="zeus@example.cl",
            dueno_telefono="+56 9 22222222",
        )
        crear_paciente(
            nombre="Ada",
            rut_dueno=RUT_VALIDO_3,
            dueno_email="ada@example.cl",
            dueno_telefono="+56 9 33333333",
        )
        crear_bloque()

        resultado = asignar_citas_por_paciente()

        self.assertEqual(resultado, {"total_pacientes": 3, "pacientes_con_cita": 1})
        self.assertEqual(Cita.objects.count(), 1)


class CrearAlertaDesdeBloqueTests(TestCase):
    def test_toma_veterinario_y_disponibilidad_del_bloque(self):
        vet = crear_veterinario()
        disp = crear_disponibilidad(veterinario=vet)
        bloque = crear_bloque(disponibilidad=disp, estado="bloqueado")

        alerta = crear_alerta_desde_bloque(bloque, tipo="bloqueado")

        self.assertEqual(alerta.veterinario, vet)
        self.assertEqual(alerta.disponibilidad, disp)
        self.assertEqual(alerta.motivo, "Bloque bloqueado")
        self.assertEqual(list(alerta.bloques_afectados.all()), [bloque])

    def test_agrega_el_motivo_extra_al_texto(self):
        bloque = crear_bloque(estado="cancelado")

        alerta = crear_alerta_desde_bloque(
            bloque, tipo="cancelado", motivo_extra="El dueño no asistió"
        )

        self.assertEqual(alerta.motivo, "Bloque cancelado · El dueño no asistió")
        self.assertEqual(AlertaCancelacion.objects.count(), 1)
