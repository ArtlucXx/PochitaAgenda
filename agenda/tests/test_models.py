from datetime import date, time, timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from agenda.models import AlertaCancelacion, BloqueAtencion, Cita
from pacientes.tests.factories import crear_paciente

from .factories import crear_bloque, crear_disponibilidad, crear_veterinario


class DisponibilidadVeterinarioTests(TestCase):
    def test_str_con_nombre_completo(self):
        vet = crear_veterinario(first_name="Ana", last_name="Pérez")
        disp = crear_disponibilidad(veterinario=vet, fecha=date(2030, 5, 1))

        self.assertEqual(str(disp), "Ana Pérez - 2030-05-01 (09:00:00-10:00:00)")

    def test_str_usa_username_si_no_hay_nombre(self):
        vet = crear_veterinario(username="pepe")
        disp = crear_disponibilidad(veterinario=vet, fecha=date(2030, 5, 1))

        self.assertTrue(str(disp).startswith("pepe - "))

    def test_str_sin_veterinario_asignado(self):
        disp = crear_disponibilidad(fecha=date(2030, 5, 1))

        self.assertTrue(str(disp).startswith("Veterinario sin asignar"))

    def test_clean_rechaza_hora_fin_menor_o_igual(self):
        disp = crear_disponibilidad(hora_inicio=time(10, 0), hora_fin=time(10, 0))

        with self.assertRaises(ValidationError):
            disp.clean()

    def test_clean_no_falla_si_faltan_las_horas(self):
        disp = crear_disponibilidad()
        disp.hora_fin = None

        disp.clean()

    def test_clean_acepta_rango_valido(self):
        crear_disponibilidad(hora_inicio=time(9, 0), hora_fin=time(10, 0)).clean()

    def test_generar_bloques_divide_el_rango_en_bloques(self):
        disp = crear_disponibilidad(
            hora_inicio=time(9, 0), hora_fin=time(10, 0), duracion_bloque=30
        )

        self.assertEqual(
            disp.generar_bloques(),
            [
                {"hora_inicio": time(9, 0), "hora_fin": time(9, 30)},
                {"hora_inicio": time(9, 30), "hora_fin": time(10, 0)},
            ],
        )

    def test_generar_bloques_con_duracion_que_no_calza_exacto(self):
        disp = crear_disponibilidad(
            hora_inicio=time(9, 0), hora_fin=time(9, 50), duracion_bloque=30
        )

        bloques = disp.generar_bloques()

        self.assertEqual(len(bloques), 2)
        self.assertEqual(bloques[-1]["hora_fin"], time(10, 0))

    def test_ordering_por_fecha_y_hora(self):
        tarde = crear_disponibilidad(
            fecha=date(2030, 5, 2), hora_inicio=time(8, 0), hora_fin=time(9, 0)
        )
        temprano = crear_disponibilidad(
            fecha=date(2030, 5, 1), hora_inicio=time(11, 0), hora_fin=time(12, 0)
        )

        self.assertEqual(
            list(type(temprano).objects.all()),
            [temprano, tarde],
        )


