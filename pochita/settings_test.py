# pochita/settings_test.py
"""Configuración usada solo para ejecutar la suite de pruebas.

Usa SQLite en memoria para no depender de un PostgreSQL local:

    python manage.py test --settings=pochita.settings_test
"""
from .settings import *  # noqa: F401,F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

STATICFILES_DIRS = []
