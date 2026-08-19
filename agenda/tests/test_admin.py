from django.contrib.admin.sites import AdminSite
from django.test import RequestFactory, TestCase
from django.utils import timezone

from agenda.admin import (
    AlertaCancelacionAdmin,
    BloqueAtencionAdmin,
    CitaAdmin,
    DisponibilidadVeterinarioAdmin,
)
from agenda.models import (
    AlertaCancelacion,
    BloqueAtencion,
    Cita,
    DisponibilidadVeterinario,
)
from pacientes.tests.factories import crear_paciente

from .factories import crear_bloque, crear_disponibilidad, crear_usuario


class AdminSaveModelTests(TestCase):
    """Los ModelAdmin de agenda rellenan la auditoría (AuditModel)."""

    def setUp(self):
        self.site = AdminSite()
        self.autor = crear_usuario(username="staff", is_staff=True)
        self.editor = crear_usuario(username="editor", is_staff=True)
        self.request = RequestFactory().post("/admin/")
        self.request.user = self.autor

    def guardar(self, admin_class, model, obj):
        admin = admin_class(model, self.site)
        admin.save_model(self.request, obj, form=None, change=False)
        return obj

    def test_disponibilidad_registra_autor_al_crear_y_al_editar(self):
        disp = DisponibilidadVeterinario(
            fecha=timezone.localdate(),
            hora_inicio="09:00",
            hora_fin="10:00",
            duracion_bloque=30,
        )

        self.guardar(
            DisponibilidadVeterinarioAdmin, DisponibilidadVeterinario, disp
        )

        self.assertEqual(disp.creado_por, self.autor)
        self.assertEqual(disp.actualizado_por, self.autor)

        self.request.user = self.editor
        admin = DisponibilidadVeterinarioAdmin(
            DisponibilidadVeterinario, self.site
        )
        admin.save_model(self.request, disp, form=None, change=True)

        disp.refresh_from_db()
        self.assertEqual(disp.creado_por, self.autor)
        self.assertEqual(disp.actualizado_por, self.editor)

    def test_bloque_registra_autor(self):
        disp = crear_disponibilidad()
        bloque = BloqueAtencion(
            disponibilidad=disp,
            fecha=disp.fecha,
            hora_inicio="09:00",
            hora_fin="09:30",
        )

        self.guardar(BloqueAtencionAdmin, BloqueAtencion, bloque)

        self.assertEqual(bloque.creado_por, self.autor)
        self.assertEqual(bloque.actualizado_por, self.autor)

    def test_alerta_registra_autor(self):
        alerta = AlertaCancelacion(
            disponibilidad=crear_disponibilidad(), motivo="Bloque cancelado"
        )

        self.guardar(AlertaCancelacionAdmin, AlertaCancelacion, alerta)

        self.assertEqual(alerta.creado_por, self.autor)
        self.assertEqual(alerta.actualizado_por, self.autor)

    def test_cita_registra_autor(self):
        cita = Cita(paciente=crear_paciente(), fecha=timezone.now())

        self.guardar(CitaAdmin, Cita, cita)

        self.assertEqual(cita.creado_por, self.autor)
        self.assertEqual(cita.actualizado_por, self.autor)

    def test_list_display_usa_campos_existentes(self):
        crear_bloque()
        for admin_class, model in (
            (DisponibilidadVeterinarioAdmin, DisponibilidadVeterinario),
            (BloqueAtencionAdmin, BloqueAtencion),
            (AlertaCancelacionAdmin, AlertaCancelacion),
            (CitaAdmin, Cita),
        ):
            with self.subTest(admin=admin_class.__name__):
                admin = admin_class(model, self.site)
                self.assertEqual(admin.check(), [])