class BloqueAtencionTests(TestCase):
    def setUp(self):
        self.paciente = crear_paciente()

    def test_str_con_veterinario(self):
        vet = crear_veterinario(first_name="Ana", last_name="Pérez")
        disp = crear_disponibilidad(veterinario=vet, fecha=date(2030, 5, 1))
        bloque = crear_bloque(disponibilidad=disp)

        self.assertEqual(str(bloque), "Ana Pérez - 2030-05-01 09:00:00 (Disponible)")

    def test_str_sin_veterinario(self):
        bloque = crear_bloque()

        self.assertIn("Veterinario sin asignar", str(bloque))

    def test_esta_disponible(self):
        self.assertTrue(crear_bloque().esta_disponible())
        self.assertFalse(crear_bloque(hora_inicio=time(11, 0), estado="agendado").esta_disponible())

    def test_agendar_registra_paciente_motivo_y_usuario(self):
        vet = crear_veterinario()
        bloque = crear_bloque()

        bloque.agendar(paciente=self.paciente, motivo="Vacunas", usuario=vet)

        bloque.refresh_from_db()
        self.assertEqual(bloque.estado, "agendado")
        self.assertEqual(bloque.paciente, self.paciente)
        self.assertEqual(bloque.motivo, "Vacunas")
        self.assertEqual(bloque.agendado_por, vet)
        self.assertIsNotNone(bloque.fecha_agendamiento)

    def test_agendar_sin_usuario_deja_agendado_por_nulo(self):
        bloque = crear_bloque()

        bloque.agendar(paciente=self.paciente, motivo=None)

        self.assertIsNone(bloque.agendado_por)
        self.assertEqual(bloque.motivo, "")

    def test_agendar_ignora_usuario_no_autenticado(self):
        class Anonimo:
            is_authenticated = False

        bloque = crear_bloque()

        bloque.agendar(paciente=self.paciente, motivo="Control", usuario=Anonimo())

        self.assertIsNone(bloque.agendado_por)

    def test_agendar_falla_si_el_bloque_no_esta_disponible(self):
        bloque = crear_bloque(estado="bloqueado")

        with self.assertRaises(ValidationError):
            bloque.agendar(paciente=self.paciente, motivo="Control")

    def test_cancelar_un_bloque_agendado(self):
        bloque = crear_bloque()
        bloque.agendar(paciente=self.paciente, motivo="Control")

        bloque.cancelar(motivo="El dueño no puede asistir")

        bloque.refresh_from_db()
        self.assertEqual(bloque.estado, "cancelado")
        self.assertEqual(bloque.motivo_cancelacion, "El dueño no puede asistir")
        self.assertIsNotNone(bloque.fecha_cancelacion)

    def test_cancelar_falla_si_no_esta_agendado(self):
        bloque = crear_bloque()

        with self.assertRaises(ValidationError):
            bloque.cancelar(motivo="Sin razón")

    def test_bloquear(self):
        bloque = crear_bloque()

        bloque.bloquear()

        bloque.refresh_from_db()
        self.assertEqual(bloque.estado, "bloqueado")

    def test_estado_por_defecto(self):
        disp = crear_disponibilidad()
        bloque = BloqueAtencion.objects.create(
            disponibilidad=disp,
            fecha=disp.fecha,
            hora_inicio=time(15, 0),
            hora_fin=time(15, 30),
        )

        self.assertEqual(bloque.estado, "disponible")


class AlertaCancelacionTests(TestCase):
    def setUp(self):
        self.disp = crear_disponibilidad()

    def test_str_con_veterinario(self):
        vet = crear_veterinario(first_name="Ana", last_name="Pérez")
        alerta = AlertaCancelacion.objects.create(
            disponibilidad=self.disp, veterinario=vet, motivo="Bloque cancelado"
        )

        self.assertTrue(str(alerta).startswith("Alerta Ana Pérez - "))

    def test_str_sin_veterinario(self):
        alerta = AlertaCancelacion.objects.create(
            disponibilidad=self.disp, motivo="Bloque cancelado"
        )

        self.assertIn("Veterinario sin asignar", str(alerta))

    def test_marcar_notificada(self):
        alerta = AlertaCancelacion.objects.create(
            disponibilidad=self.disp, motivo="Bloque cancelado"
        )
        self.assertFalse(alerta.notificada)

        alerta.marcar_notificada()

        alerta.refresh_from_db()
        self.assertTrue(alerta.notificada)
        self.assertIsNotNone(alerta.fecha_notificacion)

    def test_bloques_afectados_es_many_to_many(self):
        alerta = AlertaCancelacion.objects.create(
            disponibilidad=self.disp, motivo="Bloque cancelado"
        )
        bloque = crear_bloque(disponibilidad=self.disp)

        alerta.bloques_afectados.add(bloque)

        self.assertEqual(list(alerta.bloques_afectados.all()), [bloque])


class CitaTests(TestCase):
    def test_str_incluye_paciente_y_fecha(self):
        paciente = crear_paciente()
        fecha = timezone.now()
        cita = Cita.objects.create(paciente=paciente, fecha=fecha)

        self.assertEqual(str(cita), f"{paciente} - {fecha}")

    def test_ordering_por_fecha_descendente(self):
        paciente = crear_paciente()
        antigua = Cita.objects.create(
            paciente=paciente, fecha=timezone.now() - timedelta(days=1)
        )
        nueva = Cita.objects.create(paciente=paciente, fecha=timezone.now())

        self.assertEqual(list(Cita.objects.all()), [nueva, antigua])
