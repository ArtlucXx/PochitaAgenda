# core/forms.py
"""Validaciones reutilizables para formularios."""

from django.core.exceptions import ValidationError


def validar_unico(form, mensaje, **filtros):
    """
    Verifica que ningún otro registro del modelo del formulario coincida con
    ``filtros``. Excluye la instancia en edición.
    """
    qs = form._meta.model.objects.filter(**filtros)
    if form.instance.pk:
        qs = qs.exclude(pk=form.instance.pk)
    if qs.exists():
        raise ValidationError(mensaje)
