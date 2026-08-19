from django.test import TestCase

from agenda.forms import (
    AgendarCitaForm,
    BuscarDisponibilidadForm,
    CancelarCitaForm,
    DisponibilidadForm,
)
from pacientes.tests.factories import RUT_VALIDO_2, crear_paciente

from .factories import crear_recepcionista, crear_veterinario


class DisponibilidadFormTests(TestCase):
    def datos(self, **kwargs):
        datos = {
            "fecha": "2030-05-01",
            "hora_inicio": "09:00",
            "hora_fin": "13:00",
            "duracion_bloque": 30,
        }
        datos.update(kwargs)
        return datos

    def test_formulario_valido(self):
        form = DisponibilidadForm(data=self.datos())

        self.assertTrue(form.is_valid(), form.errors)

    def test_hora_fin_menor_a_hora_inicio(self):
        form = DisponibilidadForm(data=self.datos(hora_fin="08:00"))

        self.assertFalse(form.is_valid())
        self.assertIn("hora_fin", form.errors)

    def test_hora_fin_igual_a_hora_inicio(self):
        form = DisponibilidadForm(data=self.datos(hora_fin="09:00"))

        self.assertFalse(form.is_valid())
        self.assertIn("hora_fin", form.errors)

    def test_duracion_negativa(self):
        form = DisponibilidadForm(data=self.datos(duracion_bloque=-15))

        self.assertFalse(form.is_valid())
        self.assertIn("duracion_bloque", form.errors)

    def test_campos_obligatorios(self):
        form = DisponibilidadForm(data={})

        self.assertFalse(form.is_valid())
        self.assertEqual(
            set(form.errors),
            {"fecha", "hora_inicio", "hora_fin", "duracion_bloque"},
        )


class BuscarDisponibilidadFormTests(TestCase):
    def test_queryset_solo_incluye_veterinarios(self):
        vet = crear_veterinario(username="vet1")
        crear_recepcionista(username="recep1")

        form = BuscarDisponibilidadForm()

        self.assertEqual(list(form.fields["veterinario"].queryset), [vet])
        self.assertEqual(
            form.fields["veterinario"].empty_label, "Todos los veterinarios"
        )

    def test_todos_los_campos_son_opcionales(self):
        form = BuscarDisponibilidadForm(data={})

        self.assertTrue(form.is_valid(), form.errors)
        self.assertIsNone(form.cleaned_data["fecha"])
        self.assertIsNone(form.cleaned_data["veterinario"])

    def test_veterinario_fuera_del_queryset_es_invalido(self):
        recepcionista = crear_recepcionista(username="recep2")

        form = BuscarDisponibilidadForm(data={"veterinario": recepcionista.pk})

        self.assertFalse(form.is_valid())
        self.assertIn("veterinario", form.errors)


class AgendarCitaFormTests(TestCase):
    def test_queryset_solo_incluye_pacientes_activos(self):
        activo = crear_paciente(nombre="Pochita")
        crear_paciente(
            nombre="Inactivo",
            activo=False,
            rut_dueno=RUT_VALIDO_2,
            dueno_email="otro@example.cl",
            dueno_telefono="+56 9 22222222",
        )

        form = AgendarCitaForm()

        self.assertEqual(list(form.fields["paciente"].queryset), [activo])

    def test_formulario_valido(self):
        paciente = crear_paciente()

        form = AgendarCitaForm(data={"paciente": paciente.pk, "motivo": "Vacunas"})

        self.assertTrue(form.is_valid(), form.errors)

    def test_paciente_y_motivo_son_obligatorios(self):
        form = AgendarCitaForm(data={})

        self.assertFalse(form.is_valid())
        self.assertEqual(set(form.errors), {"paciente", "motivo"})


class CancelarCitaFormTests(TestCase):
    def test_motivo_obligatorio(self):
        form = CancelarCitaForm(data={})

        self.assertFalse(form.is_valid())
        self.assertIn("motivo_cancelacion", form.errors)

    def test_formulario_valido(self):
        form = CancelarCitaForm(data={"motivo_cancelacion": "El dueño canceló"})

        self.assertTrue(form.is_valid(), form.errors)
