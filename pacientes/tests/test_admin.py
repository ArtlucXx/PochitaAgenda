from django.contrib.admin.sites import AdminSite
from django.test import TestCase

from pacientes.admin import PacienteAdmin
from pacientes.models import Paciente


class PacienteAdminTests(TestCase):
    def test_configuracion_del_admin_es_valida(self):
        admin = PacienteAdmin(Paciente, AdminSite())

        self.assertEqual(admin.check(), [])
        self.assertEqual(admin.ordering, ("-fecha_registro",))
