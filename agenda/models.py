# agenda/models.py
from django.db import models
from django.core.exceptions import ValidationError
from datetime import datetime, timedelta
from django.utils import timezone
from django.conf import settings

from core.models import AuditModel
from pacientes.models import Paciente


class DisponibilidadVeterinario(AuditModel):
    """
    HU008 y HU0012: disponibilidad de atención del veterinario.
    En este proyecto puede estar SIN veterinario asignado (modo demo),
    por eso el campo permite null=True, blank=True.
    """

    veterinario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disponibilidades",
    )
    fecha = models.DateField(db_index=True)
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()
    duracion_bloque = models.IntegerField(
        default=30,
        help_text="Duración en minutos",
    )
    disponible = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Disponibilidad Veterinario"
        verbose_name_plural = "Disponibilidades Veterinarios"
        ordering = ["fecha", "hora_inicio"]
        unique_together = ["veterinario", "fecha", "hora_inicio"]

    def __str__(self):
        if self.veterinario:
            nombre = self.veterinario.get_full_name() or self.veterinario.username
        else:
            nombre = "Veterinario sin asignar"
        return f"{nombre} - {self.fecha} ({self.hora_inicio}-{self.hora_fin})"

    def clean(self):
        if not self.hora_inicio or not self.hora_fin:
            return

        if self.hora_fin <= self.hora_inicio:
            raise ValidationError(
                "La hora de fin debe ser posterior a la hora de inicio"
            )

    def generar_bloques(self):
        """Genera bloques de atención basados en la disponibilidad."""
        bloques = []
        hora_actual = datetime.combine(self.fecha, self.hora_inicio)
        hora_fin = datetime.combine(self.fecha, self.hora_fin)

        while hora_actual < hora_fin:
            bloques.append(
                {
                    "hora_inicio": hora_actual.time(),
                    "hora_fin": (
                        hora_actual + timedelta(minutes=self.duracion_bloque)
                    ).time(),
                }
            )
            hora_actual += timedelta(minutes=self.duracion_bloque)

        return bloques


class BloqueAtencion(AuditModel):
    """HU002, HU004, HU0011: bloques individuales de atención."""

    ESTADOS = (
        ("disponible", "Disponible"),
        ("agendado", "Agendado"),
        ("atendido", "Atendido"),
        ("cancelado", "Cancelado"),
        ("bloqueado", "Bloqueado"),
    )

    disponibilidad = models.ForeignKey(
        DisponibilidadVeterinario,
        on_delete=models.CASCADE,
        related_name="bloques",
        null=True,
        blank=True,
    )

    fecha = models.DateField(db_index=True)
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()
    estado = models.CharField(
        max_length=20,
        choices=ESTADOS,
        default="disponible",
        db_index=True,
    )

    paciente = models.ForeignKey(
        Paciente,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="citas",
    )
    motivo = models.TextField(blank=True)
    observaciones = models.TextField(blank=True)

    agendado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="citas_agendadas",
    )
    fecha_agendamiento = models.DateTimeField(null=True, blank=True)
    fecha_cancelacion = models.DateTimeField(null=True, blank=True)
    motivo_cancelacion = models.TextField(blank=True)

    class Meta:
        verbose_name = "Bloque de Atención"
        verbose_name_plural = "Bloques de Atención"
        ordering = ["fecha", "hora_inicio"]
        unique_together = ["disponibilidad", "fecha", "hora_inicio"]

    def __str__(self):
        if self.disponibilidad and self.disponibilidad.veterinario:
            vet = self.disponibilidad.veterinario
            nombre = vet.get_full_name() or vet.username
        else:
            nombre = "Veterinario sin asignar"
        return f"{nombre} - {self.fecha} {self.hora_inicio} ({self.get_estado_display()})"

    def esta_disponible(self):
        return self.estado == "disponible"

    def agendar(self, paciente, motivo, usuario=None):
        """
        HU002: agenda un bloque.
        - Si el bloque no está disponible, lanza error.
        - Si no hay usuario autenticado, agendado_por queda en NULL.
        """
        if not self.esta_disponible():
            raise ValidationError("El bloque no está disponible")

        self.estado = "agendado"
        self.paciente = paciente
        self.motivo = motivo or ""

        if usuario is not None and getattr(usuario, "is_authenticated", False):
            self.agendado_por = usuario
        else:
            self.agendado_por = None

        self.fecha_agendamiento = timezone.now()
        self.save()

    def cancelar(self, motivo=""):
        """HU004 y HU0011: cancela un bloque agendado."""
        if self.estado != "agendado":
            raise ValidationError("Solo se pueden cancelar bloques agendados")

        self.estado = "cancelado"
        self.motivo_cancelacion = motivo
        self.fecha_cancelacion = timezone.now()
        self.save()

    def bloquear(self):
        """HU0011: bloquea un bloque para que no pueda ser agendado."""
        self.estado = "bloqueado"
        self.save()


class AlertaCancelacion(AuditModel):
    """HU005 y HU006: alertas por cancelación de horarios del veterinario."""

    disponibilidad = models.ForeignKey(
        DisponibilidadVeterinario,
        on_delete=models.CASCADE,
        related_name="alertas",
    )
    veterinario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="alertas_enviadas",
    )
    bloques_afectados = models.ManyToManyField(BloqueAtencion)

    fecha_cancelacion = models.DateTimeField(auto_now_add=True)
    motivo = models.TextField()
    notificada = models.BooleanField(default=False)
    fecha_notificacion = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Alerta de Cancelación"
        verbose_name_plural = "Alertas de Cancelación"
        ordering = ["-fecha_cancelacion"]

    def __str__(self):
        if self.veterinario:
            nombre = self.veterinario.get_full_name() or self.veterinario.username
        else:
            nombre = "Veterinario sin asignar"
        return f"Alerta {nombre} - {self.fecha_cancelacion.strftime('%d/%m/%Y %H:%M')}"

    def marcar_notificada(self):
        self.notificada = True
        self.fecha_notificacion = timezone.now()
        self.save()


class Cita(AuditModel):
    paciente = models.ForeignKey(Paciente, on_delete=models.CASCADE, related_name="citas_directas")
    fecha = models.DateTimeField()

    class Meta:
        verbose_name = "Cita"
        verbose_name_plural = "Citas"
        ordering = ["-fecha"]

    def __str__(self):
        return f"{self.paciente} - {self.fecha}"
