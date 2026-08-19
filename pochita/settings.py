# pochita/settings.py
from pathlib import Path
from django.contrib.messages import constants as messages

BASE_DIR = Path(__file__).resolve().parent.parent


# La sesión se cierra al cerrar el navegador
SESSION_EXPIRE_AT_BROWSER_CLOSE = True


# pochita/settings.py (al principio del archivo)

SECRET_KEY = "django-insecure-7lwy5h9t4t9p3s8m2z0f!c^&n1r5u8q0p7l3k2h9s4v"

DEBUG = True

ALLOWED_HOSTS = []




# ============================
#   APLICACIONES INSTALADAS
# ============================
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Apps del proyecto
    'pacientes',
    'agenda',
    'core', 
]

# ============================
#   MIDDLEWARE
# ============================
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'pochita.urls'

# ============================
#   TEMPLATES
# ============================
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # Si no usas carpeta templates global, igual no molesta:
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = 'pochita.wsgi.application'

# ============================
#   BASE DE DATOS
# ============================

# ============================
#   BASE DE DATOS
# ============================


DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'pochita_agenda',
        'USER': 'pochita_user',
        'PASSWORD': 'Pochita123',  # MISMA CLAVE que usaste en \password
        'HOST': 'localhost',
        'PORT': '5432',
    }
}


# ============================
#   VALIDACIÓN DE CONTRASEÑAS
# ============================
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# ============================
#   INTERNACIONALIZACIÓN
# ============================
LANGUAGE_CODE = 'es-cl'
TIME_ZONE = 'America/Santiago'

USE_I18N = True
USE_TZ = True

# ============================
#   ARCHIVOS ESTÁTICOS / MEDIA
# ============================
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']  # si no existe la carpeta, puedes quitar esta línea

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ============================
#   LOGIN (NO OBLIGATORIO)
# ============================
# No usamos usuario custom ni app "usuarios", así que dejamos
# la configuración por defecto de Django. Si quisieras usar
# login en el futuro, puedes volver a definir estas variables.

# LOGIN_URL = 'login'
# LOGIN_REDIRECT_URL = 'agenda:panel_principal'
# LOGOUT_REDIRECT_URL = 'login'

# ============================
#   LOGGING
# ============================
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "[{asctime}] {levelname} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "WARNING",
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "agenda": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "pacientes": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}

# ============================
#   ESTILOS DE MENSAJES
# ============================
MESSAGE_TAGS = {
    messages.DEBUG: 'debug',
    messages.INFO: 'info',
    messages.SUCCESS: 'success',
    messages.WARNING: 'warning',
    messages.ERROR: 'danger',
}
