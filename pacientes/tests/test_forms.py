from django.test import TestCase

from pacientes.forms import BuscarPacienteForm, PacienteForm
from pacientes.models import Paciente

from .factories import RUT_VALIDO, crear_paciente, datos_formulario


class PacienteFormValidoTests(TestCase):
    def test_formulario_valido_guarda_paciente(self):
        form = PacienteForm(data=datos_formulario())

        self.assertTrue(form.is_valid(), form.errors)
        paciente = form.save()

        self.assertEqual(paciente.rut_dueno, RUT_VALIDO)
        self.assertEqual(paciente.dueno_email, "ana@example.cl")
        self.assertEqual(paciente.dueno_telefono, "+56 9 11111111")

    def test_rut_sin_puntos_ni_guion_se_normaliza(self):
        form = PacienteForm(data=datos_formulario(rut_dueno="111111111"))

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["rut_dueno"], "11.111.111-1")

    def test_rut_de_siete_digitos_se_formatea(self):
        form = PacienteForm(data=datos_formulario(rut_dueno="1234567-4"))

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["rut_dueno"], "1.234.567-4")

    def test_rut_con_digito_verificador_k(self):
        form = PacienteForm(data=datos_formulario(rut_dueno="10000013-k"))

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["rut_dueno"], "10.000.013-K")

    def test_rut_con_digito_verificador_cero(self):
        form = PacienteForm(data=datos_formulario(rut_dueno="10000004-0"))

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["rut_dueno"], "10.000.004-0")


class PacienteFormRutInvalidoTests(TestCase):
    def assert_error_rut(self, rut, fragmento):
        form = PacienteForm(data=datos_formulario(rut_dueno=rut))

        self.assertFalse(form.is_valid())
        self.assertIn("rut_dueno", form.errors)
        self.assertIn(fragmento, " ".join(form.errors["rut_dueno"]))

    def test_rut_vacio(self):
        self.assert_error_rut("   ", "Debe ingresar el RUT")

    def test_rut_demasiado_corto(self):
        self.assert_error_rut("123-5", "demasiado corto")

    def test_rut_con_letras_en_el_cuerpo(self):
        self.assert_error_rut("1234A678-5", "solo debe contener números")

    def test_digito_verificador_incorrecto(self):
        self.assert_error_rut("11.111.111-9", "dígito verificador incorrecto")

    def test_rut_duplicado(self):
        crear_paciente(rut_dueno=RUT_VALIDO)

        self.assert_error_rut(RUT_VALIDO, "Ya existe un paciente")

    def test_rut_duplicado_ignora_la_propia_instancia(self):
        paciente = crear_paciente(rut_dueno=RUT_VALIDO)

        form = PacienteForm(
            data=datos_formulario(nombre="Pochita II"),
            instance=paciente,
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().nombre, "Pochita II")


class PacienteFormDuenoTests(TestCase):
    def test_nombre_del_dueno_debe_tener_al_menos_dos_palabras(self):
        form = PacienteForm(data=datos_formulario(dueno_nombre="Ana"))

        self.assertFalse(form.is_valid())
        self.assertIn("nombre y apellido", " ".join(form.errors["dueno_nombre"]))

    def test_nombre_del_dueno_solo_admite_letras_y_espacios(self):
        form = PacienteForm(data=datos_formulario(dueno_nombre="Ana P3rez"))

        self.assertFalse(form.is_valid())
        self.assertIn("solo letras", " ".join(form.errors["dueno_nombre"]))

    def test_nombre_del_dueno_se_recorta(self):
        form = PacienteForm(data=datos_formulario(dueno_nombre="  Ana Pérez  "))

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["dueno_nombre"], "Ana Pérez")

    def test_email_obligatorio(self):
        form = PacienteForm(data=datos_formulario(dueno_email=""))

        self.assertFalse(form.is_valid())
        self.assertIn("Debe ingresar el correo", " ".join(form.errors["dueno_email"]))

    def test_email_duplicado_sin_importar_mayusculas(self):
        crear_paciente(dueno_email="ana@example.cl")

        form = PacienteForm(
            data=datos_formulario(rut_dueno="12.345.678-5", dueno_email="ANA@example.cl")
        )

        self.assertFalse(form.is_valid())
        self.assertIn("ya está registrado", " ".join(form.errors["dueno_email"]))

    def test_telefono_de_nueve_digitos_se_normaliza(self):
        form = PacienteForm(data=datos_formulario(dueno_telefono="912345678"))

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["dueno_telefono"], "+56 9 12345678")

    def test_telefono_con_formato_invalido(self):
        form = PacienteForm(data=datos_formulario(dueno_telefono="+56 2 1234"))

        self.assertFalse(form.is_valid())
        self.assertIn("formato", " ".join(form.errors["dueno_telefono"]))

    def test_telefono_duplicado(self):
        crear_paciente(dueno_telefono="+56 9 11111111")

        form = PacienteForm(
            data=datos_formulario(
                rut_dueno="12.345.678-5",
                dueno_email="otro@example.cl",
                dueno_telefono="+56 9 11111111",
            )
        )

        self.assertFalse(form.is_valid())
        self.assertIn("ya está registrado", " ".join(form.errors["dueno_telefono"]))

    def test_edicion_no_choca_con_su_propio_email_y_telefono(self):
        paciente = crear_paciente()

        form = PacienteForm(data=datos_formulario(), instance=paciente)

        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.assertEqual(Paciente.objects.count(), 1)


class BuscarPacienteFormTests(TestCase):
    def test_todos_los_campos_son_opcionales(self):
        form = BuscarPacienteForm(data={})

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["q"], "")
        self.assertIsNone(form.cleaned_data["fecha_desde"])
        self.assertIsNone(form.cleaned_data["fecha_hasta"])

    def test_fechas_invalidas_generan_error(self):
        form = BuscarPacienteForm(data={"fecha_desde": "no-es-fecha"})

        self.assertFalse(form.is_valid())
        self.assertIn("fecha_desde", form.errors)
