from datetime import time, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from agenda.models import AlertaCancelacion, BloqueAtencion, DisponibilidadVeterinario
from pacientes.tests.factories import RUT_VALIDO_2, crear_paciente

from .factories import (
    PASSWORD,
    crear_bloque,
    crear_disponibilidad,
    crear_recepcionista,
    crear_usuario,
    crear_veterinario,
)


def mensajes(response):
    return [m.message for m in response.context["messages"]]


class LoginViewTests(TestCase):
    def setUp(self):
        self.url = reverse("agenda:login")

    def test_get_muestra_el_rol_seleccionado(self):
        response = self.client.get(self.url, {"rol": "VETERINARIO"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["selected_role"], "VETERINARIO")

    def test_credenciales_incompletas(self):
        response = self.client.post(self.url, {"username": "", "password": ""})

        self.assertEqual(response.status_code, 200)
        self.assertIn("Debe ingresar usuario y contraseña.", mensajes(response))

    def test_credenciales_incorrectas(self):
        crear_veterinario(username="vet1")

        response = self.client.post(
            self.url, {"username": "vet1", "password": "mala", "role": "veterinario"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Usuario o contraseña incorrectos.", mensajes(response))

    def test_usuario_sin_el_grupo_recepcionista(self):
        crear_veterinario(username="vet1")

        response = self.client.post(
            self.url,
            {"username": "vet1", "password": PASSWORD, "role": "recepcionista"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "Este usuario no pertenece al perfil Recepcionista.", mensajes(response)
        )

    def test_usuario_sin_el_grupo_veterinario(self):
        crear_recepcionista(username="recep1")

        response = self.client.post(
            self.url,
            {"username": "recep1", "password": PASSWORD, "role": "veterinario"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "Este usuario no pertenece al perfil Veterinario.", mensajes(response)
        )

    def test_login_correcto_redirige_al_panel_con_el_rol(self):
        crear_veterinario(username="vet1")

        response = self.client.post(
            self.url,
            {"username": "vet1", "password": PASSWORD, "role": "veterinario"},
        )

        self.assertRedirects(
            response,
            f"{reverse('agenda:inicio')}?rol=VETERINARIO",
        )
        self.assertIn("_auth_user_id", self.client.session)

    def test_login_sin_rol_redirige_al_panel_sin_parametros(self):
        crear_usuario(username="alguien")

        response = self.client.post(
            self.url, {"username": "alguien", "password": PASSWORD}
        )

        self.assertRedirects(response, reverse("agenda:inicio"))


class LogoutYDemoViewTests(TestCase):
    def test_logout_cierra_la_sesion(self):
        crear_usuario(username="alguien")
        self.client.login(username="alguien", password=PASSWORD)

        response = self.client.get(reverse("agenda:logout"))

        self.assertRedirects(response, reverse("agenda:login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_demo_login_redirige_como_recepcionista(self):
        response = self.client.get(reverse("agenda:demo_login"))

        self.assertRedirects(
            response, f"{reverse('agenda:inicio')}?rol=RECEPCIONISTA"
        )

    def test_demo_login_cierra_una_sesion_activa(self):
        crear_usuario(username="alguien")
        self.client.login(username="alguien", password=PASSWORD)

        self.client.get(reverse("agenda:demo_login"))

        self.assertNotIn("_auth_user_id", self.client.session)


class InicioViewTests(TestCase):
    def setUp(self):
        self.url = reverse("agenda:inicio")

    def test_modo_demo_genera_disponibilidad_automatica(self):
        crear_veterinario(username="vet1")

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["modo_demo"])
        self.assertEqual(response.context["rol"], "DEMO")
        self.assertTrue(DisponibilidadVeterinario.objects.exists())

    def test_rol_valido_se_respeta(self):
        response = self.client.get(self.url, {"rol": "VETERINARIO"})

        self.assertEqual(response.context["rol"], "VETERINARIO")

    def test_rol_desconocido_cae_en_demo(self):
        response = self.client.get(self.url, {"rol": "OTRO"})

        self.assertEqual(response.context["rol"], "DEMO")

    def test_usuario_autenticado_no_esta_en_modo_demo(self):
        crear_veterinario(username="vet1")
        self.client.login(username="vet1", password=PASSWORD)

        response = self.client.get(self.url)

        self.assertFalse(response.context["modo_demo"])
        self.assertFalse(DisponibilidadVeterinario.objects.exists())
        self.assertFalse(response.context["en_descanso"])

    def test_descanso_cuando_todos_los_pacientes_tienen_hora(self):
        crear_veterinario(username="vet1")
        crear_paciente()

        response = self.client.get(self.url)

        self.assertTrue(response.context["en_descanso"])
        self.assertIsNotNone(response.context["descanso_fin_iso"])
        self.assertIn(
            "Todos los pacientes tienen hora asignada. "
            "Los veterinarios se encuentran en descanso por 2 horas.",
            mensajes(response),
        )


class RegistrarDisponibilidadViewTests(TestCase):
    def setUp(self):
        self.url = reverse("agenda:registrar_disponibilidad")
        self.datos = {
            "fecha": (timezone.localdate() + timedelta(days=1)).isoformat(),
            "hora_inicio": "09:00",
            "hora_fin": "10:00",
            "duracion_bloque": 30,
        }

    def test_get_muestra_el_formulario(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["modo_demo"])

    def test_post_en_modo_demo_esta_bloqueado(self):
        response = self.client.post(self.url, self.datos)

        self.assertRedirects(response, reverse("agenda:login"))
        self.assertEqual(DisponibilidadVeterinario.objects.count(), 0)

    def test_post_valido_crea_disponibilidad_y_bloques(self):
        vet = crear_veterinario(username="vet1")
        self.client.login(username="vet1", password=PASSWORD)

        response = self.client.post(self.url, self.datos)

        self.assertRedirects(response, self.url)
        disp = DisponibilidadVeterinario.objects.get()
        self.assertEqual(disp.veterinario, vet)
        self.assertEqual(disp.bloques.count(), 2)

    def test_post_invalido_no_crea_nada(self):
        crear_veterinario(username="vet1")
        self.client.login(username="vet1", password=PASSWORD)

        response = self.client.post(self.url, {**self.datos, "hora_fin": "08:00"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(DisponibilidadVeterinario.objects.count(), 0)
        self.assertIn("hora_fin", response.context["form"].errors)


class BuscarDisponibilidadViewTests(TestCase):
    def setUp(self):
        self.url = reverse("agenda:buscar_disponibilidad")
        self.vet = crear_veterinario(username="vet1")
        self.client.login(username="vet1", password=PASSWORD)
        self.disp = crear_disponibilidad(
            veterinario=self.vet, fecha=timezone.localdate()
        )
        self.bloque = crear_bloque(disponibilidad=self.disp)
        self.otro_bloque = crear_bloque(
            disponibilidad=crear_disponibilidad(
                fecha=timezone.localdate() + timedelta(days=1)
            ),
            hora_inicio=time(15, 0),
            hora_fin=time(15, 30),
        )

    def test_lista_todos_los_bloques(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["bloques"]), 2)

    def test_filtra_por_fecha(self):
        response = self.client.get(
            self.url, {"fecha": timezone.localdate().isoformat()}
        )

        self.assertQuerySetEqual(response.context["bloques"], [self.bloque])

    def test_filtra_por_veterinario(self):
        response = self.client.get(self.url, {"veterinario": self.vet.pk})

        self.assertQuerySetEqual(response.context["bloques"], [self.bloque])

    def test_en_modo_demo_genera_datos_de_ejemplo(self):
        self.client.logout()

        response = self.client.get(self.url)

        self.assertTrue(response.context["modo_demo"])
        self.assertGreater(BloqueAtencion.objects.count(), 2)


class AgendarCitaViewTests(TestCase):
    def setUp(self):
        self.paciente = crear_paciente()
        self.bloque = crear_bloque()
        self.url = reverse("agenda:agendar_cita", args=[self.bloque.id])

    def autenticar(self):
        crear_recepcionista(username="recep1")
        self.client.login(username="recep1", password=PASSWORD)

    def test_bloque_inexistente_devuelve_404(self):
        response = self.client.get(reverse("agenda:agendar_cita", args=[9999]))

        self.assertEqual(response.status_code, 404)

    def test_get_muestra_el_bloque_y_el_formulario(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["bloque"], self.bloque)
        self.assertIn("paciente", response.context["form"].fields)

    def test_avisa_cuando_no_hay_pacientes(self):
        self.paciente.delete()

        response = self.client.get(self.url)

        self.assertIn(
            "No existen pacientes registrados. Primero debe crear un paciente.",
            mensajes(response),
        )

    def test_post_en_modo_demo_esta_bloqueado(self):
        response = self.client.post(
            self.url, {"paciente": self.paciente.pk, "motivo": "Vacunas"}
        )

        self.assertRedirects(response, reverse("agenda:login"))
        self.bloque.refresh_from_db()
        self.assertEqual(self.bloque.estado, "disponible")

    def test_post_valido_agenda_el_bloque(self):
        self.autenticar()

        response = self.client.post(
            self.url, {"paciente": self.paciente.pk, "motivo": "Vacunas"}
        )

        self.assertRedirects(response, reverse("agenda:buscar_disponibilidad"))
        self.bloque.refresh_from_db()
        self.assertEqual(self.bloque.estado, "agendado")
        self.assertEqual(self.bloque.paciente, self.paciente)
        self.assertEqual(self.bloque.motivo, "Vacunas")

    def test_post_sobre_bloque_no_disponible_avisa_y_redirige(self):
        self.autenticar()
        BloqueAtencion.objects.filter(pk=self.bloque.pk).update(estado="bloqueado")

        response = self.client.post(
            self.url,
            {"paciente": self.paciente.pk, "motivo": "Vacunas"},
            follow=True,
        )

        self.assertIn(
            "Este bloque ya no está disponible. "
            "Actualice la página y seleccione otro horario.",
            mensajes(response),
        )
        self.bloque.refresh_from_db()
        self.assertEqual(self.bloque.estado, "bloqueado")

    def test_post_invalido_vuelve_al_formulario(self):
        self.autenticar()

        response = self.client.post(self.url, {"motivo": ""})

        self.assertEqual(response.status_code, 200)
        self.assertIn("paciente", response.context["form"].errors)
        self.bloque.refresh_from_db()
        self.assertEqual(self.bloque.estado, "disponible")


class CancelarCitaViewTests(TestCase):
    def setUp(self):
        self.paciente = crear_paciente()
        vet = crear_veterinario(username="vet1")
        self.disp = crear_disponibilidad(veterinario=vet)
        self.bloque = crear_bloque(disponibilidad=self.disp)
        self.bloque.agendar(paciente=self.paciente, motivo="Control")
        self.url = reverse("agenda:cancelar_cita", args=[self.bloque.id])

    def test_get_muestra_el_bloque(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["bloque"], self.bloque)

    def test_post_en_modo_demo_esta_bloqueado(self):
        response = self.client.post(self.url, {"motivo_cancelacion": "No asiste"})

        self.assertRedirects(response, reverse("agenda:login"))
        self.bloque.refresh_from_db()
        self.assertEqual(self.bloque.estado, "agendado")

    def test_post_valido_cancela_y_crea_alerta(self):
        crear_recepcionista(username="recep1")
        self.client.login(username="recep1", password=PASSWORD)

        response = self.client.post(self.url, {"motivo_cancelacion": "No asiste"})

        self.assertRedirects(response, reverse("agenda:buscar_disponibilidad"))
        self.bloque.refresh_from_db()
        self.assertEqual(self.bloque.estado, "cancelado")
        self.assertEqual(self.bloque.motivo_cancelacion, "No asiste")
        alerta = AlertaCancelacion.objects.get()
        self.assertEqual(alerta.disponibilidad, self.disp)
        self.assertEqual(list(alerta.bloques_afectados.all()), [self.bloque])

    def test_post_invalido_no_cancela(self):
        crear_recepcionista(username="recep1")
        self.client.login(username="recep1", password=PASSWORD)

        response = self.client.post(self.url, {"motivo_cancelacion": ""})

        self.assertEqual(response.status_code, 200)
        self.bloque.refresh_from_db()
        self.assertEqual(self.bloque.estado, "agendado")
        self.assertEqual(AlertaCancelacion.objects.count(), 0)


class ListarAlertasViewTests(TestCase):
    def setUp(self):
        self.url = reverse("agenda:listar_alertas")

    def test_rol_por_defecto_es_recepcionista(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["rol"], "RECEPCIONISTA")

    def test_hace_backfill_con_los_bloques_cancelados_o_bloqueados(self):
        crear_bloque(hora_inicio=time(9, 0), estado="cancelado")
        crear_bloque(hora_inicio=time(10, 0), estado="bloqueado")
        crear_bloque(hora_inicio=time(11, 0), estado="disponible")

        response = self.client.get(self.url)

        self.assertEqual(len(response.context["alertas"]), 2)

    def test_no_duplica_alertas_existentes(self):
        bloque = crear_bloque(estado="cancelado")
        AlertaCancelacion.objects.create(
            disponibilidad=bloque.disponibilidad, motivo="Alerta previa"
        )

        response = self.client.get(self.url)

        self.assertEqual(len(response.context["alertas"]), 1)
        self.assertEqual(AlertaCancelacion.objects.count(), 1)


class ListarCitasViewTests(TestCase):
    def setUp(self):
        self.url = reverse("agenda:listar_citas")
        self.paciente = crear_paciente()
        self.otro_paciente = crear_paciente(
            nombre="Zeus",
            rut_dueno=RUT_VALIDO_2,
            dueno_email="zeus@example.cl",
            dueno_telefono="+56 9 22222222",
        )
        self.vet = crear_veterinario(username="vet1")
        self.cita_del_vet = crear_bloque(
            disponibilidad=crear_disponibilidad(veterinario=self.vet)
        )
        self.cita_del_vet.agendar(paciente=self.paciente, motivo="Control")
        self.cita_ajena = crear_bloque(
            disponibilidad=crear_disponibilidad(veterinario=crear_veterinario("vet2"))
        )
        self.cita_ajena.agendar(paciente=self.otro_paciente, motivo="Control")
        crear_bloque(hora_inicio=time(12, 0), estado="disponible")

    def test_lista_solo_los_bloques_agendados(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["citas"]), 2)

    def test_veterinario_autenticado_solo_ve_sus_citas(self):
        self.client.login(username="vet1", password=PASSWORD)

        response = self.client.get(self.url, {"rol": "VETERINARIO"})

        self.assertQuerySetEqual(response.context["citas"], [self.cita_del_vet])

    def test_rol_veterinario_sin_sesion_no_filtra(self):
        response = self.client.get(self.url, {"rol": "VETERINARIO"})

        self.assertEqual(len(response.context["citas"]), 2)


class GestionarDisponibilidadViewTests(TestCase):
    def setUp(self):
        self.url = reverse("agenda:gestionar_disponibilidad")
        self.vet = crear_veterinario(username="vet1")
        self.bloque_propio = crear_bloque(
            disponibilidad=crear_disponibilidad(veterinario=self.vet)
        )
        self.bloque_ajeno = crear_bloque(
            disponibilidad=crear_disponibilidad(veterinario=crear_veterinario("vet2"))
        )

    def test_lista_todos_los_bloques(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["bloques"]), 2)

    def test_veterinario_autenticado_solo_ve_sus_bloques(self):
        self.client.login(username="vet1", password=PASSWORD)

        response = self.client.get(self.url, {"rol": "VETERINARIO"})

        self.assertQuerySetEqual(response.context["bloques"], [self.bloque_propio])


class BloquearYLiberarBloqueViewTests(TestCase):
    def setUp(self):
        self.vet = crear_veterinario(username="vet1")
        self.disp = crear_disponibilidad(veterinario=self.vet)
        self.bloque = crear_bloque(disponibilidad=self.disp)

    def test_bloquear_en_modo_demo_esta_bloqueado(self):
        response = self.client.get(
            reverse("agenda:bloquear_bloque", args=[self.bloque.id])
        )

        self.assertRedirects(response, reverse("agenda:login"))
        self.bloque.refresh_from_db()
        self.assertEqual(self.bloque.estado, "disponible")

    def test_bloquear_marca_el_bloque_y_crea_alerta(self):
        self.client.login(username="vet1", password=PASSWORD)

        response = self.client.get(
            reverse("agenda:bloquear_bloque", args=[self.bloque.id])
        )

        self.assertRedirects(response, reverse("agenda:gestionar_disponibilidad"))
        self.bloque.refresh_from_db()
        self.assertEqual(self.bloque.estado, "bloqueado")
        alerta = AlertaCancelacion.objects.get()
        self.assertIn("Bloqueado por veterinario.", alerta.motivo)

    def test_bloquear_bloque_inexistente_devuelve_404(self):
        self.client.login(username="vet1", password=PASSWORD)

        response = self.client.get(reverse("agenda:bloquear_bloque", args=[9999]))

        self.assertEqual(response.status_code, 404)

    def test_liberar_en_modo_demo_esta_bloqueado(self):
        response = self.client.get(
            reverse("agenda:liberar_bloque", args=[self.bloque.id])
        )

        self.assertRedirects(response, reverse("agenda:login"))

    def test_liberar_un_bloque_bloqueado(self):
        self.client.login(username="vet1", password=PASSWORD)
        self.bloque.bloquear()

        response = self.client.get(
            reverse("agenda:liberar_bloque", args=[self.bloque.id]), follow=True
        )

        self.bloque.refresh_from_db()
        self.assertEqual(self.bloque.estado, "disponible")
        self.assertIn(
            "El bloque fue marcado nuevamente como disponible.", mensajes(response)
        )

    def test_liberar_un_bloque_ya_disponible_no_cambia_nada(self):
        self.client.login(username="vet1", password=PASSWORD)

        response = self.client.get(
            reverse("agenda:liberar_bloque", args=[self.bloque.id]), follow=True
        )

        self.bloque.refresh_from_db()
        self.assertEqual(self.bloque.estado, "disponible")
        self.assertIn(
            "El bloque ya estaba disponible o agendado. No se realizaron cambios.",
            mensajes(response),
        )


class ModificarDisponibilidadViewTests(TestCase):
    def setUp(self):
        self.url = reverse("agenda:modificar_disponibilidad")
        self.vet = crear_veterinario(username="vet1")
        self.disp = crear_disponibilidad(veterinario=self.vet)
        self.bloque = crear_bloque(disponibilidad=self.disp)
        self.datos_agregar = {
            "accion": "agregar",
            "fecha": (timezone.localdate() + timedelta(days=2)).isoformat(),
            "hora_inicio": "09:00",
            "hora_fin": "10:00",
            "duracion_bloque": 30,
        }

    def test_en_modo_demo_esta_bloqueado(self):
        response = self.client.get(self.url)

        self.assertRedirects(response, reverse("agenda:login"))

    def test_get_lista_los_bloques_futuros_del_veterinario(self):
        self.client.login(username="vet1", password=PASSWORD)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertQuerySetEqual(response.context["bloques"], [self.bloque])

    def test_accion_agregar_crea_nuevos_bloques(self):
        self.client.login(username="vet1", password=PASSWORD)

        response = self.client.post(self.url, self.datos_agregar)

        self.assertRedirects(response, self.url)
        nueva = DisponibilidadVeterinario.objects.exclude(pk=self.disp.pk).get()
        self.assertEqual(nueva.veterinario, self.vet)
        self.assertEqual(nueva.bloques.count(), 2)

    def test_accion_agregar_con_datos_invalidos(self):
        self.client.login(username="vet1", password=PASSWORD)

        response = self.client.post(
            self.url, {**self.datos_agregar, "hora_fin": "08:00"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(DisponibilidadVeterinario.objects.count(), 1)
        self.assertIn("hora_fin", response.context["form"].errors)

    def test_accion_quitar_bloquea_los_bloques_seleccionados(self):
        self.client.login(username="vet1", password=PASSWORD)

        response = self.client.post(
            self.url,
            {"accion": "quitar", "bloques_seleccionados": [self.bloque.id]},
        )

        self.assertRedirects(response, self.url)
        self.bloque.refresh_from_db()
        self.assertEqual(self.bloque.estado, "bloqueado")
        alerta = AlertaCancelacion.objects.get()
        self.assertIn("modificación de disponibilidad", alerta.motivo)

    def test_accion_quitar_ignora_bloques_de_otro_veterinario(self):
        self.client.login(username="vet1", password=PASSWORD)
        ajeno = crear_bloque(
            disponibilidad=crear_disponibilidad(veterinario=crear_veterinario("vet2"))
        )

        self.client.post(
            self.url, {"accion": "quitar", "bloques_seleccionados": [ajeno.id]}
        )

        ajeno.refresh_from_db()
        self.assertEqual(ajeno.estado, "disponible")

    def test_accion_quitar_sin_seleccion_avisa(self):
        self.client.login(username="vet1", password=PASSWORD)

        response = self.client.post(self.url, {"accion": "quitar"})

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "No se seleccionó ningún bloque para quitar.", mensajes(response)
        )


class ReplanificarHorariosViewTests(TestCase):
    def setUp(self):
        self.url = reverse("agenda:replanificar_horarios")

    def test_lista_los_bloques_afectados_con_paciente(self):
        crear_veterinario(username="vet1")
        self.client.login(username="vet1", password=PASSWORD)
        paciente = crear_paciente()
        disp = crear_disponibilidad(veterinario=crear_veterinario("vet2"))
        afectado = crear_bloque(disponibilidad=disp)
        afectado.agendar(paciente=paciente, motivo="Control")
        afectado.cancelar(motivo="El veterinario canceló")
        crear_bloque(disponibilidad=disp, hora_inicio=time(11, 0), estado="cancelado")

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertQuerySetEqual(response.context["bloques_afectados"], [afectado])
        self.assertEqual(response.context["rol"], "RECEPCIONISTA")

    def test_en_modo_demo_genera_datos_de_ejemplo(self):
        crear_veterinario(username="vet1")

        response = self.client.get(self.url, {"rol": "VETERINARIO"})

        self.assertTrue(response.context["modo_demo"])
        self.assertEqual(response.context["rol"], "VETERINARIO")
        self.assertTrue(BloqueAtencion.objects.exists())
